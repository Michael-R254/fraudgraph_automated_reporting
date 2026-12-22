-- The record of every run and every evidence pack. Safe to run again.

CREATE TABLE IF NOT EXISTS runs (
    run_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now(),
    dataset text NOT NULL,
    data_fingerprint text NOT NULL,
    answers_fingerprint text NOT NULL,
    settings jsonb NOT NULL,
    code_version text NOT NULL,     -- the Git commit
    unsaved_code boolean NOT NULL   -- true: the code had changes that were not in that commit
);

CREATE TABLE IF NOT EXISTS packs (
    pack_id text NOT NULL,
    version integer NOT NULL CHECK (version > 0),
    content text NOT NULL,          -- text, not jsonb, which would reorder it and break the fingerprint
    fingerprint text NOT NULL,
    PRIMARY KEY (pack_id, version)
);

CREATE TABLE IF NOT EXISTS run_packs (
    run_id bigint NOT NULL REFERENCES runs,
    pack_id text NOT NULL,
    version integer NOT NULL,
    PRIMARY KEY (run_id, pack_id),
    FOREIGN KEY (pack_id, version) REFERENCES packs
);

-- Human decisions, kept apart from the locked packs (decision 47). The newest one for a claim
-- in a run is the current decision. Changing one's mind adds a row.
CREATE TABLE IF NOT EXISTS decisions (
    decision_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    made_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    run_id bigint NOT NULL,
    pack_id text NOT NULL,
    decision text NOT NULL CHECK (decision IN ('confirm', 'dismiss', 'request more information')),
    reviewer text NOT NULL CHECK (reviewer ~ '^[A-Z]{2,4}$'),  -- initials
    note text NOT NULL CHECK (length(note) BETWEEN 1 AND 500),
    FOREIGN KEY (run_id, pack_id) REFERENCES run_packs  -- only a claim the run listed for review
);

CREATE OR REPLACE FUNCTION refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% is a permanent record. % is not allowed', TG_TABLE_NAME, TG_OP;
END $$;

CREATE OR REPLACE TRIGGER permanent BEFORE UPDATE OR DELETE OR TRUNCATE ON runs
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change();
CREATE OR REPLACE TRIGGER permanent BEFORE UPDATE OR DELETE OR TRUNCATE ON packs
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change();
CREATE OR REPLACE TRIGGER permanent BEFORE UPDATE OR DELETE OR TRUNCATE ON run_packs
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change();
CREATE OR REPLACE TRIGGER permanent BEFORE UPDATE OR DELETE OR TRUNCATE ON decisions
    FOR EACH STATEMENT EXECUTE FUNCTION refuse_change();
