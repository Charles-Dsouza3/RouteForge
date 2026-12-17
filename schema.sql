CREATE TABLE IF NOT EXISTS accounts (name text primary key, hash text not null);
CREATE TABLE IF NOT EXISTS sessions (digest text primary key, owner text references accounts on delete cascade, expires timestamptz not null);
CREATE TABLE IF NOT EXISTS chats (id uuid primary key, owner text references accounts on delete cascade, title text not null, messages jsonb not null, updated timestamptz default now());
CREATE INDEX IF NOT EXISTS chat_owner ON chats(owner, updated DESC);
CREATE TABLE IF NOT EXISTS notes (owner text references accounts on delete cascade, title text, body text not null, PRIMARY KEY(owner,title));

ALTER TABLE accounts ADD COLUMN IF NOT EXISTS google_sub text UNIQUE;
ALTER TABLE accounts ADD COLUMN IF NOT EXISTS display_name text, ADD COLUMN IF NOT EXISTS picture_url text;
