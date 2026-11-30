import math
from ..simulation.trajectory import position


def separation(left, right):
    best = math.inf
    for a in left:
        for b in right:
            lo, hi = max(a[0], b[0]), min(a[1], b[1])
            if lo > hi:
                continue
            pa, pb = position(a, lo), position(b, lo)
            delta = [x-y for x, y in zip(pa, pb)]
            velocity = [(a[3][i]-a[2][i])/(a[1]-a[0]) -
                        (b[3][i]-b[2][i])/(b[1]-b[0]) for i in range(3)]
            vv = sum(v*v for v in velocity)
            dt = max(0, min(hi-lo, -sum(d*v for d,v in zip(delta,velocity))/vv)) if vv else 0
            best = min(best, math.sqrt(sum((d+v*dt)**2 for d,v in zip(delta,velocity))))
    return best
