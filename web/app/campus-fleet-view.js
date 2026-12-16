import { corridorLines } from "../layers/campus/SharedCampus.js";

export function fleetView(C, viewer, world, layout) {
  const drones = [], tracks = [];
  let previousFleet;
  let pulse;
  function refreshModels() {
    // Cesium needs additional frames for model decode/upload after a paused seek.
    clearInterval(pulse);
    let frames = 0;
    pulse = setInterval(() => {
      viewer.scene.requestRender();
      if (++frames >= 20) clearInterval(pulse);
    }, 100);
  }
  const color = C.Color.fromCssColorString;
  const shade = z => layout.levels.find(l=>l.z===z)?.color ?? "#29a9a1";
  function drawFleet(fleet, states, selected) {
    states.forEach((state, index) => {
      const drone = drones[index] ??= viewer.entities.add({
        show:false,
        position: world(state.point),
        point:{pixelSize:8, color:color("#ffbd50"), outlineColor:color("#523014"), outlineWidth:1,
          distanceDisplayCondition:new C.DistanceDisplayCondition(160,3000)},
        orientation: C.Transforms.headingPitchRollQuaternion(world([0,0,0]), new C.HeadingPitchRoll()),
        model: {uri:"assets/campus/uav.glb", scale:1, minimumPixelSize:14},
        label: {
          font:"bold 12px sans-serif", showBackground:true, text:fleet.flights[index].id.slice(-2),
          pixelOffset:new C.Cartesian2(0,index%2 ? 21 : -21), fillColor:C.Color.WHITE,
        },
      });
      if (state.visible && !drone.show) refreshModels();
      drone.show = state.visible;
      drone.position = world(state.point);
      drone.label.backgroundColor = color(index === selected ? "#925214" : "#164338");
    });
  }

  function drawRoutes(fleet, selected, entities) {
    function highlight() {
      tracks.forEach((track,i) => {
        track.polyline.material = color(i === selected ? "#ffba50" : shade(fleet.flights[i].axis.maxAltitude));
        track.polyline.width = i === selected ? 4 : 2.5;
      });
    }
    if (fleet === previousFleet) {
      highlight();
      return;
    }
    previousFleet = fleet;
    tracks.length = 0;
    const line = (points, tint, width, alpha) => {
      entities.push(viewer.entities.add({polyline:{
        positions:points.map(world), width, arcType:C.ArcType.NONE,
        material:color(tint).withAlpha(alpha),
      }}));
    };
    const drawn = new Set();
    for (const f of fleet.flights) {
      const axis = f.axis;
      line(f.route.points, shade(axis.maxAltitude), 2.5, 1);
      tracks.push(entities.at(-1));
      for (const [i,leg] of axis.legs.entries()) {
        if (drawn.has(leg.id)) continue;
        drawn.add(leg.id);
        const a = axis.points[i], b = axis.points[i+1];
        const tint = shade(a[2]);
        if (leg.kind === "corridor") {
          const [left,right] = corridorLines(a,b,leg);
          line(left,tint,1.5,0.85);
          line(right,tint,1.5,0.85);
          // Horizontal grid segments are axis-aligned in the campus ENU frame.
          const center = world(a.map((x,k)=>(x+b[k])/2));
          entities.push(viewer.entities.add({
            position:center,
            orientation:C.Transforms.headingPitchRollQuaternion(center,new C.HeadingPitchRoll()),
            box:{
              dimensions:new C.Cartesian3(Math.abs(a[0]-b[0]) || leg.width,
                Math.abs(a[1]-b[1]) || leg.width, 0.08),
              material:color(tint).withAlpha(0.16),
            },
          }));
        } else if (leg.kind === "access") {
          line([a,b],tint,4,0.45);
        } else {
          entities.push(viewer.entities.add({
            position:world(a.map((v,k)=>(v+b[k])/2)),
            cylinder:{length:leg.length,topRadius:leg.width/2,bottomRadius:leg.width/2,
              material:color(tint).withAlpha(0.2),slices:12},
          }));
        }
      }
    }
    highlight();
    refreshModels();
  }

  function roster(fleet, selected, width, onSelect) {
    if (fleet !== previousFleet) drones.forEach(d => d.show = false);
    const list = document.getElementById("fleet-list"), summary = document.getElementById("fleet-summary");
    list.replaceChildren();
    summary.textContent = "";
    if (!fleet) return;
    const gap = fleet.minimum === null ? "" : ` · Gần nhất ${fleet.minimum.toFixed(1)} m`;
    const narrow = fleet.flights.some(f => f.route.legs.some(e => e.kind === "corridor" && e.width < width));
    summary.textContent = `Tối đa ${width/6} làn/tầng${gap}. ${narrow ? "Có đoạn thu hẹp. " : ""}Chọn UAV để xem tuyến riêng.`;
    fleet.flights.forEach((f,i) => {
      const button = document.createElement("button");
      button.setAttribute("aria-pressed", String(i === selected));
      const z = f.route.maxAltitude;
      button.style.setProperty("--tier",shade(z));
      for (const [tag,text] of [["strong", f.id], ["span", `${z} m · ${f.lane ? "Làn "+f.lane : "Chung"}`],
        ["span", `Bay lúc ${f.departure} s`]]) {
        const row = document.createElement(tag);
        row.textContent = text;
        button.append(row);
      }
      button.onclick = () => {
        onSelect(i);
        list.children[i].focus({preventScroll:true});
      };
      list.append(button);
    });
  }
  return {drawFleet,drawRoutes,roster};
}
