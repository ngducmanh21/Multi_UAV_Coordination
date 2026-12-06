"""Atomic run persistence; DATABASE_URL selects PostgreSQL, otherwise local files."""

import hashlib
import json
from pathlib import Path
import uuid


def summary(data):
    s = data["snapshot"]
    return {
        k: s.get(k)
        for k in (
            "run_id",
            "sim_time",
            "status",
            "control_state",
            "policy",
            "failure_reason",
            "metrics",
        )
    }


class FileStore:
    kind = "json"

    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, data):
        run_id = str(uuid.UUID(data["run_id"]))
        path = self.root / (run_id + ".json")
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
        temporary.replace(path)
        active = self.root / "active.tmp"
        active.write_text(run_id, encoding="utf-8")
        active.replace(self.root / "active.txt")

    def load(self, run_id=None):
        if run_id is None:
            active = self.root / "active.txt"
            if not active.exists():
                return None
            run_id = active.read_text().strip()
        path = self.root / (str(uuid.UUID(run_id)) + ".json")
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def list(self, limit=50):
        paths = sorted(
            self.root.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True
        )
        return [
            summary(json.loads(p.read_text(encoding="utf-8"))) for p in paths[:limit]
        ]

    def health(self):
        return True

    def close(self):
        pass


class PostgresStore:
    kind = "postgresql"

    def __init__(self, url, exclusive=True):
        import psycopg

        self.url = url
        self.lease = psycopg.connect(url, autocommit=True, connect_timeout=5)
        if (
            exclusive
            and not self.lease.execute(
                "SELECT pg_try_advisory_lock(71402831)"
            ).fetchone()[0]
        ):
            self.lease.close()
            raise RuntimeError(
                "Another simulator owns this database; use exactly one backend worker"
            )
        try:
            self.migrate()
        except Exception:
            self.lease.close()
            raise

    def connection(self):
        import psycopg

        return psycopg.connect(self.url, connect_timeout=5)

    def migrate(self):
        with self.connection() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(71402832)")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS uav_migrations (name TEXT PRIMARY KEY, sha256 TEXT NOT NULL, applied_at TIMESTAMPTZ DEFAULT now())"
            )
            for path in sorted((Path(__file__).parent / "migrations").glob("*.sql")):
                digest = hashlib.sha256(
                    path.read_text(encoding="utf-8").encode("utf-8")
                ).hexdigest()
                row = conn.execute(
                    "SELECT sha256 FROM uav_migrations WHERE name=%s", (path.name,)
                ).fetchone()
                if row:
                    if row[0] != digest:
                        raise ValueError(
                            "Applied migration checksum mismatch: " + path.name
                        )
                else:
                    conn.execute(path.read_text(encoding="utf-8"))
                    conn.execute(
                        "INSERT INTO uav_migrations(name,sha256) VALUES(%s,%s)",
                        (path.name, digest),
                    )

    def save(self, data):
        from psycopg.types.json import Jsonb

        run_id = str(uuid.UUID(data["run_id"]))
        s = data["snapshot"]
        with self.connection() as conn:
            previous = conn.execute(
                "SELECT sequence FROM uav_runs WHERE run_id=%s FOR UPDATE", (run_id,)
            ).fetchone()
            if previous and previous[0] > s["sequence"]:
                raise ValueError("Stale snapshot cannot overwrite a newer run")
            conn.execute(
                "INSERT INTO uav_runs(run_id,status,sequence,payload) VALUES(%s,%s,%s,%s) ON CONFLICT(run_id) DO UPDATE SET updated_at=now(),status=excluded.status,sequence=excluded.sequence,payload=excluded.payload WHERE uav_runs.sequence <= excluded.sequence",
                (run_id, s["status"], s["sequence"], Jsonb(data)),
            )
            conn.execute(
                "INSERT INTO uav_active(singleton,run_id) VALUES(TRUE,%s) ON CONFLICT(singleton) DO UPDATE SET run_id=excluded.run_id",
                (run_id,),
            )
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO uav_telemetry VALUES(%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                    [
                        (
                            run_id,
                            r["uav_id"],
                            r["time_s"],
                            r["x"],
                            r["y"],
                            r["z"],
                            r["status"],
                        )
                        for r in data["telemetry"]
                    ],
                )
                cur.executemany(
                    "INSERT INTO uav_orders VALUES(%s,%s,%s) ON CONFLICT(run_id,order_id) DO UPDATE SET data=excluded.data",
                    [(run_id, o["order_id"], Jsonb(o)) for o in s["orders"]],
                )
                cur.executemany(
                    "INSERT INTO uav_fleet VALUES(%s,%s,%s) ON CONFLICT(run_id,uav_id) DO UPDATE SET data=excluded.data",
                    [(run_id, v["uav_id"], Jsonb(v)) for v in s["vehicles"]],
                )
                for kind in (
                    "events",
                    "vehicle_state",
                    "policy_decisions",
                    "assignments",
                    "trips",
                    "plan_versions",
                ):
                    cur.executemany(
                        "INSERT INTO uav_records VALUES(%s,%s,%s,%s) ON CONFLICT(run_id,kind,record_index) DO UPDATE SET data=excluded.data",
                        [
                            (run_id, kind, i, Jsonb(row))
                            for i, row in enumerate(data[kind])
                        ],
                    )

    def load(self, run_id=None):
        with self.connection() as conn:
            if run_id is None:
                row = conn.execute(
                    "SELECT r.payload FROM uav_runs r JOIN uav_active a USING(run_id)"
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT payload FROM uav_runs WHERE run_id=%s",
                    (str(uuid.UUID(run_id)),),
                ).fetchone()
            return row[0] if row else None

    def list(self, limit=50):
        with self.connection() as conn:
            return [
                summary(row[0])
                for row in conn.execute(
                    "SELECT payload FROM uav_runs ORDER BY updated_at DESC LIMIT %s",
                    (limit,),
                )
            ]

    def health(self):
        # The lease must remain alive: reconnecting it silently could create two owners.
        return self.lease.execute("SELECT 1").fetchone()[0] == 1

    def close(self):
        self.lease.close()
