CREATE TABLE IF NOT EXISTS uav_runs (
 run_id UUID PRIMARY KEY, updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 status TEXT NOT NULL, sequence BIGINT NOT NULL CHECK(sequence >= 0),
 payload JSONB NOT NULL
);
CREATE TABLE IF NOT EXISTS uav_active (
 singleton BOOLEAN PRIMARY KEY DEFAULT TRUE CHECK(singleton),
 run_id UUID NOT NULL REFERENCES uav_runs(run_id)
);
CREATE TABLE IF NOT EXISTS uav_telemetry (
 run_id UUID NOT NULL REFERENCES uav_runs(run_id), uav_id TEXT NOT NULL,
 time_s DOUBLE PRECISION NOT NULL CHECK(time_s >= 0),
 x DOUBLE PRECISION NOT NULL, y DOUBLE PRECISION NOT NULL, z DOUBLE PRECISION NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('waiting','pickup','flying','delivery','completed')),
 PRIMARY KEY(run_id, uav_id, time_s)
);
CREATE TABLE IF NOT EXISTS uav_orders (
 run_id UUID NOT NULL REFERENCES uav_runs(run_id), order_id TEXT NOT NULL,
 data JSONB NOT NULL, PRIMARY KEY(run_id, order_id)
);
CREATE TABLE IF NOT EXISTS uav_fleet (
 run_id UUID NOT NULL REFERENCES uav_runs(run_id), uav_id TEXT NOT NULL,
 data JSONB NOT NULL, PRIMARY KEY(run_id, uav_id)
);
CREATE TABLE IF NOT EXISTS uav_records (
 run_id UUID NOT NULL REFERENCES uav_runs(run_id), kind TEXT NOT NULL,
 record_index BIGINT NOT NULL, data JSONB NOT NULL,
 PRIMARY KEY(run_id, kind, record_index)
);
CREATE INDEX IF NOT EXISTS uav_runs_recent ON uav_runs(updated_at DESC);
CREATE INDEX IF NOT EXISTS uav_events_type ON uav_records ((data->>'event_type')) WHERE kind='events';
