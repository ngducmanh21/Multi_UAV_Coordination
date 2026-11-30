import math


def position(segment, t):
    t0, t1, a, b, _ = segment
    f = (t-t0)/(t1-t0)
    return [x+(y-x)*f for x, y in zip(a, b)]


def trajectory(route, departure, speed, pickup, delivery):
    segments = []
    t = 0.0
    for duration, status in [(departure, 'waiting'), (pickup, 'pickup')]:
        if duration:
            segments.append((t, t+duration, route[0], route[0], status))
            t += duration
    for a, b in zip(route, route[1:]):
        duration = math.dist(a,b)/speed
        if duration:
            segments.append((t,t+duration,a,b,'flying'))
            t += duration
    if delivery:
        segments.append((t,t+delivery,route[-1],route[-1],'delivery'))
    return segments
