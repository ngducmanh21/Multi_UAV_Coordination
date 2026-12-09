"""v3 JSON schema plus cross-record invariants, including partial/failed runs."""

import json
import math
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def validator():
    from jsonschema import Draft202012Validator

    return Draft202012Validator(
        json.loads(
            (
                Path(__file__).resolve().parents[2] / "schemas/v3/run.schema.json"
            ).read_text()
        )
    )


def validate_export(data):
    validator().validate(data)

    def require(condition, message):
        if not condition:
            raise ValueError(message)

    fleet = {v["uav_id"]: v for v in data["config"]["fleet"]}
    orders = {o["order_id"]: o for o in data["snapshot"]["orders"]}
    require(len(fleet) == len(data["config"]["fleet"]), "Duplicate UAV IDs")
    require(len(orders) == len(data["snapshot"]["orders"]), "Duplicate order IDs")
    require(data["snapshot"]["run_id"] == data["run_id"], "Snapshot run mismatch")
    latest, seen, samples = {}, set(), {}
    for row in data["telemetry"]:
        key = (row["uav_id"], row["time_s"])
        require(
            key not in seen and row["uav_id"] in fleet, "Unknown/duplicate telemetry"
        )
        require(row["run_id"] == data["run_id"], "Telemetry run mismatch")
        require(
            all(math.isfinite(row[k]) for k in ("x", "y", "z", "time_s")),
            "Non-finite telemetry",
        )
        require(row["time_s"] <= data["snapshot"]["sim_time"], "Future telemetry")
        if row["uav_id"] in latest:
            require(
                row["time_s"] > latest[row["uav_id"]]["time_s"], "Unsorted telemetry"
            )
        latest[row["uav_id"]] = row
        seen.add(key)
        samples[key] = [row[k] for k in ("x", "y", "z")]
    require(set(latest) == set(fleet), "Missing vehicle telemetry")
    for vehicle in data["snapshot"]["vehicles"]:
        row = latest[vehicle["uav_id"]]
        require(row["time_s"] == data["snapshot"]["sim_time"], "Stale final sample")
        require(
            math.dist(vehicle["position"], [row[k] for k in ("x", "y", "z")]) < 1e-6,
            "Snapshot position mismatch",
        )
    frames = {}
    for row in data["vehicle_state"]:
        require((row["uav_id"], row["time_s"]) in seen, "State missing telemetry")
        require(
            row["load_kg"] <= fleet[row["uav_id"]]["capacity_kg"] + 1e-8, "Overload"
        )
        require(
            len(row["cargo"]) == len(set(row["cargo"]))
            and all(k in orders for k in row["cargo"]),
            "Invalid cargo",
        )
        require(
            abs(row["load_kg"] - sum(orders[k]["mass_kg"] for k in row["cargo"]))
            < 1e-8,
            "Cargo mass mismatch",
        )
        carried = frames.setdefault(row["time_s"], set())
        require(not carried.intersection(row["cargo"]), "Parcel on multiple UAVs")
        carried.update(row["cargo"])
    for decision in data["policy_decisions"]:
        require(0 <= decision["proposed_action"] < data["config"].get("action_size",5) and 0 <= decision["executed_action"] < data["config"].get("action_size",5), "Action outside scenario layout")
    assigned = set()
    campus = data["config"].get("campus", {})
    hub = campus.get("operations_hub")
    lockers = {pad["node"] for pad in campus.get("pads", []) if pad.get("role") != "charge"}
    for row in data["assignments"]:
        require(
            row["order_id"] in orders and row["uav_id"] in fleet, "Unknown assignment"
        )
        require(row["order_id"] not in assigned, "Duplicate pickup assignment")
        if hub:
            node = row["pickup_node"]
            flow = data["snapshot"]["workflow"]["orders"].get(row["order_id"], {})
            point = samples.get((row["uav_id"], row["time_s"]))
            require(node in lockers and node == flow.get("pickup_node")
                    and point is not None and math.dist(point, data["config"]["nodes"][node]) < 1e-6,
                    "Pickup outside assigned locker")
        else:
            require(row["pickup_node"] == fleet[row["uav_id"]]["home"], "Pickup outside warehouse pad")
        assigned.add(row["order_id"])
    return data
