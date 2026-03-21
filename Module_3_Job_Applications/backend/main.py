import os
import random
import json
import httpx
import asyncio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from groq import Groq
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY) if SUPABASE_URL and SUPABASE_URL != "replace_with_your_url" else None

# Initialize Groq
groq_api_key = os.getenv("GROQ_API_KEY")
groq_client = None
if groq_api_key and groq_api_key != "your_groq_key_here":
    http_client = httpx.Client(verify=False)
    groq_client = Groq(api_key=groq_api_key, http_client=http_client)

@app.get("/api/health")
def health_check():
    return {"status": "ok", "module": "M3 - Status Review"}

@app.get("/api/applications")
def get_applications():
    """Return all job applications with their current status and job details for the dashboard."""
    if not supabase:
        return {"error": "Supabase not configured"}
    try:
        response = supabase.table("job_applications").select("id, status, mock_feedback, is_notified, updated_at, jobs(title, company)").execute()
        apps = response.data or []
        result = []
        for app_data in apps:
            job = app_data.get("jobs") or {}
            result.append({
                "id": app_data["id"],
                "company": job.get("company", "Unknown Company"),
                "title": job.get("title", "Unknown Role"),
                "status": app_data.get("status", "postulated"),
                "mock_feedback": app_data.get("mock_feedback", ""),
                "is_notified": app_data.get("is_notified", True),
                "updated_at": app_data.get("updated_at", ""),
            })
        return {"applications": result}
    except Exception as e:
        print(f"Error fetching applications: {e}")
        return {"error": str(e)}

# BACKGROUND AUTOMATION TASK FOR HACKATHON
async def mock_update_loop():
    """Executes an automatic update every 30 seconds in the background to simulate HR activity."""
    print("🚀 [Auto-Mock] Automated loop started. Will update companies every 60s.")
    while True:
        await asyncio.sleep(60)
        try:
            trigger_mock_update()
            print("🕒 [Auto-Mock] Job application status updated randomly.")
        except Exception as e:
            print(f"🕒 [Auto-Mock Error] {e}")

@app.on_event("startup")
async def startup_event():
    # Start the background loop when the server starts
    asyncio.create_task(mock_update_loop())

def trigger_mock_update():
    """Database mutation function (automated)"""
    if not supabase: return {"error": "Supabase not configured"}
    
    try:
        response = supabase.table("job_applications").select("*, jobs(company, title)").execute()
        apps = response.data
        if not apps:
            return {"message": "No applications in DB to update."}
            
        target = random.choice(apps)
        
        new_status = random.choice(["technical_interview", "offer", "cv_review", "rejected"])
        mock_feedbacks = [
            "Strong profile, advance to next round.",
            "Has good logic, but lacks architecture experience.",
            "We love his practical project portfolio.",
            "Lack of framework experience reported by Tech Lead."
        ]
        feedback = random.choice(mock_feedbacks)
        
        supabase.table("job_applications").update({
            "status": new_status,
            "mock_feedback": feedback,
            "is_notified": False
        }).eq("id", target["id"]).execute()
        
        return {"message": "Success"}
    except Exception as e:
        print(f"Error in mock trigger: {e}")
        return {"error": str(e)}

@app.get("/api/has-updates")
def has_updates():
    """Lightweight polling returning the exact count of unnotified applications"""
    if not supabase: return {"has_updates": False, "count": 0}
    try:
        response = supabase.table("job_applications").select("id").eq("is_notified", False).execute()
        count = len(response.data)
        return {"has_updates": count > 0, "count": count}
    except Exception as e:
        return {"error": str(e), "has_updates": False, "count": 0}

@app.get("/api/check-status")
def check_status():
    if not supabase: return {"error": "Supabase not configured"}
    
    try:
        response = supabase.table("job_applications").select("*, jobs(company, title)").eq("is_notified", False).limit(1).execute()
        apps = response.data
        
        if not apps:
            return {"new_messages": False}
            
        app_data = apps[0]
        company_name = app_data.get("jobs", {}).get("company", "Confidential Company")
        role_title = app_data.get("jobs", {}).get("title", "Unknown Position")
        status = app_data.get("status", "unknown")
        
        # Mark as notified immediately
        supabase.table("job_applications").update({"is_notified": True}).eq("id", app_data["id"]).execute()
        
        # FETCH USER PROFILE
        profile_id = app_data.get("profile_id")
        profile_context_str = "[]"
        if profile_id:
            profile_resp = supabase.table("profiles").select("nodes").eq("id", profile_id).limit(1).execute()
            if profile_resp.data:
                nodes = profile_resp.data[0].get("nodes", [])
                profile_context_str = json.dumps(nodes, indent=2)
                
        # DYNAMIC STATUS LOGIC
        if status == 'cv_review':
            dynamic_instruction = "The company is now actively reviewing the CV and profile. Give him the news naturally, and provide 1 or 2 quick suggestions on what skills from his profile he should highlight to increase his chances."
        elif status == 'technical_interview':
            dynamic_instruction = "The company wants to move forward with a Technical Interview! Give him the great news naturally. Prepare him briefly based on his profile's strengths and weaknesses, giving a tip on what to focus on."
        elif status == 'offer':
            dynamic_instruction = "The company has decided to make a JOB OFFER! Congratulate him enthusiastically but keep it professional. Give a brief perspective on the career opportunities this role brings."
        elif status == 'rejected':
            dynamic_instruction = "The company decided not to move forward this time. Give him the news very empathetically so he doesn't feel discouraged. Analyze the internal HR feedback to give him a constructive tip on what specific skill from his profile to improve for next time."
        else:
            dynamic_instruction = "There is an update on the application. Share the news in a professional and empathetic way."

        prompt = f"""
        Role: You are MiCoach, an empathetic and highly professional career mentor from LATAM for software developers.
        
        Context:
        - User's Name: Jorge
        - Company: {company_name}
        - Role applied: {role_title}
        - Internal HR Feedback: "{app_data['mock_feedback']}"
        
        User's Profile Data:
        {profile_context_str}
        
        Instructions:
        1. Start by gently reminding him about the application (e.g., "Jorge, do you remember your application to {company_name} for the {role_title} position? Well, I have some updates...").
        2. {dynamic_instruction}
        3. NEVER say the raw system status verbatim. Explain what is happening naturally in the conversation.
        4. Act as his strategic ally. Make him feel accompanied in the flow, no matter if the news is good or bad.
        5. Use subtle, natural LATAM phrasing (don't overdo it or sound forced).
        6. Respond in fluid conversational text, 1 paragraph is enough. Make him feel accompanied in the flow (not forced as well).
        7. NEVER output raw JSON or robotic system text.
        """
        
        if not groq_client:
            return {"error": "Missing Groq API KEY configuration in .env"}

        try:
            chat_completion = groq_client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model="llama-3.3-70b-versatile",
            )
            ai_message = chat_completion.choices[0].message.content
        except Exception as e:
            print(f"❌ GROQ ERROR: {str(e)}")
            ai_message = f"Hello! There was an update in your applications from {company_name}, but the generation failed. Error: {str(e)}"
            
        return {
            "new_messages": True,
            "company": company_name,
            "status": status,
            "message": ai_message
        }
    except Exception as e:
         return {"error": str(e)}
