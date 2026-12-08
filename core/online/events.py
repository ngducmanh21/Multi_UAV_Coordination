"""Seeded disruptions for training; validation/test scripts stay held out."""

import random


def training_events(config):
    horizon = config["horizon_s"]
    if horizon < 40:
        return []
    rng = random.Random(config["seed"] ^ 0x5A17)
    fleet = config["fleet"]
    homes = {v["home"] for v in fleet}
    goals = sorted(({p["node"] for p in config["campus"]["pads"]} if config.get("campus") else set(config["nodes"])) - homes)
    first = rng.randint(5, max(5, horizon // 5))
    close_at = first + rng.randint(3, 8)
    slow_at = close_at + rng.randint(3, 8)
    edge = rng.choice(config["edges"])
    return [
        (
            first,
            {
                "type": "new_order",
                "order": {
                    "order_id": "training-extra",
                    "goal": rng.choice(goals),
                    "mass_kg": rng.choice([0.5, 1.0]),
                    "deadline_s": min(horizon, first + (rng.randint(360,900) if config.get("campus") else rng.randint(60, 120))),
                },
            },
        ),
        (close_at, {"type": "close_edge", "edge": edge}),
        (
            slow_at,
            {
                "type": "slow_uav",
                "uav_id": rng.choice(fleet)["uav_id"],
                "factor": rng.choice([0.3, 0.5, 0.75]),
            },
        ),
        (min(horizon - 1, slow_at + 10), {"type": "open_edge", "edge": edge}),
    ]
