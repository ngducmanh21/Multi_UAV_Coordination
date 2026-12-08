"""Versioned local history features. Physics and dispatch stay corridor-4.

The explicit version prevents silently mixing 40-feature and 45-feature models.
"""

from .environment import CorridorEnv

HISTORY_VERSION = "corridor-local-history-v1"


class HistoryEnv(CorridorEnv):
    def observe(self):
        obs = super().observe()
        for vehicle, row in zip(self.vehicles, obs["observation"]):
            row.append(min(vehicle.get("hold_ticks", 0) / 30, 1))
            adjacent = self.adj[vehicle["node"]]
            recent = vehicle.get("recent_nodes", [])
            row.extend(
                min(recent.count(adjacent[slot]) / 3, 1) if slot < len(adjacent) else 0
                for slot in range(4)
            )
        obs["observation_version"] = HISTORY_VERSION
        return obs


def extend_policy(old):
    from .learning import Policy

    spec = dict(old.spec, obs_size=45)
    model = Policy(**spec)
    state = model.state_dict()
    for key, value in old.state_dict().items():
        if key == "encoder.0.weight":
            state[key].zero_()
            state[key][:, :40] = value
        elif key == "critic.0.weight":
            state[key].zero_()
            for block in range(3 if old.spec["algorithm"] == "mappo" else 1):
                state[key][:, block * 45 : block * 45 + 40] = value[
                    :, block * 40 : block * 40 + 40
                ]
        else:
            state[key] = value
    model.load_state_dict(state)
    return model


def environment_for_observation(config, version):
    from .environment import OBS_VERSION

    from .campus_learning import CAMPUS_OBS_VERSION, CampusEnv, CAMPUS_V2_VERSION, CampusEnvV2
    if version == CAMPUS_V2_VERSION:
        return CampusEnvV2(config)
    if version == CAMPUS_OBS_VERSION:
        return CampusEnv(config)
    if version == HISTORY_VERSION:
        return HistoryEnv(config)
    if version in (None, OBS_VERSION, "corridor-local-v1"):
        return CorridorEnv(config)
    raise ValueError("Unsupported environment observation version")
