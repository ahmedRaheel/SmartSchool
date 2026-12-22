-- Apply explicitly to PostgreSQL after Admissions migrations. Opt-in tenants only.
CREATE TABLE IF NOT EXISTS admission.flowmind_subscriptions (tenant_id uuid PRIMARY KEY);
CREATE TABLE IF NOT EXISTS admission.flowmind_outbox (
 id text PRIMARY KEY, tenant_id uuid NOT NULL, student_id uuid NOT NULL,
 attempts integer NOT NULL DEFAULT 0, next_at timestamptz NOT NULL DEFAULT now(), sent boolean NOT NULL DEFAULT false
);
CREATE INDEX IF NOT EXISTS ix_flowmind_admissions_ready ON admission.flowmind_outbox(sent,next_at);
CREATE OR REPLACE FUNCTION admission.queue_flowmind_admission() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.student_id IS NOT NULL AND (TG_OP = 'INSERT' OR OLD.student_id IS NULL)
    AND EXISTS (SELECT 1 FROM admission.flowmind_subscriptions WHERE tenant_id=NEW.tenant_id) THEN
  INSERT INTO admission.flowmind_outbox(id,tenant_id,student_id)
   VALUES(NEW.application_id::text,NEW.tenant_id,NEW.student_id) ON CONFLICT(id) DO NOTHING;
 END IF;
 RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS flowmind_admission ON admission.student_application;
CREATE TRIGGER flowmind_admission AFTER INSERT OR UPDATE OF student_id ON admission.student_application
 FOR EACH ROW EXECUTE FUNCTION admission.queue_flowmind_admission();
