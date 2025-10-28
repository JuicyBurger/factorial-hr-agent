-- Factorial HR Chat Database Schema
-- PostgreSQL with pgvector extension

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS vector;

-- Users & OAuth
CREATE TABLE app_user (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  email TEXT UNIQUE NOT NULL,
  display_name TEXT,
  locale TEXT DEFAULT 'en',
  time_zone TEXT DEFAULT 'UTC',
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE oauth_token (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID REFERENCES app_user(id) ON DELETE CASCADE,
  provider TEXT NOT NULL,                              -- 'factorial'
  access_token TEXT NOT NULL,
  refresh_token TEXT,
  expires_at TIMESTAMPTZ,
  scope TEXT,
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- Chat threads & messages for auditing
CREATE TABLE chat_thread (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID REFERENCES app_user(id) ON DELETE CASCADE,
  title TEXT,
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE chat_message (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  thread_id UUID REFERENCES chat_thread(id) ON DELETE CASCADE,
  role TEXT CHECK (role IN ('user','assistant','tool','system')) NOT NULL,
  content JSONB NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Tool calls (auditable)
CREATE TABLE tool_call (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  thread_id UUID REFERENCES chat_thread(id) ON DELETE CASCADE,
  tool_name TEXT NOT NULL,
  args JSONB NOT NULL,
  status TEXT CHECK (status IN ('pending','success','validation_error','api_error')) NOT NULL,
  result JSONB,
  error_message TEXT,
  request_id TEXT, -- for idempotency
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

-- Tool registry & embeddings for router
CREATE TABLE tool_registry (
  name TEXT PRIMARY KEY,                 -- e.g., 'toggle_clock'
  namespace TEXT NOT NULL,               -- 'attendance', 'employees'
  description TEXT NOT NULL,
  schema JSONB NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now(),
  updated_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE tool_embedding (
  name TEXT PRIMARY KEY REFERENCES tool_registry(name) ON DELETE CASCADE,
  embedding vector(1024)                 -- BGE-M3 dim (confirm from Ollama; commonly 1024)
);

-- Optional: docs snippets for policy RAG later
CREATE TABLE doc_chunk (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  source TEXT,                        -- e.g., 'Factorial Docs: Attendance'
  text TEXT NOT NULL,
  embedding vector(1024),
  created_at TIMESTAMPTZ DEFAULT now()
);

-- Indexes for performance
CREATE INDEX idx_chat_thread_user_id ON chat_thread(user_id);
CREATE INDEX idx_chat_message_thread_id ON chat_message(thread_id);
CREATE INDEX idx_tool_call_thread_id ON tool_call(thread_id);
CREATE INDEX idx_tool_call_request_id ON tool_call(request_id);
CREATE INDEX idx_oauth_token_user_provider ON oauth_token(user_id, provider);

-- Vector similarity index for tool embeddings
CREATE INDEX ON tool_embedding USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- Insert initial tools
INSERT INTO tool_registry (name, namespace, description, schema) VALUES
('toggle_clock', 'attendance', 'Clock in or out the current shift for the authenticated user. Use for clock in/out intents.', 
 '{"type": "function", "function": {"name": "toggle_clock", "description": "Clock in or out the current shift for the authenticated user. Use for clock in/out intents.", "parameters": {"type": "object", "properties": {"clock_time": {"type": "string", "description": "ISO8601 timestamp, defaults to now"}, "location_type": {"type": "string", "enum": ["gps", "manual", "office"]}, "lat": {"type": "number"}, "lng": {"type": "number"}, "note": {"type": "string"}}, "required": ["clock_time"]}}}'),

('get_today_shift_status', 'attendance', 'Get today''s attendance status for the authenticated user.', 
 '{"type": "function", "function": {"name": "get_today_shift_status", "description": "Get today''s attendance status for the authenticated user.", "parameters": {"type": "object", "properties": {}}}}'),

('whois', 'employees', 'Find an employee by name or email in the company directory.', 
 '{"type": "function", "function": {"name": "whois", "description": "Find an employee by name or email in the company directory.", "parameters": {"type": "object", "properties": {"query": {"type": "string", "description": "name or email"}}, "required": ["query"]}}}');
