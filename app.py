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

def generate_vector(text):
    """
    Generate a 1536-dimensional vector for the given text.
    Currently used as a placeholder (returns zeros).
    """
    return [0.0] * 1536

def get_system_prompt():
    """Load the system instruction from the markdown file."""
    try:
        with open('system_instruction.md', 'r') as f:
            return f.read()
    except Exception as e:
        print(f"Error loading system_instruction.md: {e}")
        return "You are a helpful assistant."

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
    user_input = messages[-1]['content'] if messages else ""

    try:
        # 1. Fetch current profile from Supabase
        profile_resp = supabase.table('profiles').select("*").order('id', desc=True).limit(1).execute()
        if not profile_resp.data:
            return jsonify({"error": "No profile found"}), 404
        
        current_profile = profile_resp.data[0]
        profile_id = current_profile['id']
        
        # Prepare context for LLM
        current_profile_context = {
            "synthesis": current_profile.get('synthesis', ''),
            "nodes": current_profile.get('nodes', [])
        }

        # 2. Call LLM with System Prompt + current_profile + user_input
        system_prompt_md = get_system_prompt()
        
        # Add profile state to system prompt
        full_system_content = f"{system_prompt_md}\n\n## CURRENT PROFILE STATE\n{json.dumps(current_profile_context, indent=2)}"
        
        system_message = {"role": "system", "content": full_system_content}
        messages_for_ai = [system_message] + [m for m in messages if m['role'] != 'system']

        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": "llama-3.1-8b-instant",
            "messages": messages_for_ai,
            "response_format": {"type": "json_object"} # Groq supports JSON mode
        }

        response = requests.post(url, json=payload, headers=headers, verify=False)
        result = response.json()
        
        ai_raw_content = result['choices'][0]['message']['content']
        llm_output = json.loads(ai_raw_content)
        
        # 3. Parse JSON
        response_text = llm_output.get('chat_response', "I've updated your profile.")
        db_cmds = llm_output.get('database_commands', {})
        
        # 4. Execute Backend Tasks
        # A. Save Chat History
        chat_cmd = db_cmds.get('chat_history_insert', {})
        if chat_cmd:
            # Save user message
            supabase.table('chat_history').insert({
                'profile_id': profile_id,
                'role': 'user',
                'content': user_input
            }).execute()
            # Save assistant message
            supabase.table('chat_history').insert({
                'profile_id': profile_id,
                'role': 'assistant',
                'content': response_text
            }).execute()

        # B & C. Update Profile (Synthesis + Nodes + Embedding)
        profile_update = db_cmds.get('profile_update', {})
        if profile_update:
            new_synthesis = profile_update.get('synthesis', current_profile.get('synthesis'))
            new_nodes = profile_update.get('nodes_state', current_profile.get('nodes'))
            
            update_payload = {
                'synthesis': new_synthesis,
                'nodes': new_nodes
            }
            
            if profile_update.get('trigger_vectorization'):
                new_embedding = generate_vector(new_synthesis)
                update_payload['embedding'] = new_embedding
            
            supabase.table('profiles').update(update_payload).eq('id', profile_id).execute()
            
        # Prepare response for frontend
        return jsonify({
            "reply": response_text,
            "patch": profile_update.get('nodes_state', []),
            "headline": current_profile.get('headline'), # LLM doesn't update headline in the new system prompt yet, but we'll keep it for frontend
            "profile_complete_percent": llm_output.get("profile_complete_percent", 50) # Fallback if not provided
        })

    except Exception as e:
        print(f"CHAT ERROR: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"reply": "API Error. Check the Python terminal."}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
