-- Apply after 005. Configure agent_writer authentication separately.
BEGIN;
SET LOCAL lock_timeout = '5s';

CREATE TABLE public.agent_runs (
    run_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    status text NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'completed', 'stopped', 'failed')),
    goal text NOT NULL CHECK (btrim(goal) <> ''),
    steps jsonb NOT NULL DEFAULT '[]'::jsonb CHECK (jsonb_typeof(steps) = 'array'),
    tokens_in integer CHECK (tokens_in >= 0),
    tokens_out integer CHECK (tokens_out >= 0),
    cost_usd numeric NOT NULL DEFAULT 0 CHECK (cost_usd >= 0),
    CHECK (finished_at IS NULL OR finished_at >= started_at),
    CHECK ((status = 'running') = (finished_at IS NULL))
);

CREATE TABLE public.agent_proposals (
    proposal_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id bigint NOT NULL REFERENCES public.agent_runs (run_id) ON DELETE RESTRICT,
    created_at timestamptz NOT NULL DEFAULT now(),
    content text NOT NULL CHECK (btrim(content) <> ''),
    evidence jsonb NOT NULL CHECK (jsonb_typeof(evidence) = 'object'),
    status text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'accepted', 'rejected')),
    reviewed_at timestamptz,
    reviewer_note text,
    CHECK ((status = 'pending') = (reviewed_at IS NULL)),
    CHECK (reviewed_at IS NULL OR reviewed_at >= created_at)
);

ALTER TABLE public.agent_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agent_proposals ENABLE ROW LEVEL SECURITY;

CREATE ROLE agent_writer LOGIN NOINHERIT NOSUPERUSER NOCREATEDB
    NOCREATEROLE NOREPLICATION NOBYPASSRLS;

REVOKE ALL ON TABLE public.agent_runs, public.agent_proposals
    FROM PUBLIC, anon, authenticated, app_reader, agent_writer;

GRANT USAGE ON SCHEMA public TO agent_writer;
GRANT SELECT ON TABLE public.countries, public.indicators, public.observations,
    public.sync_runs, public.agent_runs, public.agent_proposals TO agent_writer;
GRANT INSERT, UPDATE ON TABLE public.agent_runs TO agent_writer;
GRANT INSERT (run_id, content, evidence) ON public.agent_proposals TO agent_writer;

GRANT SELECT ON TABLE public.agent_runs, public.agent_proposals TO app_reader;
GRANT UPDATE (status, reviewed_at, reviewer_note) ON public.agent_proposals TO app_reader;

CREATE POLICY sync_runs_agent_writer_select ON public.sync_runs
    FOR SELECT TO agent_writer USING (true);
CREATE POLICY agent_runs_read ON public.agent_runs
    FOR SELECT TO agent_writer, app_reader USING (true);
CREATE POLICY agent_runs_insert ON public.agent_runs
    FOR INSERT TO agent_writer WITH CHECK (true);
CREATE POLICY agent_runs_update ON public.agent_runs
    FOR UPDATE TO agent_writer USING (true) WITH CHECK (true);
CREATE POLICY agent_proposals_read ON public.agent_proposals
    FOR SELECT TO agent_writer, app_reader USING (true);
CREATE POLICY agent_proposals_insert ON public.agent_proposals
    FOR INSERT TO agent_writer WITH CHECK (status = 'pending');
CREATE POLICY agent_proposals_review ON public.agent_proposals
    FOR UPDATE TO app_reader
    USING (status = 'pending') WITH CHECK (status IN ('accepted', 'rejected'));

-- Check effective access, including privileges granted to PUBLIC.
DO $$
DECLARE
    role_name name;
    role_oid oid;
    relation record;
    col name;
    privilege text;
    can_insert boolean;
    can_update boolean;
    can_read boolean;
BEGIN
    FOREACH role_name IN ARRAY ARRAY['agent_writer', 'app_reader', 'anon', 'authenticated']::name[]
    LOOP
        IF role_name IN ('agent_writer', 'app_reader') THEN
            SELECT oid INTO role_oid FROM pg_roles
            WHERE rolname = role_name AND rolcanlogin AND NOT
                (rolinherit OR rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls);
            IF role_oid IS NULL OR EXISTS (SELECT FROM pg_auth_members WHERE member = role_oid)
                OR NOT has_schema_privilege(role_name, 'public', 'USAGE')
                OR has_database_privilege(role_name, current_database(), 'CREATE')
                OR has_schema_privilege(role_name, 'public', 'CREATE') THEN
                RAISE EXCEPTION '% has unexpected role attributes, memberships, or schema access', role_name;
            END IF;
        END IF;

        FOR relation IN
            SELECT c.oid, c.relname, c.relowner, c.relrowsecurity
            FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relname IN
                ('countries', 'indicators', 'observations', 'sync_runs', 'agent_runs', 'agent_proposals')
        LOOP
            can_read := role_name IN ('agent_writer', 'app_reader');
            IF NOT can_read AND relation.relname NOT IN ('agent_runs', 'agent_proposals') THEN
                CONTINUE;
            END IF;
            IF can_read AND relation.relowner = role_oid THEN
                RAISE EXCEPTION '% owns %', role_name, relation.relname;
            END IF;
            IF relation.relname IN ('sync_runs', 'agent_runs', 'agent_proposals')
                AND NOT relation.relrowsecurity THEN
                RAISE EXCEPTION 'RLS is disabled on %', relation.relname;
            END IF;
            can_insert := role_name = 'agent_writer' AND relation.relname = 'agent_runs';
            can_update := can_insert;
            IF has_table_privilege(role_name, relation.oid, 'SELECT') <> can_read
                OR has_table_privilege(role_name, relation.oid, 'INSERT') <> can_insert
                OR has_table_privilege(role_name, relation.oid, 'UPDATE') <> can_update
                OR has_table_privilege(role_name, relation.oid, 'DELETE, TRUNCATE, REFERENCES, TRIGGER') THEN
                RAISE EXCEPTION '% has unexpected table privileges on %', role_name, relation.relname;
            END IF;

            FOR col IN SELECT attname FROM pg_attribute
                WHERE attrelid = relation.oid AND attnum > 0 AND NOT attisdropped
            LOOP
                FOREACH privilege IN ARRAY ARRAY['SELECT', 'INSERT', 'UPDATE', 'REFERENCES']
                LOOP
                    IF has_column_privilege(role_name, relation.oid, col, privilege) <>
                        (CASE privilege
                            WHEN 'SELECT' THEN can_read
                            WHEN 'INSERT' THEN can_insert OR (role_name = 'agent_writer'
                                AND relation.relname = 'agent_proposals'
                                AND col IN ('run_id', 'content', 'evidence'))
                            WHEN 'UPDATE' THEN can_update OR (role_name = 'app_reader'
                                AND relation.relname = 'agent_proposals'
                                AND col IN ('status', 'reviewed_at', 'reviewer_note'))
                            ELSE false
                        END)
                        OR has_column_privilege(role_name, relation.oid, col, privilege || ' WITH GRANT OPTION')
                    THEN
                        RAISE EXCEPTION '% has unexpected % privileges on %.%',
                            role_name, privilege, relation.relname, col;
                    END IF;
                END LOOP;
            END LOOP;
        END LOOP;
    END LOOP;
END;
$$;

COMMIT;
