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

def make_env(config):
    return CampusEnv(config) if config.get('map_id')=='utc-campus' else CorridorEnv(config)
