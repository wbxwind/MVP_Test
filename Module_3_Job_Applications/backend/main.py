import os
import random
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
    groq_client = Groq(api_key=groq_api_key)

@app.get("/api/health")
def health_check():
    return {"status": "ok", "module": "M3 - Status Review"}

@app.post("/api/mock-trigger")
def trigger_mock_update():
    if not supabase: return {"error": "Supabase not configured (Check your .env)"}
    
    try:
        response = supabase.table("job_applications").select("*, jobs(company, title)").eq("status", "postulado").execute()
        apps = response.data
        
        if not apps:
            return {"message": "No applications in 'postulated' status in the DB to update."}
            
        target = random.choice(apps)
        
        new_status = random.choice(["technical_interview", "offer", "cv_review"])
        mock_feedbacks = [
            "Strong profile, advance to next round.",
            "Has good logic, but lacks architecture experience. Interview anyway.",
            "We love his practical project portfolio."
        ]
        feedback = random.choice(mock_feedbacks)
        
        supabase.table("job_applications").update({
            "status": new_status,
            "mock_feedback": feedback,
            "is_notified": False
        }).eq("id", target["id"]).execute()
        
        company_name = target.get("jobs", {}).get("company", "Confidential Company")
        return {"message": f"Success! Updated {company_name} to {new_status}"}
    except Exception as e:
        return {"error": str(e)}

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
        
        supabase.table("job_applications").update({"is_notified": True}).eq("id", app_data["id"]).execute()
        
        prompt = f"""
        You are MiCoach, an excellent and friendly career mentor from LATAM for software developers. 
        Your user Jorge applied to {company_name} for the position of {role_title}.
        We have EXCELLENT NEWS: The company just changed its status to '{app_data['status']}'.
        And they left this internal comment: "{app_data['mock_feedback']}".
        
        Instructions:
        1. Give him the news in a professional and very empathetic way. Act as his ally.
        2. Use subtle LATAM idioms (not forced).
        3. Offer him motivation regarding this new step or a brief tip on how to prepare taking into account the feedback.
        4. Respond in fluid and conversational text, 1 paragraph is enough. Make him feel accompanied in the flow (not forced either).
        """
        
        if not groq_client:
            return {"error": "Missing Groq API KEY configuration in .env"}

        try:
            # Call to Groq (Using one of the fastest LLMs in the world)
            chat_completion = groq_client.chat.completions.create(
                messages=[
                    {
                        "role": "user",
                        "content": prompt,
                    }
                ],
                model="llama-3.3-70b-versatile",
            )
            ai_message = chat_completion.choices[0].message.content
        except Exception as e:
            print(f"❌ GROQ ERROR: {str(e)}")
            ai_message = f"Hello! There was an update in your applications from {company_name}, but the generation failed. Error: {str(e)}"
            
        return {
            "new_messages": True,
            "company": company_name,
            "status": app_data["status"],
            "message": ai_message
        }
    except Exception as e:
         return {"error": str(e)}
