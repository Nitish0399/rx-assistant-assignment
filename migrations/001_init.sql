CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email VARCHAR(255) UNIQUE NOT NULL,
    google_access_token TEXT,
    google_refresh_token TEXT
);

CREATE TABLE IF NOT EXISTS conversations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID REFERENCES users(id),
    query TEXT NOT NULL,
    intent JSONB,
    response TEXT,
    created_at TIMESTAMP DEFAULT NOW() NOT NULL
);

CREATE TABLE IF NOT EXISTS gmail_cache (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id),
    email_id VARCHAR(255) NOT NULL,
    subject TEXT,
    body_preview TEXT,
    embedding vector(1536),
    received_at TIMESTAMP,
    UNIQUE (user_id, email_id)
);

CREATE TABLE IF NOT EXISTS gcal_cache (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id),
    event_id VARCHAR(255) NOT NULL,
    title TEXT,
    description TEXT,
    start_time TIMESTAMP,
    end_time TIMESTAMP,
    embedding vector(1536),
    UNIQUE (user_id, event_id)
);

CREATE TABLE IF NOT EXISTS gdrive_cache (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id),
    file_id VARCHAR(255) NOT NULL,
    name TEXT,
    mime_type VARCHAR(255),
    modified_at TIMESTAMP,
    embedding vector(1536),
    UNIQUE (user_id, file_id)
);

CREATE TABLE IF NOT EXISTS sync_metadata (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id),
    service VARCHAR(32) NOT NULL,
    last_synced_at TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_gmail_cache_embedding
    ON gmail_cache
    USING ivfflat (embedding vector_cosine_ops);

CREATE INDEX IF NOT EXISTS idx_gcal_cache_embedding
    ON gcal_cache
    USING ivfflat (embedding vector_cosine_ops);

CREATE INDEX IF NOT EXISTS idx_gdrive_cache_embedding
    ON gdrive_cache
    USING ivfflat (embedding vector_cosine_ops);

