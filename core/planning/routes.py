import heapq
import math
from ..geometry.obstacles import intersects


def shortest_path(scene, start, goal, return_node_ids=False):
    nodes = scene['nodes']
    graph = {n: [] for n in nodes}
    for a, b in scene['edges']:
        if any(intersects(nodes[a], nodes[b], box, scene['rules']['obstacle_clearance_m'])
               for box in scene['obstacles']):
            continue
        distance = math.dist(nodes[a], nodes[b])
        graph[a].append((b, distance))
        graph[b].append((a, distance))
    queue = [(0, start, [start])]
    visited = set()
    while queue:
        cost, node, path = heapq.heappop(queue)
        if node in visited:
            continue
        if node == goal:
            return path if return_node_ids else [nodes[n] for n in path]
        visited.add(node)
        for neighbor, distance in graph[node]:
            heapq.heappush(queue, (cost+distance, neighbor, path+[neighbor]))
    raise ValueError(f'No obstacle-free corridor from {start} to {goal}')
