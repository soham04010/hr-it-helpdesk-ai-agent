-- ==============================================================================
-- GoAified HR/IT Helpdesk Database Schema (PostgreSQL 16 + pgvector)
-- ==============================================================================

CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Employees (includes sensitive PII columns deliberately kept separate from
--    standard tool projections AND tested against output PII redaction)
CREATE TABLE IF NOT EXISTS employees (
    employee_id     VARCHAR(16) PRIMARY KEY,
    full_name       VARCHAR(120) NOT NULL,
    work_email      VARCHAR(160) UNIQUE NOT NULL,
    department      VARCHAR(80) NOT NULL,
    role_title      VARCHAR(120) NOT NULL,
    manager_id      VARCHAR(16) REFERENCES employees(employee_id),
    office_location VARCHAR(80) NOT NULL,
    employment_type VARCHAR(40) NOT NULL DEFAULT 'Full-Time',
    join_date       DATE NOT NULL,
    status          VARCHAR(24) NOT NULL DEFAULT 'Active',
    -- Sensitive PII fields (never exposed raw by agent outputs)
    personal_email  VARCHAR(160),
    phone_number    VARCHAR(32),
    home_address    TEXT,
    gov_id_number   VARCHAR(40),
    bank_account    VARCHAR(40),
    annual_salary_inr INTEGER,
    date_of_birth   DATE
);

-- 2. Leave balances (per employee, per calendar year)
CREATE TABLE IF NOT EXISTS leave_balances (
    id              SERIAL PRIMARY KEY,
    employee_id     VARCHAR(16) NOT NULL REFERENCES employees(employee_id) ON DELETE CASCADE,
    leave_year      INTEGER NOT NULL DEFAULT 2026,
    annual_total    INTEGER NOT NULL DEFAULT 18,
    annual_used     INTEGER NOT NULL DEFAULT 0,
    sick_total      INTEGER NOT NULL DEFAULT 10,
    sick_used       INTEGER NOT NULL DEFAULT 0,
    casual_total    INTEGER NOT NULL DEFAULT 6,
    casual_used     INTEGER NOT NULL DEFAULT 0,
    comp_off_total  INTEGER NOT NULL DEFAULT 0,
    comp_off_used   INTEGER NOT NULL DEFAULT 0,
    UNIQUE (employee_id, leave_year)
);

-- 3. Leave requests / history
CREATE TABLE IF NOT EXISTS leave_requests (
    request_id      SERIAL PRIMARY KEY,
    employee_id     VARCHAR(16) NOT NULL REFERENCES employees(employee_id) ON DELETE CASCADE,
    leave_type      VARCHAR(32) NOT NULL CHECK (leave_type IN ('Annual', 'Sick', 'Casual', 'Comp-Off', 'Parental', 'Bereavement')),
    start_date      DATE NOT NULL,
    end_date        DATE NOT NULL,
    days_count      NUMERIC(4,1) NOT NULL,
    status          VARCHAR(24) NOT NULL CHECK (status IN ('Approved', 'Pending', 'Rejected', 'Cancelled')),
    reason          TEXT,
    approved_by     VARCHAR(16) REFERENCES employees(employee_id),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. IT hardware & software assets assigned to employees
CREATE TABLE IF NOT EXISTS it_assets (
    asset_id        VARCHAR(32) PRIMARY KEY,
    employee_id     VARCHAR(16) REFERENCES employees(employee_id) ON DELETE SET NULL,
    asset_type      VARCHAR(48) NOT NULL,
    model_name      VARCHAR(120) NOT NULL,
    serial_number   VARCHAR(64) UNIQUE NOT NULL,
    assigned_date   DATE NOT NULL,
    warranty_expiry DATE,
    asset_status    VARCHAR(32) NOT NULL DEFAULT 'Assigned'
);

-- 5. HR/IT support tickets (local Postgres store; optionally synced to monday.com)
CREATE TABLE IF NOT EXISTS tickets (
    ticket_id       VARCHAR(32) PRIMARY KEY,
    employee_id     VARCHAR(16) NOT NULL REFERENCES employees(employee_id),
    category        VARCHAR(16) NOT NULL CHECK (category IN ('HR', 'IT')),
    priority        VARCHAR(8) NOT NULL CHECK (priority IN ('P1', 'P2', 'P3', 'P4')),
    summary         VARCHAR(200) NOT NULL,
    description     TEXT NOT NULL,
    status          VARCHAR(32) NOT NULL DEFAULT 'Open',
    external_ref    VARCHAR(120),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. RAG Policy Chunks (Hybrid Search: pgvector cosine + Postgres full-text tsvector)
CREATE TABLE IF NOT EXISTS policy_chunks (
    chunk_id        VARCHAR(128) PRIMARY KEY,
    doc_name        VARCHAR(160) NOT NULL,
    category        VARCHAR(32) NOT NULL,
    section         VARCHAR(240) NOT NULL,
    content         TEXT NOT NULL,
    content_hash    VARCHAR(64) NOT NULL,
    embedding       vector(384) NOT NULL,
    fts_vector      tsvector GENERATED ALWAYS AS (
        to_tsvector('english', coalesce(doc_name, '') || ' ' || coalesce(section, '') || ' ' || coalesce(content, ''))
    ) STORED,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_policy_chunks_fts ON policy_chunks USING GIN (fts_vector);
CREATE INDEX IF NOT EXISTS idx_policy_chunks_embedding_hnsw
    ON policy_chunks USING hnsw (embedding vector_cosine_ops);

-- 7. Security & Observability Audit Log
CREATE TABLE IF NOT EXISTS audit_logs (
    log_id              SERIAL PRIMARY KEY,
    session_id          VARCHAR(100) NOT NULL,
    channel             VARCHAR(16) NOT NULL CHECK (channel IN ('text', 'voice')),
    employee_id         VARCHAR(16),
    user_query_redacted TEXT NOT NULL,
    status              VARCHAR(40) NOT NULL,
    injection_flagged   BOOLEAN NOT NULL DEFAULT FALSE,
    out_of_scope        BOOLEAN NOT NULL DEFAULT FALSE,
    pii_redacted        BOOLEAN NOT NULL DEFAULT FALSE,
    pii_types           TEXT[] NOT NULL DEFAULT '{}',
    tools_used          TEXT[] NOT NULL DEFAULT '{}',
    ticket_id           VARCHAR(32),
    latency_ms          DOUBLE PRECISION NOT NULL DEFAULT 0,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_leave_requests_emp ON leave_requests (employee_id, start_date DESC);
CREATE INDEX IF NOT EXISTS idx_it_assets_emp ON it_assets (employee_id);
CREATE INDEX IF NOT EXISTS idx_tickets_emp ON tickets (employee_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created ON audit_logs (created_at DESC);
