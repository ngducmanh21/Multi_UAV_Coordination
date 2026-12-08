"""Versioned campus observation: all six adjacency slots, vertical geometry/history."""
from .environment import CorridorEnv
CAMPUS_OBS_VERSION = 'utc-campus-local-v1'
CAMPUS_OBS_SIZE = 66
CAMPUS_ACTION_SIZE = 7

class CampusEnv(CorridorEnv):
    def __init__(self, config):
        if config.get('map_id') != 'utc-campus' or config.get('action_size') != CAMPUS_ACTION_SIZE:
            raise ValueError('Campus policy requires the seven-action campus graph')
        super().__init__(config)

    def observe(self):
        result=super().observe()
        for v,row,mask in zip(self.vehicles,result['observation'],result['action_mask']):
            pos=v['position'];adj=self.adj[v['node']]
            for slot in (5,6):
                if slot<=len(adj):
                    nxt=adj[slot-1];p=self.nodes[nxt]
                    distance=self.route(nxt,v['target'])[0] if v['target'] else 0
                    row.extend([(p[0]-pos[0])/120,(p[1]-pos[1])/120,min(distance/240,2),float(mask[slot]),self.distance(v['node'],nxt)/120,1])
                else:row.extend([0]*6)
            row.extend((self.nodes[adj[i]][2]-pos[2])/105 if i<len(adj) else 0 for i in range(6))
            row.append((self.nodes[v['target']][2]-pos[2])/105 if v['target'] else 0)
            row.append(min(v.get('hold_ticks',0)/60,1))
            recent=v.get('recent_nodes',[])
            row.extend(min(recent.count(adj[i])/3,1) if i<len(adj) else 0 for i in range(6))
        result['observation_version']=CAMPUS_OBS_VERSION
        result['campus_sha256']=self.config['campus']['sha256']
        return result

def make_env(config, version=None):
    if version == "utc-campus-local-v2":
        return CampusEnvV2(config)
    return CampusEnv(config) if config.get('map_id')=='utc-campus' else CorridorEnv(config)


CAMPUS_V2_VERSION = "utc-campus-local-v2"
CAMPUS_V2_SIZE = 88


class CampusEnvV2(CampusEnv):
    """Versioned route progress, physical clearance and committed-plan advice.

    Advice is a disclosed input, never a substituted action. No call to the
    joint heuristic occurs here. The physics, masks and shield remain shared.
    """
    def observe(self):
        import math
        from core.coordination.separation import separation
        obs = super().observe()
        waits = [self._forecast(v, 0) for v in self.vehicles]
        for i, (v, row, mask) in enumerate(zip(self.vehicles, obs['observation'], obs['action_mask'])):
            adj = self.adj[v['node']]
            distance = self.route(v['node'], v['target'])[0] if v['target'] else 0
            for slot in range(6):
                if slot < len(adj) and v['target']:
                    other = self.route(adj[slot], v['target'])[0]
                    value = (distance-other)/max(self.distance(v['node'], adj[slot]), 1e-6)
                    row.append(max(-1, min(1, value)) if math.isfinite(value) else -1)
                else:
                    row.append(0.)
            for action in range(7):
                if not mask[action]:
                    row.append(0.)
                    continue
                path = self._forecast(v, action)
                clearance = min((separation(path, other) for j, other in enumerate(waits) if j != i), default=1e6)
                row.append(min(3., clearance/self.config['separation_m'])/3.)
            plan = self.reservations.get(v['uav_id'])
            advice = plan['actions'].get(str(self.time), 0) if plan else None
            row.extend(float(advice == action) for action in range(7))
            row.append(float(plan is not None))
            row.append(((i-self.time) % len(self.vehicles))/max(1, len(self.vehicles)-1))
        obs['observation_version'] = CAMPUS_V2_VERSION
        return obs


def extend_campus_policy(old):
    """Explicit v1 -> v2 warm-start migration, preserving old logits exactly."""
    import torch
    from .learning import Policy
    if old.spec['actor_layout'] != 'campus-edge-v1':
        raise ValueError('Migration requires campus-edge-v1')
    model = Policy(**dict(old.spec, obs_size=CAMPUS_V2_SIZE, actor_layout='campus-edge-v2'))
    state = model.state_dict()
    for key, value in old.state_dict().items():
        if key == 'encoder.0.weight':
            state[key].zero_(); state[key][:, :66] = value
        elif key == 'critic.0.weight':
            state[key].zero_()
            for block in range(3 if old.spec['algorithm']=='mappo' else 1):
                state[key][:, block*88:block*88+66] = value[:, block*66:block*66+66]
        elif key == 'edge_actor.0.weight':
            state[key].zero_(); state[key][:, :value.shape[1]] = value
        else:
            state[key] = value.clone()
    model.load_state_dict(state)
    model.observation_version = CAMPUS_V2_VERSION
    model.campus_sha256 = old.campus_sha256
    return model
