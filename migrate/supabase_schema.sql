-- =====================================================================
-- ResHub Supabase Migration Schema
-- =====================================================================

-- IMPORTANT AUTH MAPPING NOTE:
-- This schema was originally built with custom auth where `users.id` is an auto-incrementing integer.
-- Supabase relies on its own `auth.users` table, which uses UUIDs (accessible via `auth.uid()`).
-- This SQL uses the existing `unique_id` (VARCHAR) column to map to Supabase's `auth.uid()` (UUID).
-- In these RLS policies, we cast `unique_id::uuid = auth.uid()` to bridge the gap.
-- For a true Supabase native migration, you should eventually drop this custom `users` table
-- and rely entirely on `auth.users`, updating all Foreign Keys (`user_id`) in child tables to use UUIDs instead of integers.

-- ==========================================
-- 1. Tables & Foreign Keys
-- ==========================================

-- Table: users
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    firebase_uid VARCHAR(255) UNIQUE,
    username VARCHAR(100) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    hashed_pw VARCHAR(255),
    unique_id VARCHAR(100) UNIQUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Table: folders
CREATE TABLE folders (
    id SERIAL PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    description TEXT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ,
    is_archived BOOLEAN NOT NULL DEFAULT FALSE
);

-- Table: resources
CREATE TABLE resources (
    id SERIAL PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    filepath VARCHAR(500) NOT NULL,
    folder_id INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    uploaded_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ,
    indexed BOOLEAN DEFAULT FALSE
);

-- Table: notes
CREATE TABLE notes (
    id SERIAL PRIMARY KEY,
    title VARCHAR(300) NOT NULL DEFAULT 'Untitled Note',
    content TEXT,
    folder_id INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ
);

-- Table: tasks
CREATE TABLE tasks (
    id SERIAL PRIMARY KEY,
    text VARCHAR(500) NOT NULL,
    completed BOOLEAN DEFAULT FALSE,
    deadline TIMESTAMPTZ,
    folder_id INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    deleted_at TIMESTAMPTZ
);

-- Table: chat_history
CREATE TABLE chat_history (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    folder_id INTEGER REFERENCES folders(id) ON DELETE CASCADE,
    session_id VARCHAR(64) NOT NULL,
    session_title VARCHAR(200),
    role VARCHAR(10) NOT NULL,
    text TEXT NOT NULL,
    intent VARCHAR(50),
    sources INTEGER DEFAULT 0,
    source_chunk_ids JSON,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Table: external_resources
CREATE TABLE external_resources (
    id SERIAL PRIMARY KEY,
    provider VARCHAR(50) NOT NULL,
    external_id VARCHAR(255) NOT NULL,
    name VARCHAR(255) NOT NULL,
    mime_type VARCHAR(100),
    url VARCHAR(1000),
    folder_id INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Table: feedback
CREATE TABLE feedback (
    id SERIAL PRIMARY KEY,
    message_id INTEGER NOT NULL REFERENCES chat_history(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    rating VARCHAR(10) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Table: audit_log
CREATE TABLE audit_log (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    folder_id INTEGER REFERENCES folders(id) ON DELETE CASCADE,
    action VARCHAR(50) NOT NULL,
    target_type VARCHAR(50) NOT NULL,
    target_id INTEGER NOT NULL,
    payload_snapshot JSON,
    created_at TIMESTAMPTZ DEFAULT NOW()
);


-- ==========================================
-- 2. Indexes
-- ==========================================

CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_folders_user_id ON folders(user_id);
CREATE INDEX idx_resources_folder_id ON resources(folder_id);
CREATE INDEX idx_notes_folder_id ON notes(folder_id);
CREATE INDEX idx_tasks_folder_id ON tasks(folder_id);
CREATE INDEX idx_chat_history_user_id ON chat_history(user_id);
CREATE INDEX idx_chat_history_folder_id ON chat_history(folder_id);
CREATE INDEX idx_chat_history_session_id ON chat_history(session_id);
CREATE INDEX idx_external_resources_folder_id ON external_resources(folder_id);
CREATE INDEX idx_feedback_message_id ON feedback(message_id);
CREATE INDEX idx_feedback_user_id ON feedback(user_id);
CREATE INDEX idx_audit_log_user_id ON audit_log(user_id);
CREATE INDEX idx_audit_log_folder_id ON audit_log(folder_id);


-- ==========================================
-- 3. Row Level Security (RLS) Policies
-- ==========================================

ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE folders ENABLE ROW LEVEL SECURITY;
ALTER TABLE resources ENABLE ROW LEVEL SECURITY;
ALTER TABLE notes ENABLE ROW LEVEL SECURITY;
ALTER TABLE tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE external_resources ENABLE ROW LEVEL SECURITY;
ALTER TABLE feedback ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;

-- ------------------------------------------
-- Users Policy
-- Users can only select/update their own row based on unique_id matching auth.uid()
-- ------------------------------------------
CREATE POLICY "Users can manage their own profile"
    ON users
    FOR ALL
    USING (unique_id::uuid = auth.uid())
    WITH CHECK (unique_id::uuid = auth.uid());

-- ------------------------------------------
-- Folders Policy
-- Access through user_id -> users.unique_id
-- ------------------------------------------
CREATE POLICY "Users can manage their own folders"
    ON folders
    FOR ALL
    USING (
        user_id IN (SELECT id FROM users WHERE unique_id::uuid = auth.uid())
    )
    WITH CHECK (
        user_id IN (SELECT id FROM users WHERE unique_id::uuid = auth.uid())
    );

-- ------------------------------------------
-- Resources Policy
-- Access through folder_id -> folders -> user_id -> users.unique_id
-- ------------------------------------------
CREATE POLICY "Users can manage their own resources"
    ON resources
    FOR ALL
    USING (
        folder_id IN (
            SELECT f.id FROM folders f 
            JOIN users u ON f.user_id = u.id 
            WHERE u.unique_id::uuid = auth.uid()
        )
    )
    WITH CHECK (
        folder_id IN (
            SELECT f.id FROM folders f 
            JOIN users u ON f.user_id = u.id 
            WHERE u.unique_id::uuid = auth.uid()
        )
    );

-- ------------------------------------------
-- Notes Policy
-- Access through folder_id -> folders -> user_id -> users.unique_id
-- ------------------------------------------
CREATE POLICY "Users can manage their own notes"
    ON notes
    FOR ALL
    USING (
        folder_id IN (
            SELECT f.id FROM folders f 
            JOIN users u ON f.user_id = u.id 
            WHERE u.unique_id::uuid = auth.uid()
        )
    )
    WITH CHECK (
        folder_id IN (
            SELECT f.id FROM folders f 
            JOIN users u ON f.user_id = u.id 
            WHERE u.unique_id::uuid = auth.uid()
        )
    );

-- ------------------------------------------
-- Tasks Policy
-- Access through folder_id -> folders -> user_id -> users.unique_id
-- ------------------------------------------
CREATE POLICY "Users can manage their own tasks"
    ON tasks
    FOR ALL
    USING (
        folder_id IN (
            SELECT f.id FROM folders f 
            JOIN users u ON f.user_id = u.id 
            WHERE u.unique_id::uuid = auth.uid()
        )
    )
    WITH CHECK (
        folder_id IN (
            SELECT f.id FROM folders f 
            JOIN users u ON f.user_id = u.id 
            WHERE u.unique_id::uuid = auth.uid()
        )
    );

-- ------------------------------------------
-- Chat History Policy
-- Access through user_id directly
-- ------------------------------------------
CREATE POLICY "Users can manage their own chat history"
    ON chat_history
    FOR ALL
    USING (
        user_id IN (SELECT id FROM users WHERE unique_id::uuid = auth.uid())
    )
    WITH CHECK (
        user_id IN (SELECT id FROM users WHERE unique_id::uuid = auth.uid())
    );

-- ------------------------------------------
-- External Resources Policy
-- Access through folder_id -> folders -> user_id -> users.unique_id
-- ------------------------------------------
CREATE POLICY "Users can manage their own external resources"
    ON external_resources
    FOR ALL
    USING (
        folder_id IN (
            SELECT f.id FROM folders f 
            JOIN users u ON f.user_id = u.id 
            WHERE u.unique_id::uuid = auth.uid()
        )
    )
    WITH CHECK (
        folder_id IN (
            SELECT f.id FROM folders f 
            JOIN users u ON f.user_id = u.id 
            WHERE u.unique_id::uuid = auth.uid()
        )
    );

-- ------------------------------------------
-- Feedback Policy
-- Access through user_id directly
-- ------------------------------------------
CREATE POLICY "Users can manage their own feedback"
    ON feedback
    FOR ALL
    USING (
        user_id IN (SELECT id FROM users WHERE unique_id::uuid = auth.uid())
    )
    WITH CHECK (
        user_id IN (SELECT id FROM users WHERE unique_id::uuid = auth.uid())
    );

-- ------------------------------------------
-- Audit Log Policy
-- Access through user_id directly
-- ------------------------------------------
CREATE POLICY "Users can manage their own audit log"
    ON audit_log
    FOR ALL
    USING (
        user_id IN (SELECT id FROM users WHERE unique_id::uuid = auth.uid())
    )
    WITH CHECK (
        user_id IN (SELECT id FROM users WHERE unique_id::uuid = auth.uid())
    );
