-- ════════════════════════���═════════════════════��════════════════
-- NDT Face Platform — Flat Public Schema (Single-Org)
-- ════════════════════════════════════��══════════════════════════

-- Enable extensions
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ─── Settings (singleton — global sozlamalar) ────────────────

CREATE TABLE IF NOT EXISTS settings (
    id          INTEGER PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    name        VARCHAR(255) NOT NULL DEFAULT 'NDT',
    settings    JSONB DEFAULT '{
        "mode": "1:N",
        "anti_spoofing": false,
        "threshold": 0.45,
        "recognition_model": "ArcFace",
        "detection_model": "RetinaFace",
        "embedding_dim": 512,
        "webhook_url": null,
        "allowed_ips": [],
        "adaptive_learning": false,
        "adaptive_weight": 0.3
    }'::jsonb,
    updated_at  TIMESTAMPTZ DEFAULT NOW()
);

INSERT INTO settings (id, name) VALUES (1, 'NDT') ON CONFLICT DO NOTHING;

-- ─── Admins ─────────────────────────────���────────────────────

CREATE TABLE IF NOT EXISTS admins (
    id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    username      VARCHAR(100) UNIQUE NOT NULL,
    email         VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role          VARCHAR(20) DEFAULT 'admin'
                  CHECK (role IN ('admin', 'viewer')),
    face_enrolled BOOLEAN DEFAULT FALSE,
    is_active     BOOLEAN DEFAULT TRUE,
    last_login_at TIMESTAMPTZ,
    created_at    TIMESTAMPTZ DEFAULT NOW()
);

-- ─── Persons ─────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS persons (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    external_id VARCHAR(255) UNIQUE NOT NULL,
    metadata    JSONB DEFAULT '{}'::jsonb,
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ─── Face Embeddings ─────────────────────────────────────────

CREATE TABLE IF NOT EXISTS face_embeddings (
    id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    person_id  UUID NOT NULL REFERENCES persons(id) ON DELETE CASCADE,
    embedding  vector(512) NOT NULL,
    quality    FLOAT DEFAULT 0.0,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_emb_person  ON face_embeddings(person_id);
CREATE INDEX IF NOT EXISTS idx_emb_vector  ON face_embeddings
    USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- ─── Person Photos ───────────────────────────────────────────

CREATE TABLE IF NOT EXISTS person_photos (
    id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    person_id  UUID NOT NULL REFERENCES persons(id) ON DELETE CASCADE,
    photo_b64  TEXT NOT NULL,
    is_current BOOLEAN DEFAULT TRUE,
    quality    FLOAT DEFAULT 0.0,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_photos_person ON person_photos(person_id, is_current);

-- ─── Divisions (Bo'limlar) ───────────────────────────────────

CREATE TABLE IF NOT EXISTS divisions (
    id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name       VARCHAR(100) NOT NULL,
    slug       VARCHAR(100) UNIQUE NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS division_persons (
    division_id UUID REFERENCES divisions(id) ON DELETE CASCADE,
    person_id   UUID REFERENCES persons(id)   ON DELETE CASCADE,
    added_at    TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (division_id, person_id)
);

CREATE INDEX IF NOT EXISTS idx_div_persons_div ON division_persons(division_id);
-- person_id bo'yicha FK indeks — "person qaysi loyihalarda" so'rovlari va
-- persons o'chirilishidagi CASCADE seq-scan qilmasligi uchun
CREATE INDEX IF NOT EXISTS idx_div_persons_person ON division_persons(person_id);

-- ─── Projects (Loyihalar) ──────────────────────���─────────────

CREATE TABLE IF NOT EXISTS projects (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name        VARCHAR(255) NOT NULL,
    key         VARCHAR(64) UNIQUE NOT NULL,       -- proj-xxxx (tashqi API kalit)
    description TEXT,
    is_active   BOOLEAN DEFAULT TRUE,
    settings    JSONB DEFAULT '{
        "enabled_apis": ["enroll","verify","identify","compare_faces","analyze","employees_read","employees_write","logs_read"],
        "threshold": 0.45,
        "anti_spoofing": false
    }'::jsonb,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ─── Project ↔ Person ─────────────────────────────��──────────

CREATE TABLE IF NOT EXISTS project_persons (
    project_id UUID REFERENCES projects(id) ON DELETE CASCADE,
    person_id  UUID REFERENCES persons(id)  ON DELETE CASCADE,
    added_at   TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (project_id, person_id)
);

CREATE INDEX IF NOT EXISTS idx_proj_persons_proj ON project_persons(project_id);
CREATE INDEX IF NOT EXISTS idx_proj_persons_person ON project_persons(person_id);

-- ─── Project ↔ Division ─────────────────────────────────────

CREATE TABLE IF NOT EXISTS project_divisions (
    project_id  UUID REFERENCES projects(id)  ON DELETE CASCADE,
    division_id UUID REFERENCES divisions(id) ON DELETE CASCADE,
    added_at    TIMESTAMPTZ DEFAULT NOW(),
    PRIMARY KEY (project_id, division_id)
);

-- ─── Audit Logs ──────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS audit_logs (
    id              BIGSERIAL PRIMARY KEY,
    action          VARCHAR(50) NOT NULL,
    person_id       VARCHAR(255),
    dept_slug       VARCHAR(100),
    result          VARCHAR(30),
    confidence      FLOAT,
    liveness_score  FLOAT,
    model           VARCHAR(50),
    detection_model VARCHAR(50),
    latency_ms      INTEGER,
    ip_address      VARCHAR(45),
    api_key_prefix  VARCHAR(20),
    request_id      UUID DEFAULT uuid_generate_v4(),
    error_msg       TEXT,
    project_key     VARCHAR(64),
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_audit_created     ON audit_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_action      ON audit_logs(action);
CREATE INDEX IF NOT EXISTS idx_audit_result      ON audit_logs(result);
CREATE INDEX IF NOT EXISTS idx_audit_person      ON audit_logs(person_id);
CREATE INDEX IF NOT EXISTS idx_audit_project_key ON audit_logs(project_key);

-- ─── Compare Snapshots ──────────────────────────────���────────

CREATE TABLE IF NOT EXISTS compare_snapshots (
    id         BIGSERIAL PRIMARY KEY,
    request_id UUID UNIQUE NOT NULL,
    ref_photo  TEXT,
    live_photo TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_compare_snap_rid     ON compare_snapshots(request_id);
CREATE INDEX IF NOT EXISTS idx_compare_snap_created ON compare_snapshots(created_at DESC);

-- ─── Person Verify Snapshots ─────────────────────────────────

CREATE TABLE IF NOT EXISTS person_verify_snapshots (
    id         BIGSERIAL PRIMARY KEY,
    person_id  VARCHAR(255),
    ref_photo  TEXT,
    live_photo TEXT,
    embedding  vector(512),
    similarity FLOAT,
    result     VARCHAR(30),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_pvs_person  ON person_verify_snapshots(person_id);
CREATE INDEX IF NOT EXISTS idx_pvs_created ON person_verify_snapshots(created_at DESC);

-- ─── Boshlang'ich admin ──────────────────────────────────────
-- DIQQAT: admin bu yerda seed QILINMAYDI. Auth servisi startup'da
-- ADMIN_USERNAME/ADMIN_PASSWORD env'laridan yaratadi (agar hech qanday
-- admin bo'lmasa). Bu maxfiy ma'lumot repo/DB'da saqlanmasligi uchun.
--
-- Demo loyiha ham seed qilinmaydi — kalitlar admin panel orqali yaratiladi.
-- (Ilgari bu yerda commit qilingan public kalit bor edi — xavfsizlik uchun olib tashlandi.)
