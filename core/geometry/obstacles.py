"""Segment versus inflated axis-aligned box."""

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
