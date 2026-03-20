-- =========================================================================
-- COMPLETE INITIALIZATION SCRIPT (M1 + M2 + M3)
-- =========================================================================

-- Enable the pgvector extension to work with embeddings (Module 2)
create extension if not exists vector;

-- Create User Profiles Table (Module 1 / 2)
create table public.profiles (
  id uuid default gen_random_uuid() primary key,
  full_name text,
  headline text,
  nodes jsonb default '[]'::jsonb,
  embedding vector(1536), -- Assuming OpenAI/Gemini standard dimensions
  updated_at timestamptz default now()
);

-- Create Jobs Table (Module 2)
create table public.jobs (
  id uuid default gen_random_uuid() primary key,
  title text not null,
  company text not null,
  description text,
  requirements jsonb default '[]'::jsonb,
  location_type text, -- <--- ADDED: Missing column for M2 script
  embedding vector(1536),
  created_at timestamptz default now()
);

-- Index for performance (Module 2)
create index on public.profiles using ivfflat (embedding vector_cosine_ops);
create index on public.jobs using ivfflat (embedding vector_cosine_ops);

-- =========================================================================
-- NEW TABLE: Job Applications (Module 3)
-- Module 2 writes 'postulated' here, and Module 3 notifies updates
-- =========================================================================
create table public.job_applications (
  id uuid default gen_random_uuid() primary key,
  profile_id uuid references public.profiles(id) on delete cascade not null,
  job_id uuid references public.jobs(id) on delete cascade not null,
  status text default 'postulated', -- 'postulated', 'cv_review', 'technical_interview', 'offer', 'rejected'
  mock_feedback text default '',
  is_notified boolean default false,  -- Key: Indicates to Module 3 what has not been notified to the user
  updated_at timestamptz default now()
);

-- Optional trigger to ensure updated_at changes only when modified
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_job_apps_modtime
BEFORE UPDATE ON public.job_applications
FOR EACH ROW
EXECUTE FUNCTION update_updated_at_column();

-- =========================================================================
-- DUMMY DATA: To have data to test with
-- =========================================================================

-- 1. Create Jorge's profile with Dummy Nodes for Groq to analyze
insert into public.profiles (id, full_name, headline, nodes) 
values (
  '11111111-1111-1111-1111-111111111111', 
  'Jorge', 
  'Developer V&V Trainee',
  '[{"type": "skill", "value": "Python", "level": "intermediate"}, {"type": "skill", "value": "Test Automation", "level": "junior"}, {"type": "skill", "value": "SQL", "level": "junior"}, {"type": "skill", "value": "FastAPI", "level": "junior"}]'::jsonb
)
on conflict (id) do update set nodes = excluded.nodes;

-- 2. Inserting the Dummy Jobs provided by Module 2
INSERT INTO public.jobs (title, company, description, requirements, location_type)
VALUES 
('Senior Python Developer', 'TechFlow', 'Looking for a Python expert with Flask and PostgreSQL experience.', 
 '[{"type": "skill", "name": "Python", "level": "expert"}, {"type": "skill", "name": "Flask", "level": "intermediate"}]', 'Remote'),
('Junior Frontend Engineer', 'DesignDash', 'React.js and Tailwind CSS specialist needed for rapid prototyping.', 
 '[{"type": "skill", "name": "React.js", "level": "junior"}, {"type": "skill", "name": "Tailwind", "level": "intermediate"}]', 'Hybrid'),
('AI Prompt Engineer', 'NeuralLink', 'Expert in LLM orchestration, Groq, and agentic workflows.', 
 '[{"type": "skill", "name": "LLMs", "level": "expert"}, {"type": "skill", "name": "Groq", "level": "expert"}]', 'Remote'),
('Fullstack Developer', 'GigaCorp', 'Generic fullstack role focusing on Python and simple HTML/JS.', 
 '[{"type": "skill", "name": "Python", "level": "intermediate"}, {"type": "skill", "name": "JavaScript", "level": "intermediate"}]', 'On-site'),
('Data Scientist', 'Insightify', 'Build predictive models using SQL and Python.', 
 '[{"type": "skill", "name": "SQL", "level": "expert"}, {"type": "skill", "name": "Python", "level": "expert"}]', 'Remote'),
('DevOps Engineer', 'CloudScale', 'Manage AWS infrastructure and CI/CD pipelines.', 
 '[{"type": "skill", "name": "AWS", "level": "expert"}, {"type": "skill", "name": "Docker", "level": "intermediate"}]', 'Remote'),
('Product Manager', 'InnovateIQ', 'Translate user needs into technical requirements.', 
 '[{"type": "skill", "name": "Agile", "level": "expert"}, {"type": "skill", "name": "Communication", "level": "expert"}]', 'Hybrid'),
('Backend Specialist', 'FinTech Secure', 'Focus on security and high-concurrency systems using Flask.', 
 '[{"type": "skill", "name": "Flask", "level": "expert"}, {"type": "skill", "name": "Cybersecurity", "level": "intermediate"}]', 'On-site'),
('UX Researcher', 'UserFirst', 'Conduct interviews and build professional personas.', 
 '[{"type": "skill", "name": "User Research", "level": "expert"}, {"type": "skill", "name": "Figma", "level": "junior"}]', 'Remote'),
('Chief Technology Officer', 'StartupX', 'Senior leader with 10+ years of experience in scaling teams.', 
 '[{"type": "role", "name": "CTO", "years": 10}, {"type": "skill", "name": "Strategy", "level": "expert"}]', 'Hybrid');

-- Initialize dummy embeddings so queries don't crash (Module 2)
UPDATE public.jobs SET embedding = array_fill(0, ARRAY[1536])::vector;

-- 3. Creating Dummy applications for M3 (Connecting Jorge's Profile with the first 3 newly created jobs)
INSERT INTO public.job_applications (profile_id, job_id, status, is_notified)
SELECT '11111111-1111-1111-1111-111111111111', id, 'postulated', true
FROM public.jobs
LIMIT 3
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
