import copy
import os
import unittest
import uuid


@unittest.skipUnless(
    os.environ.get("UAV_TEST_DATABASE_URL"), "Requires a disposable PostgreSQL database"
)
class PostgresTests(unittest.TestCase):
    def test_atomic_persistence_migration_lock_and_history(self):
        from backend.storage import PostgresStore
        from core.online.environment import CorridorEnv
        import psycopg

        url = os.environ["UAV_TEST_DATABASE_URL"]
        store = PostgresStore(url)
        try:
            store.migrate()
            with self.assertRaises(RuntimeError):
                PostgresStore(url)
            env = CorridorEnv()
            env.prepare()
            env.step(env.heuristic())
            run_id = str(uuid.uuid4())
            snapshot = dict(
                env.snapshot(),
                run_id=run_id,
                control_state="paused",
                policy={"name": "heuristic", "checkpoint_sha256": None},
                scenario=env.config,
            )
            data = dict(
                run_id=run_id,
                snapshot=snapshot,
                telemetry=[dict(r, run_id=run_id) for r in env.telemetry],
                vehicle_state=env.states,
                events=env.events,
                policy_decisions=env.decisions,
                assignments=env.assignments,
                trips=env.trips,
                plan_versions=env.plan_versions,
            )
            store.save(data)
            store.save(data)
            self.assertEqual(store.load(run_id), data)
            self.assertEqual(store.list()[0]["run_id"], run_id)
            broken = copy.deepcopy(data)
            broken["snapshot"]["sequence"] += 1
            broken["telemetry"].append(
                dict(broken["telemetry"][-1], time_s=99, status="invalid")
            )
            with self.assertRaises(psycopg.errors.CheckViolation):
                store.save(broken)
            self.assertEqual(store.load(run_id), data)
            stale = copy.deepcopy(data)
            stale["snapshot"]["sequence"] = 0
            with self.assertRaises(ValueError):
                store.save(stale)
            self.assertEqual(store.load(run_id), data)
            with store.connection() as conn:
                count = conn.execute(
                    "SELECT count(*) FROM uav_telemetry WHERE run_id=%s", (run_id,)
                ).fetchone()[0]
                self.assertEqual(count, len(env.telemetry))
        finally:
            store.close()
        reopened = PostgresStore(url)
        try:
            self.assertEqual(reopened.load()["run_id"], run_id)
        finally:
            reopened.close()


if __name__ == "__main__":
    unittest.main()
