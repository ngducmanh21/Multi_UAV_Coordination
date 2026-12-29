import asyncio
import copy
import hashlib
import os
import secrets
import time
import uuid
import io
import json
import math
import subprocess
from bisect import bisect_right
from contextlib import asynccontextmanager
from ipaddress import ip_address
from pathlib import Path
from typing import Literal

from fastapi import (
    FastAPI,
    Depends,
    Header,
    Query,
    Request,
    Response,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core.online.environment import scenario, OBS_VERSION, ENGINE_VERSION
from backend.storage import FileStore, PostgresStore
from core.online.history_features import environment_for_observation
from core.online.hub_workflow import HUB_WORKFLOW_VERSION, HubWorkflowEnv

from backend.operations import (
    MAX_ORDERS, MAX_UPLOAD_BYTES, awaiting_work, check_orders,
    delivery_pads, excel_template, read_excel,
)

ROOT = Path(__file__).resolve().parents[1]
STORE = Path(os.environ.get("UAV_STORE", ROOT / "runs/service"))
STORE.mkdir(parents=True, exist_ok=True)
token_path = STORE / "local-token.txt"
if not os.environ.get("UAV_API_TOKEN") and not token_path.exists():
    token_path.write_text(secrets.token_urlsafe(32), encoding="utf-8")
TOKEN = (
    os.environ.get("UAV_API_TOKEN") or token_path.read_text(encoding="utf-8").strip()
)
LOCAL_BROWSER_ACCESS = os.environ.get("UAV_LOCAL_BROWSER_ACCESS") == "1"
ALLOWED_ORIGINS = os.environ.get(
    "UAV_ORIGINS",
    "http://127.0.0.1:8000,http://localhost:8000,https://uav-delivery-utc.vercel.app",
).split(",")
CAMPUS_POLICIES = ("campus-gnn-mappo", "campus-gnn-mappo-v2")
CHECKPOINTS = {
    "campus-gnn-mappo-v2": os.environ.get("UAV_CAMPUS_GNN_V2_CHECKPOINT", str(ROOT / "models/campus-gnn-mappo-v2.pt")),
    "campus-gnn-mappo": os.environ.get("UAV_CAMPUS_GNN_CHECKPOINT", str(ROOT / "models/campus-gnn-mappo.pt")),
    "mappo": os.environ.get("UAV_MAPPO_CHECKPOINT", str(ROOT / "models/mappo.pt")),
    "gnn-mappo": os.environ.get(
        "UAV_GNN_CHECKPOINT", str(ROOT / "models/gnn-mappo.pt")
    ),
}
lock = asyncio.Lock()
session = None
repository = FileStore(STORE)
restore_error = None
try:
    CODE_REVISION = (
        os.environ.get("UAV_CODE_REVISION")
        or subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
    )
except Exception:
    CODE_REVISION = "unknown"


class CreateRun(BaseModel):
    seed: int = Field(default=1, ge=0, le=9999)
    orders: int = Field(default=12, ge=1, le=50)
    uavs: int = Field(default=4)
    policy: str = "heuristic"
    map_id: str = "grid"
    dispatcher: str = "greedy"
    horizon_s: int = Field(default=240, ge=1, le=3600)


class OpenShift(BaseModel):
    switch_from: uuid.UUID | None = None
    service_time_s: int | None = Field(default=None, ge=2, le=60)
    rolling_horizon_s: int | None = Field(default=None, ge=3, le=60)


class ResetShift(BaseModel):
    service_time_s: int | None = Field(default=None, ge=2, le=60)
    rolling_horizon_s: int | None = Field(default=None, ge=3, le=60)


class SubmitOrders(BaseModel):
    run_id: uuid.UUID
    orders: list[dict] = Field(min_length=1, max_length=MAX_ORDERS)



class WorkflowCommand(BaseModel):
    action: Literal["maintenance", "priority", "cancel", "incident", "resolve"]
    order_id: str | None = Field(default=None, max_length=48)
    uav_id: str | None = Field(default=None, max_length=32)
    enabled: bool | None = None
    priority: Literal["normal", "important", "urgent"] | None = None
    kind: Literal["weather", "offline", "battery", "obstacle"] | None = None
    edge: tuple[str, str] | None = None
    incident_id: int | None = Field(default=None, gt=0)



def auth(authorization: str = Header(default="")):
    if not secrets.compare_digest(authorization, "Bearer " + TOKEN):
        raise HTTPException(401, "Valid local API token required")


def operations_auth(request: Request, authorization: str = Header(default="")):
    if authorization or not LOCAL_BROWSER_ACCESS or not request.client:
        return auth(authorization)
    try:
        loopback = ip_address(request.client.host).is_loopback
        local_host = request.url.hostname in {"localhost", "127.0.0.1", "::1"}
    except ValueError:
        raise HTTPException(401, "Invalid local address") from None
    if (
        loopback and local_host
        and request.headers.get("sec-fetch-site") == "same-origin"
        and request.headers.get("x-uav-local") == "1"
    ):
        origin = request.headers.get("origin")
        if origin == f"{request.url.scheme}://{request.url.netloc}" or (
            origin is None and request.method == "GET"
        ):
            return
    return auth(authorization)


def bind_policy(name):
    if name == "heuristic":
        return None, {"name": "heuristic", "checkpoint_sha256": None}
    if name not in CHECKPOINTS or not Path(CHECKPOINTS[name]).is_file():
        raise ValueError(
            "Checkpoint unavailable. Train it first; no heuristic fallback is substituted."
        )
    from core.online.learning import load_policy
    import torch

    torch.set_num_threads(int(os.environ.get("UAV_TORCH_THREADS", "1")))
    checkpoint_bytes = Path(CHECKPOINTS[name]).read_bytes()
    manifest_path = ROOT / "models/manifest.json"
    if (
        Path(CHECKPOINTS[name]).resolve().parent == (ROOT / "models").resolve()
        and manifest_path.exists()
    ):
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if hashlib.sha256(checkpoint_bytes).hexdigest() != manifest[name]["sha256"]:
            raise ValueError("Packaged checkpoint checksum mismatch")
    model, data = load_policy(io.BytesIO(checkpoint_bytes))
    if (name in ("gnn-mappo", *CAMPUS_POLICIES)) != (data["spec"]["model"] == "gnn") or data["spec"][
        "algorithm"
    ] != "mappo":
        raise ValueError("Checkpoint architecture does not match policy selection")
    from core.online.campus_learning import CAMPUS_OBS_VERSION, CAMPUS_V2_VERSION
    expected = {"campus-gnn-mappo":CAMPUS_OBS_VERSION,"campus-gnn-mappo-v2":CAMPUS_V2_VERSION}
    if (name in expected and data["observation_version"] != expected[name]) or (name not in expected and data["observation_version"] in expected.values()):
        raise ValueError("Checkpoint campus/grid observation mismatch")
    return model, dict(
        name=name,
        checkpoint_sha256=hashlib.sha256(checkpoint_bytes).hexdigest(),
        env_steps=data["env_steps"],
        seed=data["seed"],
        observation_version=data["observation_version"],
        campus_sha256=data.get("training_config",{}).get("campus_sha256"),
    )


def snapshot():
    if not session:
        return None
    return dict(
        session["env"].snapshot(),
        run_id=session["id"],
        control_state=session["control"],
        policy=session["policy_info"],
        inference_ms=session.get("inference_ms"),
        scenario=session["env"].config,
        run_metadata=session.get("metadata", {}),
        **({"business_metrics": session["env"].business_metrics()}
           if isinstance(session["env"], HubWorkflowEnv) else {}),
    )


def export_run():
    env = session["env"]
    return dict(
        schema_version="3.0",
        run_id=session["id"],
        source="online_simulation",
        snapshot=snapshot(),
        telemetry=[dict(s, run_id=session["id"]) for s in env.telemetry],
        vehicle_state=env.states,
        policy_decisions=[
            dict(
                d,
                observation_version=session["policy_info"].get(
                    "observation_version", OBS_VERSION
                ),
                policy_version=session["policy_info"]["checkpoint_sha256"]
                or "reservation-beam-v1",
            )
            for d in env.decisions
        ],
        events=env.events,
        assignments=env.assignments,
        trips=env.trips,
        plan_versions=env.plan_versions,
        config=env.config,
        metrics=env.metrics(),
        run_metadata=session.get("metadata", {}),
    )


def save():
    if not session:
        return
    # Routing tables are rebuilt on demand and can contain infinity for isolated nodes.
    engine = copy.deepcopy({key: value for key, value in vars(session["env"]).items()
                            if key != "route_cache"})
    engine["closed"] = list(engine["closed"])
    repository.save(dict(export_run(), engine=engine))


def restore():
    global session
    data = repository.load()
    if data is None:
        return
    restore_data(data)


def restore_data(data):
    global session
    run_id = str(uuid.UUID(data["run_id"]))
    if data["config"].get("engine_version") != ENGINE_VERSION:
        raise ValueError(
            "Engine version changed; keep this run as replay and create a new run"
        )
    persisted_workflow = data["engine"].get("workflow")
    old = persisted_workflow or {}
    hub_workflow = old.get("version") == HUB_WORKFLOW_VERSION
    from core.online.campus import campus_scenario, campus_hub_scenario

    if data["config"].get("campus"):
        current = campus_hub_scenario() if hub_workflow else campus_scenario(1, 4, 1, 1200, "greedy")
        if data["snapshot"]["policy"]["name"] not in ("heuristic",*CAMPUS_POLICIES) or data["config"]["campus"]["sha256"] != current["campus"]["sha256"] or data["config"]["nodes"] != current["nodes"] or data["config"]["edges"] != current["edges"]:
            raise ValueError("Campus geometry or policy changed; create a new run")
    empty_operation = (data.get("run_metadata", {}).get("operation")
                       and not data["engine"].get("orders"))
    if persisted_workflow and old.get("version") not in (1, HUB_WORKFLOW_VERSION):
        raise ValueError("Unsupported operations workflow version")
    clean_start = (empty_operation and not hub_workflow and data["engine"]["time"] == 0
                   and data["snapshot"]["control_state"] in ("ready", "running", "paused")
                   and not any(old.get("stock", {}).values()) and not old.get("incidents")
                   and not any(v.get("maintenance") for v in old.get("fleet", {}).values()))
    if clean_start:
        env = HubWorkflowEnv(campus_hub_scenario())
        env.sequence = data["engine"]["sequence"]
        env.status = data["engine"]["status"]
        env.events = data["engine"]["events"]
    elif hub_workflow:
        env = HubWorkflowEnv(data["config"])
    elif data.get("run_metadata", {}).get("operation"):
        raise ValueError("Ca cũ được lưu trong lịch sử. Mở ca mới với hub chung.")
    else:
        env = environment_for_observation(
            data["config"],
            data["snapshot"]["policy"].get("observation_version", OBS_VERSION),
        )
    if not clean_start:
        env.__dict__.update((key, value) for key, value in data["engine"].items()
                            if key != "route_cache")
    env.closed = {tuple(edge) for edge in env.closed}
    orders = {o["order_id"]: o for o in env.orders}
    for v in env.vehicles:
        v["cargo"] = [orders[o["order_id"]] for o in v["cargo"]]
    validate_recovery(env, data)
    if isinstance(env, HubWorkflowEnv):
        env.record_deliveries()
    model, metadata = bind_policy(data["snapshot"]["policy"]["name"])
    if metadata.get("campus_sha256") and metadata["campus_sha256"] != env.config.get("campus",{}).get("sha256"):
        raise ValueError("Campus checkpoint geometry mismatch")
    if metadata["checkpoint_sha256"] != data["snapshot"]["policy"]["checkpoint_sha256"]:
        raise ValueError("Checkpoint changed since saved session; restore refused")
    session = dict(
        id=run_id,
        env=env,
        model=model,
        policy_info=metadata,
        control=(
            "ended"
            if env.status in ("completed", "failed", "truncated", "stopped")
            else "paused"
        ),
        metadata=data.get("run_metadata", {}),
    )
    env._event(
        "service_restored",
        "Restored latest persisted snapshot in paused state; up to 9 steps may be absent",
    )
    env.sequence += 1


def validate_recovery(env, data):
    ids = {v["uav_id"] for v in env.vehicles}
    if len(ids) != len(env.vehicles) or ids != {
        v["uav_id"] for v in data["config"]["fleet"]
    }:
        raise ValueError("Snapshot fleet mismatch")
    if (
        env.time != data["snapshot"]["sim_time"]
        or env.sequence != data["snapshot"]["sequence"]
    ):
        raise ValueError("Snapshot clock mismatch")
    cargo_ids = []
    collections = set()
    for v in env.vehicles:
        if not all(math.isfinite(n) for n in [*v["position"], v["energy_wh"]]):
            raise ValueError("Non-finite recovered vehicle")
        if sum(o["mass_kg"] for o in v["cargo"]) > v["capacity_kg"] + 1e-8:
            raise ValueError("Recovered overload")
        route_stops = v.get("route_stops")
        if route_stops:
            if not isinstance(env, HubWorkflowEnv):
                raise ValueError("PDPTW stops on unsupported workflow")
            if v["target"] != route_stops[0]["node"]:
                raise ValueError("Recovered stop target mismatch")
            seen_pickups = {}
            seen_deliveries = set()
            for idx, st in enumerate(route_stops):
                ident = st["order_id"]
                order, flow = env._order(ident)
                if st["kind"] == "pickup":
                    if ident in collections or ident in seen_pickups or order["state"] != "pending" or flow["phase"] not in ("to_pickup", "pickup"):
                        raise ValueError("Recovered pickup stop mismatch")
                    collections.add(ident)
                    seen_pickups[ident] = idx
                elif st["kind"] == "delivery":
                    if ident in seen_pickups and idx <= seen_pickups[ident]:
                        raise ValueError("Recovered precedence mismatch")
                    seen_deliveries.add(ident)
                else:
                    raise ValueError("Unknown stop kind")
            if set(seen_pickups) - seen_deliveries:
                raise ValueError("Recovered pickup missing delivery stop")
            for o in v["cargo"]:
                if o["order_id"] not in seen_deliveries:
                    raise ValueError("Recovered onboard parcel missing delivery stop")
        else:
            batch = v.get("collection_batch") or ([v["collection"]] if v.get("collection") else [])
            if batch:
                if not isinstance(env, HubWorkflowEnv):
                    raise ValueError("Pickup on unsupported workflow")
                for ident in batch:
                    order, flow = env._order(ident)
                    if (ident in collections or order["state"] != "pending" or v["cargo"]
                            or v["target"] != flow["pickup_node"] or flow["phase"] not in ("to_pickup", "pickup")):
                        raise ValueError("Recovered pickup mismatch")
                    collections.add(ident)
        for o in v["cargo"]:
            if o["assigned_uav"] != v["uav_id"] or o["state"] != "onboard":
                raise ValueError("Recovered cargo ownership mismatch")
            cargo_ids.append(o["order_id"])
    if len(cargo_ids) != len(set(cargo_ids)) or set(cargo_ids) != {
        o["order_id"] for o in env.orders if o["state"] == "onboard"
    }:
        raise ValueError("Recovered cargo duplication or loss")
    if isinstance(env, HubWorkflowEnv) and collections != {
        ident for ident, flow in env.workflow["orders"].items() if flow["phase"] in ("to_pickup", "pickup")
    }:
        raise ValueError("Recovered pickup duplication or loss")


def advance():
    env = session["env"]
    repository.health()
    observation = env.prepare()
    start = time.perf_counter()
    if session["model"] is None:
        actions = env.heuristic()
    else:
        from core.online.learning import infer

        actions = infer(session["model"], observation)
    session["inference_ms"] = (time.perf_counter() - start) * 1000
    flow_phases = tuple(o["phase"] for o in env.workflow["orders"].values()) if isinstance(env, HubWorkflowEnv) else ()
    _, _, terminated, truncated, _ = env.step(actions)
    if (session["metadata"].get("operation") and env.status == "completed"
            and env.time < env.config["horizon_s"]):
        # This shift can receive another batch once the fleet has returned.
        env.status = "running"
        terminated = False
    if terminated or truncated:
        session["control"] = "ended"
    workflow_changed = isinstance(env, HubWorkflowEnv) and (
        flow_phases != tuple(o["phase"] for o in env.workflow["orders"].values()) or awaiting_work(env)
    )
    if workflow_changed or env.sequence % 10 == 0 or session["control"] == "ended":
        save()


async def worker():
    while True:
        async with lock:
            if session and session["control"] == "running":
                waiting = session["metadata"].get("operation") and awaiting_work(session["env"])
                if not waiting:
                    try:
                        await asyncio.to_thread(advance)
                    except Exception:
                        session["control"] = "paused"
                        session["env"].sequence += 1
                        session["env"]._event(
                            "service_error", "Máy chủ tạm dừng ca do lỗi mô phỏng hoặc lưu trữ",
                            severity="error",
                        )
        await asyncio.sleep(0.15)


@asynccontextmanager
async def lifespan(app):
    global repository, restore_error
    if os.environ.get("DATABASE_URL"):
        if not os.environ.get("UAV_API_TOKEN"):
            raise RuntimeError(
                "PostgreSQL deployment requires an explicit UAV_API_TOKEN"
            )
        repository = await asyncio.to_thread(PostgresStore, os.environ["DATABASE_URL"])
    try:
        await asyncio.to_thread(restore)
    except Exception as error:
        restore_error = str(error)
        print("Restore unavailable:", error, flush=True)
    task = asyncio.create_task(worker())
    print(
        (
            "API token configured via environment"
            if os.environ.get("UAV_API_TOKEN")
            else f"Local API token file: {token_path}"
        ),
        flush=True,
    )
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    await asyncio.to_thread(save)
    repository.close()


app = FastAPI(title="UAV online simulator v3", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health")
def health():
    try:
        repository.health()
    except Exception as error:
        raise HTTPException(503, "Persistence unavailable") from error
    return {
        "status": "ok",
        "schema_version": "3.0",
        "storage": repository.kind,
        "revision": CODE_REVISION,
    }


@app.get("/api/policies", dependencies=[Depends(auth)])
def policies():
    return [{"name": "heuristic", "available": True}] + [
        {"name": name, "available": Path(path).is_file()}
        for name, path in CHECKPOINTS.items()
    ]


@app.get("/api/snapshot", dependencies=[Depends(auth)])
async def get_snapshot():
    async with lock:
        return snapshot()


@app.get("/api/system", dependencies=[Depends(auth)])
async def system_status():
    return {
        "storage": repository.kind,
        "restore_error": restore_error,
        "revision": CODE_REVISION,
        "engine_version": ENGINE_VERSION,
        "checkpoint_training": False,
    }


@app.get("/api/scenarios", dependencies=[Depends(auth)])
def scenarios():
    return [
        {"map_id": "utc-campus", "name": "Campus UTC · 23 bãi đỗ dưới đất"},
        {"map_id": "grid", "name": "Lưới hành lang 4 × 4"},
        {"map_id": "detour", "name": "Tuyến vòng · thiếu hai corridor"},
    ]


@app.post("/api/scenarios/preview", dependencies=[Depends(auth)])
def preview_scenario(request: CreateRun):
    try:
        return scenario(
            request.seed,
            request.uavs,
            request.orders,
            request.horizon_s,
            request.map_id,
            request.dispatcher,
        )
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.get("/api/runs", dependencies=[Depends(auth)])
async def list_runs():
    async with lock:
        return await asyncio.to_thread(repository.list)


@app.get("/api/runs/{run_id}/export", dependencies=[Depends(auth)])
async def saved_run(run_id: uuid.UUID):
    async with lock:
        data = await asyncio.to_thread(repository.load, str(run_id))
        if data is None:
            raise HTTPException(404, "Run not found")
        return {k: v for k, v in data.items() if k != "engine"}


@app.post("/api/runs/{run_id}/restore", dependencies=[Depends(auth)])
async def restore_run(run_id: uuid.UUID):
    async with lock:
        if session and session["control"] in ("running", "paused", "ready"):
            raise HTTPException(409, "Stop the current run before restoring another")
        data = await asyncio.to_thread(repository.load, str(run_id))
        if data is None:
            raise HTTPException(404, "Run not found")
        try:
            await asyncio.to_thread(restore_data, data)
        except (ValueError, KeyError) as error:
            raise HTTPException(422, str(error)) from error
        await asyncio.to_thread(save)
        return snapshot()


@app.post("/api/runs", dependencies=[Depends(auth)])
async def create_run(request: CreateRun):
    global session
    async with lock:
        if session and session["control"] in ("running", "paused", "ready"):
            raise HTTPException(
                409, "Stop the existing session before creating a new one"
            )
        try:
            if request.map_id == "utc-campus" and request.policy not in ("heuristic",*CAMPUS_POLICIES):
                raise ValueError("Campus requires its own trained checkpoint; grid checkpoints are incompatible")
            if request.policy in CAMPUS_POLICIES and request.map_id != "utc-campus":
                raise ValueError("Campus checkpoint cannot run on grid")
            model, metadata = await asyncio.to_thread(bind_policy, request.policy)
            if request.policy in CAMPUS_POLICIES:
                from core.online.campus import campus_scenario
                if metadata["campus_sha256"] != campus_scenario(1,4,1,1200,"greedy")["campus"]["sha256"]:
                    raise ValueError("Campus geometry changed; retrain checkpoint")
            env = environment_for_observation(
                scenario(
                    request.seed,
                    request.uavs,
                    request.orders,
                    request.horizon_s,
                    request.map_id,
                    request.dispatcher,
                ),
                metadata.get("observation_version", OBS_VERSION),
            )
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        session = dict(
            id=str(uuid.uuid4()),
            env=env,
            model=model,
            policy_info=metadata,
            control="ready",
            metadata={
                "code_revision": CODE_REVISION,
                "engine_version": ENGINE_VERSION,
                "observation_version": metadata.get("observation_version", OBS_VERSION),
                "seed": request.seed,
            },
        )
        await asyncio.to_thread(save)
        return snapshot()


@app.post("/api/control/{command}", dependencies=[Depends(auth)])
async def control(command: str):
    async with lock:
        if not session:
            raise HTTPException(404, "No session")
        if session["metadata"].get("operation"):
            raise HTTPException(409, "Điều khiển ca trong System của trung tâm điều phối.")
        if command not in ("start", "pause", "resume", "stop"):
            raise HTTPException(422, "Unknown control")
        if session["control"] in ("ended", "stopped") and command != "stop":
            raise HTTPException(409, "Session ended; create a new run")
        if command == "stop" and session["control"] not in ("ended", "stopped"):
            session["env"].status = "stopped"
        session["control"] = {
            "start": "running",
            "resume": "running",
            "pause": "paused",
            "stop": "stopped",
        }[command]
        session["env"].sequence += 1
        await asyncio.to_thread(save)
        return snapshot()


@app.post("/api/events", dependencies=[Depends(auth)])
async def events(event: dict):
    async with lock:
        if not session or session["control"] in ("ended", "stopped"):
            raise HTTPException(409, "No active run")
        if session["metadata"].get("operation"):
            raise HTTPException(409, "Dùng Missions để nhập đơn cho ca điều phối.")
        try:
            session["env"].add_event(event)
        except (ValueError, KeyError, TypeError) as error:
            raise HTTPException(422, str(error)) from error
        await asyncio.to_thread(save)
        return snapshot()


def operation_status(*, include_pads=False):
    if not session:
        return {"run_id": None, "operation": False, "control_state": None, "storage": repository.kind}
    env = session["env"]
    operation = bool(session["metadata"].get("operation"))
    result = {
        "run_id": session["id"], "operation": operation,
        "control_state": session["control"], "sequence": env.sequence,
        "sim_time": env.time, "status": env.status,
        "storage": repository.kind,
    }
    if operation:
        result.update(
            horizon_s=env.config["horizon_s"],
            workflow=isinstance(env, HubWorkflowEnv),
            single_hub=isinstance(env, HubWorkflowEnv),
            automatic=True,
            paused_by_incident=session.get("incident_pause", False),
            waiting=session["control"] == "running" and awaiting_work(env),
            charging=isinstance(env, HubWorkflowEnv) and env.idle() and env.needs_charge(),
        )
        if include_pads:
            result["pads"] = delivery_pads(env)
            result["pickups"] = result["pads"]
    return result


def require_shift(run_id, *, accepting=False):
    if not session or not session["metadata"].get("operation") or str(run_id) != session["id"]:
        raise HTTPException(409, "Ca điều phối đã thay đổi. Hãy kết nối lại.")
    if accepting and session["control"] in ("ended", "stopped"):
        raise HTTPException(409, "Ca đã kết thúc. Hãy mở ca mới.")
    return session["env"]


@app.get("/api/operations/status", dependencies=[Depends(operations_auth)])
async def operations_status(include_pads: bool = False):
    async with lock:
        return operation_status(include_pads=include_pads)


@app.get("/api/operations/map", dependencies=[Depends(operations_auth)])
async def operations_map(
    run_id: uuid.UUID,
    after_s: int | None = Query(default=None, ge=0),
    sequence: int | None = Query(default=None, ge=0),
    after_event: int | None = Query(default=None, ge=0),
):
    async with lock:
        info = operation_status()
        packet = {"info": info, "telemetry": [], "snapshot": None}
        if not info["operation"] or info["run_id"] != str(run_id):
            return packet
        env = session["env"]
        event_cursor = len(env.events)
        if (after_s is not None and after_s > env.time) or (
                sequence is not None and sequence > env.sequence) or (
                after_event is not None and after_event > event_cursor):
            return dict(packet, rewound=True)
        initial = after_s is None
        # A viewer returning after a long break needs the current position and
        # nearby samples to interpolate, with bounded payload regardless of run length.
        reset = initial or env.time - after_s > 24
        lower = max(-1, env.time - 5) if reset else after_s
        first = bisect_right(env.telemetry, lower, key=lambda sample: sample["time_s"])
        packet["telemetry"] = [dict(sample, run_id=str(run_id)) for sample in env.telemetry[first:]]
        if initial:
            packet["config"] = env.config
        if initial or after_event is not None:
            packet["event_cursor"] = event_cursor
            packet["events"] = env.events[max(after_event or 0, event_cursor - 40):]
        if reset or sequence != env.sequence:
            packet["snapshot"] = env.snapshot()
            packet["snapshot"].pop("events", None)
            packet["snapshot"].pop("policy_decisions", None)
            if isinstance(env, HubWorkflowEnv):
                packet["snapshot"]["business_metrics"] = env.business_metrics()
            packet["corridor_replans"] = sum(
                entry["reason"] in ("open_edge", "close_edge") for entry in env.plan_versions
            )
        packet["reset"] = reset
        return packet


@app.post("/api/operations/open", dependencies=[Depends(operations_auth)])
async def open_operations(request: OpenShift):
    global session
    async with lock:
        if session and session["control"] in ("running", "paused", "ready"):
            if session["metadata"].get("operation"):
                return operation_status(include_pads=True)
            if session["control"] == "running":
                raise HTTPException(409, "Tạm dừng phiên thử trong Simulation Lab trước khi mở ca.")
            if str(request.switch_from) != session["id"]:
                raise HTTPException(409, "Xác nhận chuyển khỏi phiên thử đang được lưu.")
        from core.online.campus import campus_hub_scenario

        prev = session
        if prev and isinstance(prev["env"], HubWorkflowEnv) and prev["env"].has_pending_receipt():
            raise HTTPException(409, "Ghi đủ biên nhận trong Missions trước khi mở ca mới.")
        kwargs = {}
        if request.service_time_s is not None:
            kwargs["service_time_s"] = request.service_time_s
        if request.rolling_horizon_s is not None:
            kwargs["rolling_horizon_s"] = request.rolling_horizon_s
        config = await asyncio.to_thread(campus_hub_scenario, **kwargs)
        prior_workflow = prev["env"].workflow if prev and isinstance(prev["env"], HubWorkflowEnv) else None
        env = HubWorkflowEnv(config, previous=prior_workflow)
        session = dict(
            id=str(uuid.uuid4()), env=env, model=None, control="running",
            policy_info={"name": "heuristic", "checkpoint_sha256": None},
            metadata={"operation": True, "engine_version": ENGINE_VERSION, "code_revision": CODE_REVISION},
        )
        try:
            await asyncio.to_thread(save)
        except Exception as error:
            session = prev
            raise HTTPException(503, "Không lưu được ca điều phối.") from error
        return operation_status(include_pads=True)


@app.post("/api/operations/reset", dependencies=[Depends(operations_auth)])
async def reset_operations(request: ResetShift | None = None):
    global session
    async with lock:
        from core.online.campus import campus_hub_scenario

        prev = session
        prev_incident_pause = False
        kwargs = {}
        if request and request.service_time_s is not None:
            kwargs["service_time_s"] = request.service_time_s
        if request and request.rolling_horizon_s is not None:
            kwargs["rolling_horizon_s"] = request.rolling_horizon_s
        config = await asyncio.to_thread(campus_hub_scenario, **kwargs)
        env = HubWorkflowEnv(config, previous=None)
        env._event("shift_reset", "Đã reset backend và mở ca điều phối mới từ t=0 s", severity="info")
        if prev and isinstance(prev, dict):
            prev_incident_pause = bool(prev.get("incident_pause", False))
        session = dict(
            id=str(uuid.uuid4()),
            env=env,
            model=None,
            control="running",
            incident_pause=False,
            policy_info={"name": "heuristic", "checkpoint_sha256": None},
            metadata={"operation": True, "engine_version": ENGINE_VERSION, "code_revision": CODE_REVISION},
        )
        try:
            await asyncio.to_thread(save)
        except Exception as error:
            session = prev
            if prev and isinstance(prev, dict) and prev_incident_pause:
                session["incident_pause"] = True
            raise HTTPException(503, "Không lưu được ca điều phối mới sau khi reset.") from error
        return operation_status(include_pads=True)


@app.post("/api/operations/{run_id}/import-preview", dependencies=[Depends(operations_auth)])
async def preview_orders(run_id: uuid.UUID, request: Request):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "File Excel tối đa 2 MB.")
        data.extend(chunk)
    try:
        items, parsing_errors = await asyncio.to_thread(read_excel, bytes(data))
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    async with lock:
        env = require_shift(run_id, accepting=True)
        _, errors = await asyncio.to_thread(check_orders, env, items)
    all_errors = parsing_errors + errors
    return {"orders": [] if all_errors else [raw for _, raw in items], "errors": all_errors}


@app.get("/api/operations/{run_id}/export", dependencies=[Depends(operations_auth)])
async def export_shift(run_id: uuid.UUID):
    async with lock:
        require_shift(run_id)
        return export_run()


@app.get("/api/operations/{run_id}/template", dependencies=[Depends(operations_auth)])
async def order_template(run_id: uuid.UUID):
    async with lock:
        env = require_shift(run_id)
        pads = delivery_pads(env)
    data = await asyncio.to_thread(excel_template, pads)
    return Response(
        data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="campus-orders.xlsx"'},
    )


@app.post("/api/operations/orders", dependencies=[Depends(operations_auth)])
async def submit_orders(request: SubmitOrders):
    async with lock:
        env = require_shift(request.run_id, accepting=True)
        orders, errors = await asyncio.to_thread(check_orders, env, list(enumerate(request.orders, 1)))
        if errors:
            raise HTTPException(422, errors)
        if orders:
            dispatched = []
            def accept():
                env.orders.extend(order for order, _ in orders)
                for order, details in orders:
                    env.add_order_details(order["order_id"], details)
                env._event("orders_received", f"Đã nhận {len(orders)} đơn", severity="info",
                           payload={"order_ids": [o["order_id"] for o, _ in orders]})
                if session["control"] == "running":
                    dispatched.extend(env.dispatch_pending())

            await mutate_workflow(env, accept)
        else:
            dispatched = []
        incoming = {order["order_id"] for order, _ in orders}
        active = sum(ident in incoming for ident in dispatched)
        return {"added": len(orders), "existing": len(request.orders) - len(orders),
                "dispatched": active, "queued": len(orders) - active}


@app.post("/api/operations/{run_id}/control/{command}", dependencies=[Depends(operations_auth)])
async def control_shift(run_id: uuid.UUID, command: str):
    async with lock:
        env = require_shift(run_id, accepting=True)
        if command not in ("pause", "resume", "stop"):
            raise HTTPException(422, "Thao tác không hợp lệ.")
        if command == "resume" and env.has_hold():
            raise HTTPException(409, "Xử lý sự cố đang giữ ca trước khi tiếp tục.")
        if command == "stop" and not env.idle():
            raise HTTPException(409, "Đợi UAV quay về bãi trước khi kết thúc ca.")
        if command == "stop" and env.has_pending_receipt():
            raise HTTPException(409, "Ghi đủ biên nhận trong Missions trước khi kết thúc ca.")

        def edit():
            if command == "stop":
                env.finish_unserved("canceled", "Ca đã kết thúc trước khi được điều phối.")
                env.status = "stopped"
            session["control"] = {"pause": "paused", "resume": "running", "stop": "stopped"}[command]
            session["incident_pause"] = False
            if command == "resume":
                env.record_deliveries()
                env.dispatch_pending()

        await mutate_workflow(env, edit)
        return operation_status()


async def mutate_workflow(env, edit):
    """Execute under the session lock, including the atomic storage commit."""
    def apply():
        previous, control = copy.deepcopy(env.__dict__), session["control"]
        incident_pause = session.get("incident_pause", False)
        try:
            edit()
            env.sequence += 1
            save()
        except Exception:
            env.__dict__ = previous
            session["control"] = control
            session["incident_pause"] = incident_pause
            raise

    try:
        await asyncio.to_thread(apply)
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    except Exception as error:
        raise HTTPException(503, "Không lưu được thay đổi của ca.") from error


@app.post("/api/operations/{run_id}/workflow", dependencies=[Depends(operations_auth)])
async def update_workflow(run_id: uuid.UUID, cmd: WorkflowCommand):
    async with lock:
        env = require_shift(run_id, accepting=True)
        def edit():
            if cmd.action == "maintenance":
                if cmd.enabled is None:
                    raise ValueError("Chọn trạng thái bảo trì.")
                env.set_maintenance(cmd.uav_id, cmd.enabled)
            elif cmd.action == "priority":
                env.set_priority(cmd.order_id, cmd.priority)
            elif cmd.action == "cancel":
                env.cancel(cmd.order_id)
            elif cmd.action == "incident":
                if env.inject(cmd.kind, cmd.uav_id, cmd.edge) and session["control"] == "running":
                    session["control"] = "paused"
                    session["incident_pause"] = True
            elif cmd.action == "resolve":
                env.resolve(cmd.incident_id)
                if session.get("incident_pause") and not env.has_hold():
                    session.update(control="running", incident_pause=False)
                    env._event("shift_auto_resumed", "Ca tự tiếp tục khi các sự cố giữ ca đã được xử lý",
                               severity="info")
            if session["control"] == "running":
                env.dispatch_pending()

        await mutate_workflow(env, edit)
        return operation_status()


@app.get("/api/export", dependencies=[Depends(auth)])
async def export():
    async with lock:
        if not session:
            raise HTTPException(404, "No session")
        return export_run()


@app.websocket("/api/stream")
async def stream(ws: WebSocket):
    if ws.headers.get("origin") not in ALLOWED_ORIGINS:
        await ws.close(code=1008)
        return
    await ws.accept()
    try:
        message = await asyncio.wait_for(ws.receive_json(), timeout=5)
        if not secrets.compare_digest(str(message.get("token", "")), TOKEN):
            await ws.close(code=1008)
            return
        previous = object()
        while True:
            async with lock:
                current = snapshot()
            version = (
                (current["run_id"], current["sequence"], current["control_state"])
                if current
                else None
            )
            if version != previous:
                await ws.send_json(current)
                previous = version
            try:
                await asyncio.wait_for(ws.receive_json(), timeout=0.15)
            except asyncio.TimeoutError:
                pass
    except (WebSocketDisconnect, asyncio.TimeoutError, RuntimeError):
        pass


if (ROOT / "dist").exists():
    app.mount("/app", StaticFiles(directory=ROOT / "dist", html=True), name="frontend")
