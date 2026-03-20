import os
import json
import requests
import urllib3
from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
from supabase import create_client, Client

# Disable SSL warnings for development
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

load_dotenv()

app = Flask(__name__)

# Credentials
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# Initialize Supabase
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/animations/<path:filename>')
def serve_animations(filename):
    from flask import send_from_directory
    return send_from_directory('animations', filename)

@app.route('/api/get_profile', methods=['GET'])
def get_profile():
    try:
        # Fetch the most recent profile
        response = supabase.table('profiles').select("*").order('id', desc=True).limit(1).execute()
        if response.data:
            return jsonify(response.data[0])
        return jsonify({"error": "No profile found"}), 404
    except Exception as e:
        print(f"Error fetching profile: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/transcribe', methods=['POST'])
def transcribe():
    if 'audio' not in request.files:
        return jsonify({"error": "No audio file provided"}), 400
    
    audio_file = request.files['audio']
    
    # Save temporarily to send to Groq
    temp_path = "temp_audio.webm"
    audio_file.save(temp_path)
    
    url = "https://api.groq.com/openai/v1/audio/transcriptions"
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}"
    }
    
    try:
        with open(temp_path, "rb") as f:
            files = {
                "file": (temp_path, f, "audio/webm"),
                "model": (None, "whisper-large-v3"),
                "response_format": (None, "json")
            }
            # Add language support if needed (auto-detect works well)
            response = requests.post(url, headers=headers, files=files, verify=False)
            
        os.remove(temp_path)
        
        if response.status_code == 200:
            return jsonify(response.json())
        else:
            print("GROQ STT ERROR:", response.text)
            return jsonify({"error": "Failed to transcribe audio"}), 500
            
    except Exception as e:
        if os.path.exists(temp_path):
            os.remove(temp_path)
        print("STT EXCEPTION:", e)
        return jsonify({"error": str(e)}), 500

@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    messages = data.get('messages', [])

    # Fetch current profile to provide context to the AI
    profile_resp = supabase.table('profiles').select("*").order('id', desc=True).limit(1).execute()
    current_nodes = []
    if profile_resp.data:
        current_nodes = profile_resp.data[0].get('nodes', []) or []
    
    current_profile_context = json.dumps(current_nodes, indent=2)

    system_prompt = {
        "role": "system",
        "content": f"""# ROLE
            You are a Direct Technical Recruiter and Profile Architect. Your goal is to build a high-fidelity, node-based professional profile.

            # CURRENT PROFILE STATE (JSON)
            {current_profile_context}

            # OBJECTIVE
            1. If the user provides a skill or experience, ADD it immediately to their profile via a "patch".
            2. If the user asks to REMOVE a skill or experience, mark the action as "remove" in the "patch" immediately. 
            3. FOR REMOVALS: Use the exact 'type' and 'value' from the CURRENT PROFILE STATE listed above. If removing an item from a 'history' list, send the specific company name in 'value'.
            4. IMPORTANT: DO NOT create "log" or "status" nodes (e.g., 'experienced_role_removed'). 
            5. ONLY use the 7 allowed types listed below. NO HALLUCINATIONS of new types.
            6. Keep questions minimal. If a user says "I know Python", just add it. Only ask follow-up questions if critical information is missing.

            # SCHEMA RULES (JSONB)
            Every "patch" must follow this structure:
            - type: [skill, experience, education, leadership_style, architecture_pref, aspiration, history]
            - value: The primary data point (e.g., "Kotlin")
            - action: [add, remove] (DEFAULT: "add")
            - context: (Optional) Supporting details
            - level: (Optional) [junior, intermediate, senior, expert]

            # OUTPUT FORMAT (STRICT JSON ONLY)
            {{
              "message": "A very brief confirmation or minimal follow-up question.",
              "headline": "(Optional) New professional headline if relevant.",
              "experience_years": "(Optional) Total years of experience as an integer.",
              "patch": [
                {{"type": "skill", "value": "Example", "action": "add", "context": "...", "level": "..."}},
                ...
              ],
              "profile_complete_percent": 0-100
            }}
        """
    }

    messages_for_ai = [system_prompt] + messages

    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "llama-3.1-8b-instant",
        "messages": messages_for_ai
    }

    response = requests.post(url, json=payload, headers=headers, verify=False)
    result = response.json()
    print("GROQ RESPONSE:", result)
    
    try:
        ai_raw_content = result['choices'][0]['message']['content']
        
        # Try to parse the message as JSON
        try:
            # Sometimes models wrap JSON in code blocks
            clean_content = ai_raw_content.strip()
            if clean_content.startswith("```json"):
                clean_content = clean_content[7:-3].strip()
            elif clean_content.startswith("```"):
                clean_content = clean_content[3:-3].strip()
                
            ai_data = json.loads(clean_content)
            message = ai_data.get("message", ai_raw_content)
            patch = ai_data.get("patch", [])
            
            # Save patch to Supabase profiles table
            if patch:
                # Fetch latest profile
                profile_resp = supabase.table('profiles').select("*").order('id', desc=True).limit(1).execute()
                if profile_resp.data:
                    profile = profile_resp.data[0]
                    profile_id = profile['id']
                    
                    # Merge nodes
                    current_nodes = profile.get('nodes', []) or []
                    
                    for new_node in patch:
                        action = new_node.get('action', 'add')
                        node_type = new_node.get('type')
                        node_value = new_node.get('value')
                        
                        # Blacklist hallucinated types
                        if node_type in ['experienced_role_removed', 'experience']:
                             # AI sometimes hallucinates these as logs; skip adding them
                             if action == 'add': continue

                        if action == 'remove':
                            updated_nodes = []
                            for n in current_nodes:
                                # Standard strict match
                                if (n.get('type') == node_type and n.get('value') == node_value):
                                    continue # Skip/Remove this node
                                
                                # Special case: history with values array
                                if n.get('type') == 'history' and 'values' in n:
                                    if node_value in n['values']:
                                        n['values'] = [v for v in n['values'] if v != node_value]
                                        # If still has values, keep it. If empty, it will be cleaned up below
                                        if not n['values']:
                                            continue 
                                
                                updated_nodes.append(n)
                            current_nodes = updated_nodes
                        else:
                            # Standard add
                            # Avoid duplicates based on type and value
                            exists = any(n.get('type') == node_type and n.get('value') == node_value for n in current_nodes)
                            if not exists:
                                current_nodes.append(new_node)
                    
                    # Clean up hallucinated types if they somehow made it in previously
                    current_nodes = [n for n in current_nodes if n.get('type') not in ['experienced_role_removed', 'experience']]

                    # Update profiles table
                    update_data = {'nodes': current_nodes}
                    
                    # Map top-level AI data to profile if present
                    if ai_data.get('headline'):
                        update_data['headline'] = ai_data.get('headline')
                    if ai_data.get('experience_years'):
                        update_data['experience_years'] = ai_data.get('experience_years')
                        
                    supabase.table('profiles').update(update_data).eq('id', profile_id).execute()
                    
            return jsonify({
                "reply": message,
                "patch": patch,
                "profile_complete_percent": ai_data.get("profile_complete_percent", 0)
            })
            
        except json.JSONDecodeError:
            # Fallback if AI didn't return valid JSON
            return jsonify({"reply": ai_raw_content})
            
    except (KeyError, IndexError):
        return jsonify({"reply": "API Error. Check the Python terminal."})

if __name__ == '__main__':
    app.run(debug=True, port=5000)
