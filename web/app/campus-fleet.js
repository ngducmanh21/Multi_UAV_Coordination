import { planRoute, routePosition, segmentIntersectsBox } from "./campus-network.js";

const spacing = 6; // simulation metres between adjacent lane centres
const turnTime = 2; // pad occupancy after touchdown, before removal from this demo
const distance = (a, b) => Math.hypot(...a.map((x, k) => x - b[k]));

function availableWidth(network, layout, edge, width) {
  if (edge.kind !== "corridor") return edge.width;
  const a = network.nodes.get(edge.a).p, b = network.nodes.get(edge.b).p;
  // Axis-aligned campus grid. Include the whole bend square at both ends.
  if (width > edge.width) {
    const w = width;
    const half = w / 2, margin = layout.clearance_m + half - edge.width / 2;
    if ([a,b].some(p => [0,1].some(i =>
      p[i] - half < layout.bounds.min[i] || p[i] + half > layout.bounds.max[i]))) return edge.width;
    if (!network.restrictions.some(box => segmentIntersectsBox(a, b, box, margin))) return w;
  }
  return edge.width;
}

function laneRoute(base, network, lane, width) {
  const offset = (lane - (width / spacing - 1) / 2) * spacing;
  // Staggered launches can catch up on the wider sections. The continuous
  // reservation check below still covers every merge and speed change.
  const cruiseSpeed = 8 - (width / spacing - lane - 1) * 1.5;
  const normals = base.legs.map((e,i) => {
    if (e.width !== width || e.kind !== "corridor") return null;
    const a = base.points[i], b = base.points[i+1];
    return [(a[1]-b[1])/e.length, (b[0]-a[0])/e.length, 0];
  });
  // Miter the two offsets at a right-angle bend. Merge at bottlenecks/shafts.
  const junctions = base.points.map((p,i) => {
    const before = normals[i-1], after = normals[i];
    if (!before || !after) return p;
    return p.map((x,k) => x + offset * (before[k] || after[k]));
  });
  const points = [junctions[0]], legs = [];
  let length = 0, duration = 0;
  base.legs.forEach((edge,i) => {
    const n = normals[i], end = junctions[i+1];
    const targets = [];
    // A short taper keeps even isolated wide edges usable by parallel traffic.
    if (n && offset) {
      for (const t of [0.3, 0.7]) {
        if (t < 0.5 ? normals[i-1] : normals[i+1]) continue;
        targets.push(base.points[i].map((x,k) =>
          x + t * (base.points[i+1][k] - x) + n[k] * offset));
      }
    }
    targets.push(end);
    for (const point of targets) {
      const start = points.at(-1), d = distance(start, point);
      if (d < 1e-8) continue;
      const seconds = n ? d / cruiseSpeed : d * edge.duration / edge.length;
      legs.push({...edge, length:d, duration:seconds, speed_mps:d/seconds, lane:n ? lane+1 : null});
      points.push(point);
      length += d;
      duration += seconds;
    }
  });
  if (legs.some((_,i) => !network.clear(points[i], points[i+1]))) return null;
  return {points, legs, duration, length, maxAltitude:base.maxAltitude};
}

function segments(route) {
  let t = 0;
  const parts = route.legs.map((leg,i) => {
    const p = route.points[i], start = t;
    t += leg.duration;
    return {start, end:t, p, v:p.map((x,k) => (route.points[i+1][k]-x)/leg.duration)};
  });
  parts.push({start:t, end:t+turnTime, p:route.points.at(-1), v:[0,0,0]});
  return parts;
}

// Exact closest approach over overlapping linear intervals, including pad service.
export function closest(a, b, delay = 0) {
  let best = Infinity;
  for (let i=0,j=0; i<a.length && j<b.length;) {
    const x=a[i], y=b[j], lo=Math.max(x.start+delay,y.start), hi=Math.min(x.end+delay,y.end);
    if (lo <= hi) {
      let vv=0, rv=0, rr=0;
      for (let k=0; k<3; k++) {
        const v=x.v[k]-y.v[k];
        const r=x.p[k]+x.v[k]*(lo-x.start-delay)-y.p[k]-y.v[k]*(lo-y.start);
        vv+=v*v; rv+=r*v; rr+=r*r;
      }
      const t=vv ? Math.max(0,Math.min(hi-lo,-rv/vv)) : 0;
      best=Math.min(best,rr+2*t*rv+t*t*vv);
    }
    if (x.end+delay <= y.end) i++; else j++;
  }
  return Math.sqrt(Math.max(0,best));
}

export function planFleet(network, layout, from, to, closed, {count,width,levels}) {
  if (![6,12,18].includes(width) || !Number.isInteger(count) || count<1 || count>8 ||
      !Number.isInteger(levels) || levels<1 || levels>layout.levels.length) return null;
  const flights=[], booked=[], routes=new Map(), lanes=width/spacing;
  let minimum=Infinity, duration=0;
  for (let i=0; i<count; i++) {
    const groupSize = Math.min(lanes, Math.ceil(count/levels));
    const tier = Math.floor(i/groupSize)%levels, lane = i%groupSize;
    if (!routes.has(tier)) {
      const z=levels===1 ? null : layout.levels[tier].z;
      const path=planRoute(network,from,to,closed,z);
      if (!path) return null;
      path.legs=path.legs.map(edge => ({...edge,width:availableWidth(network,layout,edge,width)}));
      routes.set(tier,path);
    }
    const axis=routes.get(tier);
    const route=laneRoute(axis,network,lane,width);
    if (!route) return null;
    const parts=segments(route);
    let departure=0, gap;
    // Search half-second slots. Once all previous flights have cleared, a slot exists.
    do {
      gap=Math.min(...booked.map(other => closest(parts,other,departure)));
      if (gap >= spacing-1e-7) break;
      departure+=0.5;
    } while (departure<=duration+turnTime+1);
    if (gap < spacing-1e-7) return null;
    booked.push(parts.map(s=>({...s,start:s.start+departure,end:s.end+departure})));
    minimum=Math.min(minimum,gap);
    duration=Math.max(duration,departure+route.duration);
    flights.push({id:"UAV-"+String(i+1).padStart(2,"0"), departure, lane:route.legs.some(e=>e.lane) ? lane+1 : null,
      route, axis});
  }
  const parallel = parallelMoments(flights);
  return {flights,duration,parallel,minimum:Number.isFinite(minimum)?minimum:null,spacing,turnTime};
}

// Find actual simultaneous use of the same grid edge, excluding tapers.
function parallelMoments(flights) {
  const edges = new Map(), best = new Map();
  for (const [index, f] of flights.entries()) {
    let start = f.departure;
    for (const [k, leg] of f.route.legs.entries()) {
      const end = start + leg.duration;
      const a = f.route.points[k], b = f.route.points[k+1];
      if (leg.lane && (a[0] === b[0] || a[1] === b[1])) {
        const previous = edges.get(leg.id) ?? [];
        for (const other of previous) {
          if (other.lane === leg.lane) continue;
          const lo = Math.max(start, other.start), hi = Math.min(end, other.end);
          if (hi-lo < 0.2 || hi-lo <= (best.get(a[2])?.duration ?? 0)) continue;
          best.set(a[2], {z:a[2], time:(lo+hi)/2, duration:hi-lo, pair:[other.index,index]});
        }
        previous.push({index, start, end, lane:leg.lane});
        edges.set(leg.id, previous);
      }
      start = end;
    }
  }
  return [...best.values()].sort((a,b) => a.z-b.z);
}

export function fleetPosition(flight,t) {
  const local=t-flight.departure;
  const state=routePosition(flight.route,local);
  return {...state, visible:local>=0 && local<=flight.route.duration+turnTime,
    status:local<0 ? "Chờ xuất phát" : local>=flight.route.duration-1e-8 ? "Đã đến" : "Đang bay"};
}
