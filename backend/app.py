import asyncio
import copy
import hashlib
import json
import os
import secrets
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import (
    FastAPI,
    Depends,
    Header,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from core.online.environment import CorridorEnv, scenario, OBS_VERSION

ROOT = Path(__file__).resolve().parents[1]
STORE = Path(os.environ.get("UAV_STORE", ROOT / "runs/service"))
STORE.mkdir(parents=True, exist_ok=True)
token_path = STORE / "local-token.txt"
if not token_path.exists():
    token_path.write_text(secrets.token_urlsafe(32), encoding="utf-8")
TOKEN = (
    os.environ.get("UAV_API_TOKEN") or token_path.read_text(encoding="utf-8").strip()
)
ALLOWED_ORIGINS = os.environ.get(
    "UAV_ORIGINS",
    "http://127.0.0.1:8000,http://localhost:8000,https://uav-delivery-utc.vercel.app",
).split(",")
CHECKPOINTS = {
    "mappo": os.environ.get(
        "UAV_MAPPO_CHECKPOINT", str(ROOT / "runs/training/mappo-mlp-seed1/best.pt")
    ),
    "gnn-mappo": os.environ.get(
        "UAV_GNN_CHECKPOINT", str(ROOT / "runs/training/mappo-gnn-seed1/best.pt")
    ),
}
lock = asyncio.Lock()
session = None


class CreateRun(BaseModel):
    seed: int = Field(default=1, ge=0, le=9999)
    orders: int = Field(default=12, ge=1, le=20)
    uavs: int = Field(default=4)
    policy: str = "heuristic"


def auth(authorization: str = Header(default="")):
    if not secrets.compare_digest(authorization, "Bearer " + TOKEN):
        raise HTTPException(401, "Valid local API token required")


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
    model, data = load_policy(CHECKPOINTS[name])
    if (name == "gnn-mappo") != (data["spec"]["model"] == "gnn") or data["spec"][
        "algorithm"
    ] != "mappo":
        raise ValueError("Checkpoint architecture does not match policy selection")
    return model, dict(
        name=name,
        checkpoint_sha256=hashlib.sha256(
            Path(CHECKPOINTS[name]).read_bytes()
        ).hexdigest(),
        env_steps=data["env_steps"],
        seed=data["seed"],
        observation_version=OBS_VERSION,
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
        policy_decisions=env.decisions,
        events=env.events,
        assignments=env.assignments,
        trips=env.trips,
        plan_versions=env.plan_versions,
        config=env.config,
        metrics=env.metrics(),
    )


def save():
    if not session:
        return
    # Atomic file store for local prototype; PostgreSQL is not claimed here.
    data = dict(export_run(), engine=copy.deepcopy(session["env"].__dict__))
    data["engine"]["closed"] = list(data["engine"]["closed"])
    target = STORE / (session["id"] + ".json")
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, allow_nan=False), encoding="utf-8")
    temporary.replace(target)
    (STORE / "active.txt").write_text(session["id"], encoding="utf-8")


def restore():
    global session
    active = STORE / "active.txt"
    if not active.exists():
        return
    run_id = active.read_text(encoding="utf-8").strip()
    uuid.UUID(run_id)
    data = json.loads((STORE / (run_id + ".json")).read_text(encoding="utf-8"))
    env = CorridorEnv(data["config"])
    env.__dict__.update(data["engine"])
    env.closed = {tuple(edge) for edge in env.closed}
    orders = {o["order_id"]: o for o in env.orders}
    for v in env.vehicles:
        v["cargo"] = [orders[o["order_id"]] for o in v["cargo"]]
    model, metadata = bind_policy(data["snapshot"]["policy"]["name"])
    if metadata["checkpoint_sha256"] != data["snapshot"]["policy"]["checkpoint_sha256"]:
        raise ValueError("Checkpoint changed since saved session; restore refused")
    session = dict(
        id=run_id, env=env, model=model, policy_info=metadata, control="paused"
    )
    env._event(
        "service_restored",
        "Restored latest persisted snapshot in paused state; up to 9 steps may be absent",
    )
    env.sequence += 1


def advance():
    env = session["env"]
    observation = env.prepare()
    start = time.perf_counter()
    if session["model"] is None:
        actions = env.heuristic()
    else:
        from core.online.learning import infer

        actions = infer(session["model"], observation)
    session["inference_ms"] = (time.perf_counter() - start) * 1000
    _, _, terminated, truncated, _ = env.step(actions)
    if terminated or truncated:
        session["control"] = "ended"
    if env.sequence % 10 == 0 or session["control"] == "ended":
        save()


async def worker():
    while True:
        async with lock:
            if session and session["control"] == "running":
                try:
                    await asyncio.to_thread(advance)
                except Exception as error:
                    session["control"] = "paused"
                    session["env"]._event("service_error", str(error))
        await asyncio.sleep(0.15)


@asynccontextmanager
async def lifespan(app):
    try:
        restore()
    except Exception as error:
        print("Restore unavailable:", error, flush=True)
    task = asyncio.create_task(worker())
    print("Local API token file:", token_path, flush=True)
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    save()


app = FastAPI(title="UAV online simulator v3", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health")
def health():
    return {"status": "ok", "schema_version": "3.0"}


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


@app.post("/api/runs", dependencies=[Depends(auth)])
async def create_run(request: CreateRun):
    global session
    async with lock:
        if session and session["control"] in ("running", "paused", "ready"):
            raise HTTPException(
                409, "Stop the existing session before creating a new one"
            )
        try:
            env = CorridorEnv(scenario(request.seed, request.uavs, request.orders))
            model, metadata = await asyncio.to_thread(bind_policy, request.policy)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        session = dict(
            id=str(uuid.uuid4()),
            env=env,
            model=model,
            policy_info=metadata,
            control="ready",
        )
        save()
        return snapshot()


@app.post("/api/control/{command}", dependencies=[Depends(auth)])
async def control(command: str):
    async with lock:
        if not session:
            raise HTTPException(404, "No session")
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
        save()
        return snapshot()


@app.post("/api/events", dependencies=[Depends(auth)])
async def events(event: dict):
    async with lock:
        if not session or session["control"] in ("ended", "stopped"):
            raise HTTPException(409, "No active run")
        try:
            session["env"].add_event(event)
        except (ValueError, KeyError, TypeError) as error:
            raise HTTPException(422, str(error)) from error
        save()
        return snapshot()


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
        previous = None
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
