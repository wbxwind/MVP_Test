-- =========================================================================
-- COMPLETE INITIALIZATION SCRIPT (M1 + M2 + M3) - AGENTIC GROUNDING
-- =========================================================================

-- Enable pgvector
CREATE EXTENSION IF NOT EXISTS vector;

-- =========================================================================
-- MODULE 1 & 2: PROFILES & MEMORY STACK
-- =========================================================================
CREATE TABLE public.profiles (
  id uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  full_name text,
  headline text,
  synthesis text, -- NEW: Consolidated persona for clean vectorization
  nodes jsonb DEFAULT '[]'::jsonb,
  embedding vector(1536), 
  updated_at timestamptz DEFAULT now()
);

-- NEW: Raw context storage to prevent LLM hallucination and context loss
CREATE TABLE public.chat_history (
  id uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  profile_id uuid REFERENCES public.profiles(id) ON DELETE CASCADE NOT NULL,
  role text CHECK (role IN ('user', 'assistant', 'system')),
  content text NOT NULL,
  created_at timestamptz DEFAULT now()
);

-- =========================================================================
-- MODULE 2: JOB BANK
-- =========================================================================
CREATE TABLE public.jobs (
  id uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  title text NOT NULL,
  company text NOT NULL,
  description text,
  requirements jsonb DEFAULT '[]'::jsonb,
  location_type text, 
  embedding vector(1536),
  created_at timestamptz DEFAULT now()
);

-- Indexes for sub-100ms similarity matching
CREATE INDEX ON public.profiles USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
CREATE INDEX ON public.jobs USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- =========================================================================
-- MODULE 3: JOB APPLICATIONS
-- =========================================================================
CREATE TABLE public.job_applications (
  id uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  profile_id uuid REFERENCES public.profiles(id) ON DELETE CASCADE NOT NULL,
  job_id uuid REFERENCES public.jobs(id) ON DELETE CASCADE NOT NULL,
  status text DEFAULT 'postulated',
  mock_feedback text DEFAULT '',
  ai_pitch text, -- NEW: Custom agent-generated pitch for this specific match
  is_notified boolean DEFAULT false,
  updated_at timestamptz DEFAULT now(),
  CONSTRAINT unique_profile_job UNIQUE(profile_id, job_id) -- NEW: Prevent duplicate applications
);

-- Trigger for updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE 'plpgsql';

CREATE TRIGGER update_job_apps_modtime
BEFORE UPDATE ON public.job_applications
FOR EACH ROW
EXECUTE FUNCTION update_updated_at_column();

-- =========================================================================
-- DUMMY DATA SEEDING
-- =========================================================================

-- 1. Profile
INSERT INTO public.profiles (id, full_name, headline, synthesis, nodes) 
VALUES (
  '11111111-1111-1111-1111-111111111111', 
  'Jorge', 
  'Developer V&V Trainee',
  'Trainee developer focused on QA and backend automation. Proficient in Python, SQL, and FastAPI.',
  '[{"type": "skill", "value": "Python", "level": "intermediate"}, {"type": "skill", "value": "Test Automation", "level": "junior"}, {"type": "skill", "value": "SQL", "level": "junior"}, {"type": "skill", "value": "FastAPI", "level": "junior"}]'::jsonb
)
ON CONFLICT (id) DO UPDATE SET nodes = EXCLUDED.nodes, synthesis = EXCLUDED.synthesis;

-- Initialize Profile Embedding to zeros to avoid query crashes
UPDATE public.profiles SET embedding = array_fill(0, ARRAY[1536])::vector WHERE id = '11111111-1111-1111-1111-111111111111';

-- 2. Jobs
INSERT INTO public.jobs (title, company, description, requirements, location_type)
VALUES 
('Senior Python Developer', 'TechFlow', 'Looking for a Python expert with Flask and PostgreSQL experience.', '[{"type": "skill", "name": "Python", "level": "expert"}, {"type": "skill", "name": "Flask", "level": "intermediate"}]', 'Remote'),
('Junior Frontend Engineer', 'DesignDash', 'React.js and Tailwind CSS specialist needed for rapid prototyping.', '[{"type": "skill", "name": "React.js", "level": "junior"}, {"type": "skill", "name": "Tailwind", "level": "intermediate"}]', 'Hybrid'),
('AI Prompt Engineer', 'NeuralLink', 'Expert in LLM orchestration, Groq, and agentic workflows.', '[{"type": "skill", "name": "LLMs", "level": "expert"}, {"type": "skill", "name": "Groq", "level": "expert"}]', 'Remote'),
('Fullstack Developer', 'GigaCorp', 'Generic fullstack role focusing on Python and simple HTML/JS.', '[{"type": "skill", "name": "Python", "level": "intermediate"}, {"type": "skill", "name": "JavaScript", "level": "intermediate"}]', 'On-site'),
('Data Scientist', 'Insightify', 'Build predictive models using SQL and Python.', '[{"type": "skill", "name": "SQL", "level": "expert"}, {"type": "skill", "name": "Python", "level": "expert"}]', 'Remote'),
('DevOps Engineer', 'CloudScale', 'Manage AWS infrastructure and CI/CD pipelines.', '[{"type": "skill", "name": "AWS", "level": "expert"}, {"type": "skill", "name": "Docker", "level": "intermediate"}]', 'Remote'),
('Product Manager', 'InnovateIQ', 'Translate user needs into technical requirements.', '[{"type": "skill", "name": "Agile", "level": "expert"}, {"type": "skill", "name": "Communication", "level": "expert"}]', 'Hybrid'),
('Backend Specialist', 'FinTech Secure', 'Focus on security and high-concurrency systems using Flask.', '[{"type": "skill", "name": "Flask", "level": "expert"}, {"type": "skill", "name": "Cybersecurity", "level": "intermediate"}]', 'On-site'),
('UX Researcher', 'UserFirst', 'Conduct interviews and build professional personas.', '[{"type": "skill", "name": "User Research", "level": "expert"}, {"type": "skill", "name": "Figma", "level": "junior"}]', 'Remote'),
('Chief Technology Officer', 'StartupX', 'Senior leader with 10+ years of experience in scaling teams.', '[{"type": "role", "name": "CTO", "years": 10}, {"type": "skill", "name": "Strategy", "level": "expert"}]', 'Hybrid');

-- Initialize Job Embeddings
UPDATE public.jobs SET embedding = array_fill(0, ARRAY[1536])::vector;

-- 3. Job Applications
INSERT INTO public.job_applications (profile_id, job_id, status, is_notified)
SELECT '11111111-1111-1111-1111-111111111111', id, 'postulated', true
FROM public.jobs
LIMIT 3
<<<<<<< Module-3
ON CONFLICT (profile_id, job_id) 
DO UPDATE SET status = 'postulated', is_notified = true;

-- 1. Add 'synthesis' to profiles
ALTER TABLE public.profiles 
ADD COLUMN IF NOT EXISTS synthesis text;

-- 2. Create 'chat_history' table
CREATE TABLE IF NOT EXISTS public.chat_history (
  id uuid DEFAULT gen_random_uuid() PRIMARY KEY,
  profile_id uuid REFERENCES public.profiles(id) ON DELETE CASCADE NOT NULL,
  role text CHECK (role IN ('user', 'assistant', 'system')),
  content text NOT NULL,
  created_at timestamptz DEFAULT now()
);

-- 3. Add 'ai_pitch' to job_applications
ALTER TABLE public.job_applications 
ADD COLUMN IF NOT EXISTS ai_pitch text;

-- 4. Enforce unique applications (Prevents UI duplication bugs)
-- NOTE: If Jorge already has duplicate applications in his DB, this will fail. 
-- Tell him to delete duplicates manually first or run: DELETE FROM public.job_applications;
ALTER TABLE public.job_applications 
ADD CONSTRAINT unique_profile_job UNIQUE (profile_id, job_id);

-- 5. Backfill synthesis for the existing dummy profile so it doesn't break vectors
UPDATE public.profiles 
SET synthesis = 'Trainee developer focused on QA and backend automation. Proficient in Python, SQL, and FastAPI.'
WHERE id = '11111111-1111-1111-1111-111111111111' AND synthesis IS NULL
=======
ON CONFLICT (profile_id, job_id) DO NOTHING;
>>>>>>> main
