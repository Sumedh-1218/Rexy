CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE users (
  id SERIAL PRIMARY KEY,
  display_name TEXT NOT NULL DEFAULT 'Friend',
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE profile_facts (
  id SERIAL PRIMARY KEY,
  user_id INT REFERENCES users(id) ON DELETE CASCADE,
  key TEXT NOT NULL,
  value_json JSONB NOT NULL,
  sensitive BOOL NOT NULL DEFAULT FALSE,
  confirmed BOOL NOT NULL DEFAULT TRUE,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE episodes (
  id SERIAL PRIMARY KEY,
  user_id INT REFERENCES users(id) ON DELETE CASCADE,
  summary TEXT NOT NULL,
  embedding vector(384),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX episodes_embedding_idx ON episodes USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

CREATE TABLE conversations (
  id SERIAL PRIMARY KEY,
  user_id INT REFERENCES users(id) ON DELETE CASCADE,
  started_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE messages (
  id SERIAL PRIMARY KEY,
  conversation_id INT REFERENCES conversations(id) ON DELETE CASCADE,
  role TEXT NOT NULL CHECK (role IN ('user','assistant','system')),
  content TEXT NOT NULL,
  agent TEXT,
  tokens INT,
  latency_ms INT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE finance_transactions (
  id SERIAL PRIMARY KEY,
  user_id INT REFERENCES users(id) ON DELETE CASCADE,
  date DATE NOT NULL,
  category TEXT,
  amount NUMERIC(12,2) NOT NULL,
  account TEXT,
  cashflow_tag TEXT,
  notes TEXT
);

CREATE TABLE health_metrics (
  id SERIAL PRIMARY KEY,
  user_id INT REFERENCES users(id) ON DELETE CASCADE,
  date DATE NOT NULL,
  sleep_h NUMERIC(4,1),
  steps INT,
  workout TEXT,
  calories INT,
  weight_kg NUMERIC(5,1),
  meds TEXT
);




CREATE TABLE tasks (
  id SERIAL PRIMARY KEY,
  user_id INT REFERENCES users(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  project TEXT,
  priority TEXT DEFAULT 'medium',
  due DATE,
  status TEXT DEFAULT 'open'
);

CREATE TABLE contacts (
  id SERIAL PRIMARY KEY,
  user_id INT REFERENCES users(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  email TEXT,
  last_contact_at TIMESTAMPTZ,
  notes TEXT
);

CREATE TABLE meetings (
  id SERIAL PRIMARY KEY,
  user_id INT REFERENCES users(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  start_at TIMESTAMPTZ NOT NULL,
  end_at TIMESTAMPTZ NOT NULL,
  attendees_json JSONB,
  location TEXT,
  notes TEXT,
  prep TEXT
);

CREATE TABLE journal_entries (
  id SERIAL PRIMARY KEY,
  user_id INT REFERENCES users(id) ON DELETE CASCADE,
  date DATE NOT NULL,
  summary TEXT,
  mood TEXT,
  key_events JSONB
);

CREATE TABLE audit_log (
  id SERIAL PRIMARY KEY,
  ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  agent TEXT,
  action TEXT,
  payload_hash TEXT,
  approval_status TEXT
);

CREATE TABLE approvals (
  id SERIAL PRIMARY KEY,
  ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  action_json JSONB NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  resolved_at TIMESTAMPTZ
);

CREATE TABLE agent_runs (
  id SERIAL PRIMARY KEY,
  ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  agent TEXT,
  trace_json JSONB,
  tokens INT,
  latency_ms INT
);

CREATE TABLE settings (
  key TEXT PRIMARY KEY,
  value_json JSONB NOT NULL
);




INSERT INTO users (id, display_name) VALUES (1, 'Friend') ON CONFLICT DO NOTHING;
INSERT INTO settings (key, value_json) VALUES
  ('theme', '"auto"'),
  ('mode', '"auto"'),
  ('pii_redaction', 'true'),
  ('local_only', 'false')
ON CONFLICT (key) DO NOTHING;
