# Module 3: Job Applications Status Review & Coach Notifier 🚀

**Core Objective:**
To act as the proactive "Voice of the Coach" for the MiCoach platform. This module tracks the user's job applications and dynamically notifies them of any status updates (e.g., CV review, technical interviews, offers, or rejections) using a highly personalized and human-like conversational AI (driven by Groq's Llama 3.3). It deeply analyzes the user's skills (from Module 1) to offer tailored recommendations based on the new job status.

## 🛠 Tech Stack
- **Frontend:** Pure HTML/Vanilla JS & Modern CSS (Glassmorphism & Animations).
- **Backend:** Python 3.10+ with [FastAPI](https://fastapi.tiangolo.com/).
- **AI Engine:** [Groq](https://groq.com/) using `llama-3.3-70b-versatile` for ultra-low latency inference.
- **Database:** [Supabase](https://supabase.com/) (PostgreSQL with real-time relational tables).

## 🚀 Setup & Execution

### 1. Environment Variables (`.env`)
In the `backend` folder, ensure your `.env` file exists with the following keys:
```env
SUPABASE_URL=your_supabase_project_url
SUPABASE_KEY=your_supabase_anon_key
GROQ_API_KEY=gsk_your_groq_api_key_here
```

### 2. Backend Initialization
Open your terminal in the `backend` directory and install the required packages:
```bash
pip install -r requirements.txt
```
Start the local FastAPI server:
```bash
uvicorn main:app --reload
```
The server will run at `http://127.0.0.1:8000`.

### 3. Frontend Execution
The frontend does not require complex transpilation (no Node.js needed). Simply open `frontend/index.html` in your web browser, or use a tool like "Live Server" via VS Code (`python -m http.server 5500`).
