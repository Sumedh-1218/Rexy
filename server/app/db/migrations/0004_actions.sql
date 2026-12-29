ALTER TABLE meetings ADD COLUMN IF NOT EXISTS rexy_mock boolean NOT NULL DEFAULT false;
ALTER TABLE audit_log ADD COLUMN IF NOT EXISTS approval_id integer;
ALTER TABLE audit_log ADD COLUMN IF NOT EXISTS provider text;
CREATE INDEX IF NOT EXISTS rexy_pending ON approvals (status,ts);
CREATE INDEX IF NOT EXISTS rexy_decisions ON audit_log (approval_id);
INSERT INTO meetings (user_id,title,start_at,end_at,attendees_json,location,rexy_mock)
SELECT 1, title, start_time, start_time + interval '30 minutes','[]','Studio',true
FROM (SELECT title, ((now() AT TIME ZONE 'Asia/Kolkata')::date + days + time '10:00')
       AT TIME ZONE 'Asia/Kolkata' AS start_time
      FROM (VALUES ('Prototype review',1), ('Design sync',2)) AS samples(title,days)) s
WHERE NOT EXISTS (SELECT 1 FROM meetings WHERE rexy_mock);
