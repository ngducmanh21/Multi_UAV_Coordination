export function buildBatteryStationsView(snapshot, config) {
  const rawStations = snapshot?.workflow?.battery_stations ?? {};
  const swapCfg = config?.campus?.battery_swap ?? {};
  const readyRatio = swapCfg.ready_ratio ?? 0.85;
  const activeSwaps = snapshot?.monitor?.battery_stations?.active_swaps ?? [];
  const activeByStation = new Map();
  for (const item of activeSwaps) {
    if (!item?.station_id) continue;
    const list = activeByStation.get(item.station_id) ?? [];
    list.push(item);
    activeByStation.set(item.station_id, list);
  }

  let totalPacks = 0;
  let readyPacks = 0;
  let chargingPacks = 0;
  let lowPacks = 0;
  let totalSwaps = 0;
  let totalPct = 0;

  const stations = Object.values(rawStations).map(station => {
    const packs = (station.packs ?? []).map(pack => {
      const batteryWh = Number(pack.battery_wh) > 0 ? Number(pack.battery_wh) : 30;
      const energyWh = Math.max(0, Math.min(batteryWh, Number(pack.energy_wh ?? batteryWh)));
      const pct = Math.round((100 * energyWh) / batteryWh);
      const status = pack.status
        ?? (energyWh / batteryWh >= readyRatio ? "ready" : energyWh / batteryWh >= 0.30 ? "charging" : "low");
      totalPacks += 1;
      totalPct += pct;
      if (status === "ready") readyPacks += 1;
      else if (status === "charging") chargingPacks += 1;
      else lowPacks += 1;
      return {
        packId: pack.pack_id,
        energyWh,
        batteryWh,
        pct,
        status,
        lastUav: pack.last_uav ?? null,
      };
    });

    const capacity = station.capacity ?? packs.length;
    const readyCount = packs.filter(p => p.status === "ready").length;
    const chargingCount = packs.filter(p => p.status === "charging").length;
    const lowCount = packs.filter(p => p.status === "low").length;
    const avgPct = packs.length ? Math.round(packs.reduce((s, p) => s + p.pct, 0) / packs.length) : 0;
    const swaps = Number(station.total_swaps ?? 0);
    totalSwaps += swaps;
    const stationActive = activeByStation.get(station.station_id) ?? [];
    let tone = "good";
    if (readyCount === 0 || lowCount >= 2) tone = "critical";
    else if (readyCount <= 1 || chargingCount > 0 || stationActive.length > 0) tone = "warning";

    return {
      stationId: station.station_id,
      padCode: station.pad_code ?? station.station_id,
      name: station.name ?? station.pad_code ?? station.station_id,
      role: station.role ?? "field",
      node: station.node,
      capacity,
      readyCount,
      chargingCount,
      lowCount,
      avgPct,
      totalSwaps: swaps,
      lastSwapS: station.last_swap_s ?? null,
      tone,
      activeSwaps: stationActive,
      packs,
    };
  });

  stations.sort((a, b) => {
    if ((a.role === "hub") !== (b.role === "hub")) return a.role === "hub" ? -1 : 1;
    if ((a.activeSwaps.length > 0) !== (b.activeSwaps.length > 0)) return a.activeSwaps.length ? -1 : 1;
    const ratioA = a.capacity ? a.readyCount / a.capacity : 1;
    const ratioB = b.capacity ? b.readyCount / b.capacity : 1;
    if (ratioA !== ratioB) return ratioA - ratioB;
    return a.padCode.localeCompare(b.padCode);
  });

  return {
    summary: {
      stationCount: stations.length,
      totalPacks,
      readyPacks,
      chargingPacks,
      lowPacks,
      totalSwaps,
      activeSwapCount: activeSwaps.length,
      avgPct: totalPacks ? Math.round(totalPct / totalPacks) : 0,
    },
    stations,
  };
}

export function filterBatteryStations(stations, { filter = "all", search = "" } = {}) {
  const q = search.trim().toLowerCase();
  return stations.filter(st => {
    if (filter === "hub" && st.role !== "hub") return false;
    if (filter === "field" && st.role !== "field") return false;
    if (filter === "active" && !st.activeSwaps.length && !st.chargingCount && !st.lowCount) return false;
    if (filter === "low" && st.readyCount > 1 && !st.lowCount) return false;
    if (q) {
      const hay = `${st.padCode} ${st.name} ${st.packs.map(p => p.packId).join(" ")}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}
