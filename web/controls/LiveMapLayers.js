import { airspacePaths, fleetRoutePlans } from "../data/liveTracking.js";
import { buildBatteryStationsView } from "../data/batteryStationsModel.js";
import { routeColors } from "../layers/uav/UavLayer.js";

export function bindLiveMapLayers(C, viewer, run, world, campus) {
  const controls = document.getElementById("layers");
  const routeStatus = document.getElementById("map-route-status");
  const routeLegend = document.getElementById("route-legend");
  const closeLegend = document.getElementById("closure-legend");
  const stationLegend = document.getElementById("station-legend");
  const toggleRoute = document.getElementById("toggle-workflow-route");
  const fitRoute = document.getElementById("fit-workflow-route");
  const toggleAllRoutes = document.getElementById("toggle-all-routes");
  const fitAllRoutes = document.getElementById("fit-all-routes");
  const toggleSwapStations = document.getElementById("toggle-swap-stations");
  const {nodes} = run.scenario;
  const pads = new Map(run.scenario.campus.pads.map(pad => [pad.node, pad.code]));
  const hub = run.scenario.campus.operations_hub?.locker_node
    ?? run.scenario.campus.pads.find(pad => pad.code === "P-HUB")?.node;
  const color = css => C.Color.fromCssColorString(css);
  let mission, signature, stationSignature;
  let planEntities = [], closedEntities = [], stationEntities = [], routePoints = [], allRoutePoints = [];
  let routeVisible = true;
  let allRoutesVisible = true;
  let stationsVisible = true;

  function drawLines(paths, width, material, target) {
    for (const path of paths) {
      const positions = path.map(node => world(nodes[node]));
      target.push(viewer.entities.add({polyline: {
        positions, width, arcType: C.ArcType.NONE, material,
      }}));
    }
  }

  function markPad(id, caption, fill) {
    if (!pads.has(id) || !nodes[id]) return;
    planEntities.push(viewer.entities.add({
      position: world(nodes[id]),
      point: {
        pixelSize: 13, color: fill, outlineColor: C.Color.WHITE,
        outlineWidth: 2, disableDepthTestDistance: Infinity,
      },
      label: {
        text: `${caption} · ${pads.get(id)}`, font: "bold 12px sans-serif",
        showBackground: true, backgroundColor: color("#132e49").withAlpha(0.94),
        pixelOffset: new C.Cartesian2(0, 19), disableDepthTestDistance: Infinity,
      },
    }));
  }

  function renderStations(snapshot) {
    const view = buildBatteryStationsView(snapshot, run.scenario);
    const hasStations = view.stations.length > 0;
    const sStamp = JSON.stringify([
      stationsVisible,
      view.summary.readyPacks,
      view.summary.totalPacks,
      view.stations.map(st => [st.stationId, st.readyCount, st.tone, st.activeSwaps.map(a => [a.uav_id, a.remaining_s])]),
    ]);
    if (sStamp === stationSignature) return;
    stationSignature = sStamp;
    for (const entity of stationEntities) viewer.entities.remove(entity);
    stationEntities = [];
    if (stationsVisible && hasStations) {
      for (const st of view.stations) {
        const coords = nodes[st.node];
        if (!coords) continue;
        const active = st.activeSwaps[0];
        const markerHex = active ? "#1d74d8"
          : st.tone === "critical" ? "#dc434e"
          : st.tone === "warning" ? "#e59417" : "#14a373";
        const labelText = active
          ? `⚡ ${st.padCode} · ${active.uav_id} (${active.remaining_s}s)`
          : `⚡ ${st.padCode} ${st.readyCount}/${st.capacity}`;
        stationEntities.push(viewer.entities.add({
          position: world([coords[0], coords[1], coords[2] + 4.5]),
          point: {
            pixelSize: st.role === "hub" ? 11 : 9,
            color: color(markerHex),
            outlineColor: C.Color.WHITE,
            outlineWidth: 1.5,
            disableDepthTestDistance: Infinity,
          },
          label: {
            text: labelText,
            font: "bold 11px sans-serif",
            showBackground: true,
            backgroundColor: color(active ? "#0d508b" : "#10323a").withAlpha(0.86),
            pixelOffset: new C.Cartesian2(0, -16),
            scaleByDistance: new C.NearFarScalar(120, 1.0, 900, 0.55),
            disableDepthTestDistance: Infinity,
          },
        }));
      }
    }
    if (toggleSwapStations) {
      toggleSwapStations.hidden = !hasStations;
      toggleSwapStations.setAttribute("aria-pressed", String(stationsVisible));
      toggleSwapStations.textContent = hasStations
        ? `Trạm pin (${view.summary.readyPacks}/${view.summary.totalPacks})`
        : "Trạm pin";
    }
    if (stationLegend) {
      stationLegend.hidden = !(stationsVisible && hasStations);
    }
  }

  function render() {
    const snapshot = run.online.snapshot;
    renderStations(snapshot);
    const flow = snapshot.workflow?.orders?.[mission?.id];
    const plan = flow?.plan;
    const order = snapshot.orders.find(item => item.order_id === mission?.id);
    const showPlan = routeVisible && Boolean(order && plan?.edges.length);
    const fleetRoutes = fleetRoutePlans(snapshot);
    const mode = controls.value;
    const stamp = JSON.stringify([
      mission?.id, mission?.compare, plan?.id, showPlan, allRoutesVisible, mode, snapshot.closed_edges,
      fleetRoutes.map(r => [r.uavId, r.orderId, r.planId, r.edges.length, r.edges[0]?.[0], r.edges.at(-1)?.[1]]),
    ]);
    if (stamp === signature) return;
    signature = stamp;
    for (const entity of [...planEntities, ...closedEntities]) viewer.entities.remove(entity);
    planEntities = [];
    closedEntities = [];
    routePoints = [];
    allRoutePoints = [];
    campus.setAirspaceVisible(mode !== "mission");
    for (const [node, marker] of campus.padMarkers) {
      const highlighted = showPlan && (node === flow.pickup_node || node === order.goal);
      marker.show = !highlighted && (mode !== "mission" || node === hub);
    }
    let drawnCount = 0;
    if (allRoutesVisible) {
      for (const route of fleetRoutes) {
        if (showPlan && (route.orderId === mission?.id || (plan?.uav_id && route.uavId === plan.uav_id))) {
          continue;
        }
        const paths = airspacePaths(route.edges, nodes, snapshot.closed_edges);
        if (!paths.length) continue;
        allRoutePoints.push(...paths.flat().map(node => world(nodes[node])));
        const uavCss = routeColors[route.colorIndex % routeColors.length];
        drawLines(paths, 2, new C.PolylineDashMaterialProperty({
          color: color(uavCss).withAlpha(0.48),
          gapColor: C.Color.TRANSPARENT,
          dashLength: 14,
        }), planEntities);
        drawnCount += 1;
      }
    }
    if (showPlan) {
      const main = airspacePaths(plan.edges, nodes, snapshot.closed_edges);
      routePoints = main.flat().map(node => world(nodes[node]));
      allRoutePoints.push(...routePoints);
      const focusedIndex = (snapshot.vehicles ?? []).findIndex(v => v.uav_id === plan?.uav_id);
      const focusedCss = focusedIndex >= 0 ? routeColors[focusedIndex % routeColors.length] : "#54e5c3";
      if (main.length) {
        drawLines(main, 2.6, new C.PolylineDashMaterialProperty({
          color: color(focusedCss).withAlpha(0.76),
          gapColor: C.Color.TRANSPARENT,
          dashLength: 16,
        }), planEntities);
        drawnCount += 1;
      }
      if (mission.compare) drawLines(airspacePaths(plan.alternate?.edges ?? [], nodes, snapshot.closed_edges),
        2, new C.PolylineDashMaterialProperty({
          color: color("#f7a936").withAlpha(0.62),
          gapColor: C.Color.TRANSPARENT,
          dashLength: 10,
        }), planEntities);
      markPad(flow.pickup_node, "Lấy", color("#0c9c77"));
      markPad(order.goal, "Giao", color("#1265f5"));
    }
    drawLines(snapshot.closed_edges.filter(([a, b]) => nodes[a] && nodes[b]), 5,
      new C.PolylineDashMaterialProperty({color: color("#ffc47c"), gapColor: color("#854119")}), closedEntities);
    routeLegend.hidden = !allRoutePoints.length;
    routeLegend.textContent = drawnCount > 1 ? `${drawnCount} tuyến bay` : "Tuyến đặt chỗ";
    closeLegend.hidden = !snapshot.closed_edges.length;
    closeLegend.textContent = snapshot.closed_edges.length ? `${snapshot.closed_edges.length} đoạn đóng` : "";
    routeStatus.textContent = showPlan ? `Tuyến ${order.order_id}` : drawnCount ? `${drawnCount} UAV đang bay theo tuyến` : "";
    routeStatus.hidden = !routeStatus.textContent;
    fitRoute.disabled = !routePoints.length;
    toggleRoute.hidden = !plan?.edges.length;
    toggleRoute.textContent = showPlan ? "Ẩn tuyến" : "Hiện tuyến";
    toggleRoute.setAttribute("aria-pressed", String(showPlan));
    if (toggleAllRoutes) {
      toggleAllRoutes.setAttribute("aria-pressed", String(allRoutesVisible));
      toggleAllRoutes.textContent = fleetRoutes.length ? `Tuyến cả đội (${fleetRoutes.length})` : "Tuyến cả đội";
    }
    if (fitAllRoutes) {
      fitAllRoutes.disabled = !fleetRoutes.length && !plan?.edges.length;
    }
    viewer.scene.requestRender();
  }

  controls.onchange = render;
  toggleRoute.onclick = () => {
    routeVisible = !routeVisible;
    render();
  };
  if (toggleAllRoutes) {
    toggleAllRoutes.onclick = () => {
      allRoutesVisible = !allRoutesVisible;
      render();
    };
  }
  if (toggleSwapStations) {
    toggleSwapStations.onclick = () => {
      stationsVisible = !stationsVisible;
      renderStations(run.online.snapshot);
      viewer.scene.requestRender();
    };
  }
  render();
  return {
    showMission(id, compare = false) {
      if (id !== mission?.id || compare !== mission?.compare) routeVisible = true;
      mission = {id, compare};
      render();
    },
    showAllRoutes() {
      allRoutesVisible = true;
      render();
    },
    routePoints: () => routePoints,
    allRoutePoints: () => allRoutePoints,
  };
}
