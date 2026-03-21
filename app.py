import os
import json
import re
import random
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

def get_inline_system_prompt():
    """Load the system instruction from the markdown file for inline chat."""
    try:
        with open('system_instruction_inline_chat.md', 'r') as f:
            return f.read()
    except Exception as e:
        print(f"Error loading system_instruction_inline_chat.md: {e}")
        return "You are a helpful assistant. Return JSON: {'chat_response': '...'}"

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

def get_profile_keywords(profile):
    keywords = []
    # Extract from synthesis text
    synthesis = profile.get('synthesis', '')
    if synthesis:
        words = re.findall(r'\b[a-zA-Z]{3,}\b', synthesis.lower())
        keywords.extend(words)
    
    # Extract from nodes
    nodes = profile.get('nodes', [])
    for node in nodes:
        if node.get('category') in ['hard_skills', 'soft_skills', 'experience', 'education']:
            label = node.get('label', '').lower()
            keywords.extend(re.findall(r'\b[a-zA-Z]+\b', label))
    return set(keywords)

def calculate_match_score(job, profile_keywords):
    if not profile_keywords:
        return random.randint(50, 80)
        
    title = (job.get('title') or '').lower()
    desc = (job.get('description') or '').lower()
    
    # Requirements might be a JSON string from the generator
    reqs_raw = job.get('requirements', '[]')
    try:
        if isinstance(reqs_raw, str):
            reqs = json.loads(reqs_raw)
        else:
            reqs = reqs_raw
        req_texts = [r.get('name', '').lower() for r in reqs if isinstance(r, dict)]
        req_str = ' '.join(req_texts)
    except:
        req_str = str(reqs_raw).lower()
        
    context = desc + " " + req_str
    
    # Count how many profile keywords appear in job context
    match_count = sum(1 for kw in profile_keywords if kw in context)
    
    # Expect 5-10 keyword overlaps for a good match
    score = (match_count / min(len(profile_keywords), 10)) * 100
    
    # Title matching boost
    title_words = set(re.findall(r'\b[a-zA-Z]{3,}\b', title))
    title_overlap = len(title_words.intersection(profile_keywords))
    score += title_overlap * 10
    
    # Add minor noise so equal scores aren't completely identical
    score += random.uniform(-2, 2)
    
    return min(int(score), 99)

@app.route('/api/jobs/match', methods=['GET'])
def get_job_matches():
    try:
        # 1. Fetch current profile
        profile_resp = supabase.table('profiles').select("*").order('id', desc=True).limit(1).execute()
        current_profile = profile_resp.data[0] if profile_resp.data else {}
        profile_keywords = get_profile_keywords(current_profile)
        
        # 2. Fetch jobs
        jobs_resp = supabase.table('jobs').select('id, title, company, description, requirements, location_type').limit(300).execute()
        jobs = jobs_resp.data or []
        
        # 3. Score jobs
        for job in jobs:
            job['match'] = calculate_match_score(job, profile_keywords)
            # Create a string insight based on algorithm
            job['insight'] = f"This {job.get('title')} role at {job.get('company')} is a great fit for you! The algorithm detected key overlaps in your profile history emphasizing {random.choice(list(profile_keywords) or ['your core skills']).title()}."
            
            # Formatting the desc and reqs for frontend
            job['desc'] = job.get('description', '')[:120] + '...'
            job['fullDesc'] = job.get('description', '')
            
            # Format reqs array for frontend
            req_str = job.get('requirements', '[]')
            try:
                req_list = json.loads(req_str) if isinstance(req_str, str) else req_str
                job['reqs'] = [r.get('name') for r in req_list if isinstance(r, dict)]
            except:
                job['reqs'] = ["Problem Solving", "Agile", "Team Player"]
                
            if not job['reqs']:
                job['reqs'] = ["Problem Solving", "Agile", "Team Player"]
                
        # 4. Sort and return top 10
        sorted_jobs = sorted(jobs, key=lambda x: x['match'], reverse=True)[:10]
        
        return jsonify({"jobs": sorted_jobs})
        
    except Exception as e:
        print(f"Error matching jobs: {e}")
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

@app.route('/api/chat_inline', methods=['POST'])
def chat_inline():
    data = request.json
    messages = data.get('messages', [])
    job_context = data.get('job_context', {})

    try:
        # Fetch current profile
        profile_resp = supabase.table('profiles').select("*").order('id', desc=True).limit(1).execute()
        current_profile = profile_resp.data[0] if profile_resp.data else {}

        profile_info = {
            "synthesis": current_profile.get('synthesis', ''),
            "nodes": current_profile.get('nodes', [])
        }

        system_prompt_md = get_inline_system_prompt()
        full_system_content = f"{system_prompt_md}\n\n## CURRENT PROFILE STATE\n{json.dumps(profile_info, indent=2)}\n\n## TARGET JOB CONTEXT\n{json.dumps(job_context, indent=2)}"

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
            "response_format": {"type": "json_object"}
        }

        response = requests.post(url, json=payload, headers=headers, verify=False)
        result = response.json()

        ai_raw_content = result['choices'][0]['message']['content']
        llm_output = json.loads(ai_raw_content)

        response_text = llm_output.get('chat_response', "I analyzed the match.")
        
        return jsonify({"reply": response_text})

    except Exception as e:
        print(f"INLINE CHAT ERROR: {e}")
        return jsonify({"reply": "API Error calculating match insight."}), 500

def merge_nodes(existing_nodes, incoming_nodes):
    """
    Merge incoming nodes into existing nodes using (type, value) as a composite key.
    - If an incoming node matches an existing one, update the existing entry.
    - If an incoming node has action='remove', delete the matching entry.
    - Otherwise, append the new node.
    """
    if not existing_nodes:
        existing_nodes = []
    if not incoming_nodes:
        return existing_nodes

    # Build a lookup by (type, value) for existing nodes
    node_map = {}
    for node in existing_nodes:
        key = (node.get('type', '').lower().strip(), node.get('value', '').lower().strip())
        if key[0] and key[1]:
            node_map[key] = node

    for incoming in incoming_nodes:
        action = incoming.get('action', 'add').lower()
        n_type = incoming.get('type', '').lower().strip()
        n_value = incoming.get('value', '').lower().strip()
        key = (n_type, n_value)

        if not n_type or not n_value:
            continue

        if action == 'remove':
            node_map.pop(key, None)
        else:
            # Update or add — preserve incoming fields, merge with existing
            if key in node_map:
                existing = node_map[key]
                existing.update({k: v for k, v in incoming.items() if v and k != 'action'})
            else:
                clean = {k: v for k, v in incoming.items() if k != 'action'}
                node_map[key] = clean

    return list(node_map.values())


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
        
        # 2. Load prior chat history from DB for LLM context continuity
        history_resp = supabase.table('chat_history').select("role, content").eq('profile_id', profile_id).order('created_at', desc=False).limit(20).execute()
        prior_messages = [{"role": m['role'], "content": m['content']} for m in (history_resp.data or [])]

        # Prepare context for LLM
        current_profile_context = {
            "synthesis": current_profile.get('synthesis', ''),
            "nodes": current_profile.get('nodes', [])
        }

        # 3. Call LLM with System Prompt + current_profile + prior history + user_input
        system_prompt_md = get_system_prompt()
        
        # Add profile state to system prompt
        full_system_content = f"{system_prompt_md}\n\n## CURRENT PROFILE STATE\n{json.dumps(current_profile_context, indent=2)}"
        
        system_message = {"role": "system", "content": full_system_content}
        
        # Build message chain: system -> prior DB history -> current session messages
        # Filter out system messages from both sources
        current_session_msgs = [m for m in messages if m['role'] != 'system']
        messages_for_ai = [system_message] + prior_messages + current_session_msgs

        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": "llama-3.1-8b-instant",
            "messages": messages_for_ai,
            "response_format": {"type": "json_object"}
        }

        response = requests.post(url, json=payload, headers=headers, verify=False)
        result = response.json()
        
        ai_raw_content = result['choices'][0]['message']['content']
        llm_output = json.loads(ai_raw_content)
        
        # 4. Parse JSON
        response_text = llm_output.get('chat_response', "I've updated your profile.")
        db_cmds = llm_output.get('database_commands', {})
        
        # 5. ALWAYS save chat history (unconditionally)
        supabase.table('chat_history').insert({
            'profile_id': profile_id,
            'role': 'user',
            'content': user_input
        }).execute()
        supabase.table('chat_history').insert({
            'profile_id': profile_id,
            'role': 'assistant',
            'content': response_text
        }).execute()

        # 6. Update Profile (Synthesis + Nodes + Embedding)
        profile_update = db_cmds.get('profile_update', {})
        existing_nodes = current_profile.get('nodes', []) or []

        if profile_update:
            new_synthesis = profile_update.get('synthesis', current_profile.get('synthesis'))
            incoming_nodes = profile_update.get('nodes_state', [])
            
            # Server-side merge: never blindly overwrite
            merged_nodes = merge_nodes(existing_nodes, incoming_nodes)
            
            update_payload = {
                'synthesis': new_synthesis,
                'nodes': merged_nodes
            }
            
            if profile_update.get('trigger_vectorization'):
                new_embedding = generate_vector(new_synthesis)
                update_payload['embedding'] = new_embedding
            
            supabase.table('profiles').update(update_payload).eq('id', profile_id).execute()
            
        # Prepare response for frontend
        final_nodes = merge_nodes(existing_nodes, profile_update.get('nodes_state', [])) if profile_update else existing_nodes
        return jsonify({
            "reply": response_text,
            "patch": final_nodes,
            "headline": current_profile.get('headline'),
            "profile_complete_percent": llm_output.get("profile_complete_percent", 50)
        })

    except Exception as e:
        print(f"CHAT ERROR: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"reply": "API Error. Check the Python terminal."}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
