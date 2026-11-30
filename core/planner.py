"""Shortest corridor routes and conservative obstacle checks, in local ENU metres."""
import heapq
import math


def intersects(a, b, box, margin=0):
    lo, hi = 0.0, 1.0
    for i in range(3):
        lower, upper = box['min'][i]-margin, box['max'][i]+margin
        d = b[i]-a[i]
        if abs(d) < 1e-12:
            if not lower <= a[i] <= upper:
                return False
        else:
            t0, t1 = sorted(((lower-a[i])/d, (upper-a[i])/d))
            lo, hi = max(lo, t0), min(hi, t1)
            if lo > hi:
                return False
    return True


def shortest_path(scene, start, goal):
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
            return [nodes[n] for n in path]
        visited.add(node)
        for neighbor, distance in graph[node]:
            heapq.heappush(queue, (cost+distance, neighbor, path+[neighbor]))
    raise ValueError(f'No obstacle-free corridor from {start} to {goal}')
