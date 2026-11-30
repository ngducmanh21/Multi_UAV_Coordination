from ..coordination.separation import separation


def summarize(plans, rows):
    minimum = min((separation(a['segments'], b['segments'])
                   for i, a in enumerate(plans) for b in plans[i+1:]), default=None)
    return {'minimum_separation_m': minimum,
            'duration_s': max(r['time_s'] for r in rows),
            'total_delay_s': sum(p['delay_s'] for p in plans)}
