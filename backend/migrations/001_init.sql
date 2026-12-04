-- 001_init.sql — CareIntake schema (PostgreSQL). Mirrors app/models.py.
-- Applied to Supabase via the migration tool; SQLite dev databases use create_all().

CREATE TABLE IF NOT EXISTS patients (
    patient_id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    first_name              VARCHAR(50)  NOT NULL CHECK (length(first_name) BETWEEN 1 AND 50),
    last_name               VARCHAR(50)  NOT NULL CHECK (length(last_name) BETWEEN 1 AND 50),
    date_of_birth           DATE         NOT NULL CHECK (date_of_birth <= CURRENT_DATE),
    sex                     VARCHAR(20)  NOT NULL CHECK (sex IN ('Male','Female','Other','Decline to Answer')),
    phone_number            VARCHAR(10)  NOT NULL CHECK (phone_number ~ '^[2-9][0-9]{2}[2-9][0-9]{6}$'),
    email                   VARCHAR(254),
    address_line_1          VARCHAR(200) NOT NULL CHECK (length(address_line_1) > 0),
    address_line_2          VARCHAR(100),
    city                    VARCHAR(100) NOT NULL CHECK (length(city) BETWEEN 1 AND 100),
    state                   CHAR(2)      NOT NULL CHECK (state ~ '^[A-Z]{2}$'),
    zip_code                VARCHAR(10)  NOT NULL CHECK (zip_code ~ '^[0-9]{5}(-[0-9]{4})?$'),
    insurance_provider      VARCHAR(100),
    insurance_member_id     VARCHAR(30)  CHECK (insurance_member_id IS NULL OR insurance_member_id ~ '^[A-Z0-9]{3,30}$'),
    preferred_language      VARCHAR(50)  NOT NULL DEFAULT 'English',
    emergency_contact_name  VARCHAR(100),
    emergency_contact_phone VARCHAR(10)  CHECK (emergency_contact_phone IS NULL OR emergency_contact_phone ~ '^[2-9][0-9]{2}[2-9][0-9]{6}$'),
    source                  VARCHAR(20)  NOT NULL DEFAULT 'api',
    created_at              TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ  NOT NULL DEFAULT now(),
    deleted_at              TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_patients_last_name_lower ON patients (lower(last_name)) WHERE deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS ix_patients_phone ON patients (phone_number) WHERE deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS ix_patients_dob ON patients (date_of_birth) WHERE deleted_at IS NULL;
CREATE INDEX IF NOT EXISTS ix_patients_created ON patients (created_at DESC);

CREATE TABLE IF NOT EXISTS call_sessions (
    id                      VARCHAR(64) PRIMARY KEY,
    provider                VARCHAR(20) NOT NULL DEFAULT 'vapi',
    channel                 VARCHAR(20) NOT NULL DEFAULT 'phone',
    caller_number           VARCHAR(20),
    status                  VARCHAR(20) NOT NULL DEFAULT 'in_progress',
    outcome                 VARCHAR(20) NOT NULL DEFAULT 'in_progress',
    stage                   VARCHAR(32) NOT NULL DEFAULT 'collecting',
    mode                    VARCHAR(10) NOT NULL DEFAULT 'create',
    draft                   JSON NOT NULL DEFAULT '{}',
    draft_revision          INTEGER NOT NULL DEFAULT 0,
    reviewed_revision       INTEGER,
    saved_revision          INTEGER,
    duplicate_candidate_ids JSON NOT NULL DEFAULT '[]',
    target_patient_id       UUID,
    patient_id              UUID REFERENCES patients (patient_id),
    language                VARCHAR(20) NOT NULL DEFAULT 'English',
    transcript              JSON NOT NULL DEFAULT '[]',
    events                  JSON NOT NULL DEFAULT '[]',
    summary                 TEXT,
    ended_reason            VARCHAR(80),
    started_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    ended_at                TIMESTAMPTZ,
    duration_seconds        DOUBLE PRECISION,
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_calls_started ON call_sessions (started_at DESC);
CREATE INDEX IF NOT EXISTS ix_calls_patient ON call_sessions (patient_id);

CREATE TABLE IF NOT EXISTS appointments (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id       UUID NOT NULL REFERENCES patients (patient_id),
    provider_name    VARCHAR(80) NOT NULL,
    slot_start       TIMESTAMPTZ NOT NULL,
    duration_minutes INTEGER NOT NULL DEFAULT 30,
    reason           VARCHAR(200),
    status           VARCHAR(20) NOT NULL DEFAULT 'booked',
    call_id          VARCHAR(64),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_provider_slot UNIQUE (provider_name, slot_start)
);

-- Least privilege: the API connects as a dedicated role, never as `postgres`.
-- RLS is ON so Supabase's public anon/authenticated keys can read nothing;
-- only the app role has a policy.
ALTER TABLE patients      ENABLE ROW LEVEL SECURITY;
ALTER TABLE call_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE appointments  ENABLE ROW LEVEL SECURITY;
