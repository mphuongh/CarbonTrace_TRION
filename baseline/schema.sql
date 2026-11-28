-- PostgreSQL baseline with role checks in application transaction + audit log.
-- Educational-only benchmark, never proof that blockchain outperforms PostgreSQL.
CREATE TABLE IF NOT EXISTS project (
    id TEXT PRIMARY KEY, quota BIGINT NOT NULL CHECK (quota > 0),
    issued BIGINT NOT NULL DEFAULT 0 CHECK (issued >= 0),
    retired BIGINT NOT NULL DEFAULT 0 CHECK (retired >= 0),
    CHECK (retired <= issued), CHECK (issued <= quota)
);
CREATE TABLE IF NOT EXISTS audit_log (
    event_id BIGSERIAL PRIMARY KEY,
    operation_id TEXT NOT NULL UNIQUE,
    project_id TEXT NOT NULL REFERENCES project(id),
    actor TEXT NOT NULL,
    action TEXT NOT NULL CHECK (action IN ('issue','retire')),
    amount BIGINT NOT NULL CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS audit_project_idx ON audit_log(project_id);
