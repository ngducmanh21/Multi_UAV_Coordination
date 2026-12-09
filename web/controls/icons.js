const paths = {
  drone:
    "M8 8l8 8M16 8l-8 8M9 12h6M5 4a4 2 0 1 0 0 4 4 2 0 1 0 0-4M19 4a4 2 0 1 0 0 4 4 2 0 1 0 0-4M5 16a4 2 0 1 0 0 4 4 2 0 1 0 0-4M19 16a4 2 0 1 0 0 4 4 2 0 1 0 0-4",
  map: "M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3V6zm6-3v15m6-12v15",
  mission: "M9 4H5v17h14V4h-4M9 3h6v4H9zM8 13l2 2 5-5",
  box: "M3 7l9-5 9 5v10l-9 5-9-5V7zm0 0l9 5 9-5m-9 5v10M7 5l10 5",
  chart: "M4 3v18h18M9 17v-6m5 6V6m5 11V9",
  bell: "M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4",
  system: "M3 4h18v6H3zM3 14h18v6H3zM7 7h.01M7 17h.01M11 7h6m-6 10h6",
  signal: "M3 8a14 14 0 0 1 18 0M6 12a9 9 0 0 1 12 0m-9 4a4.5 4.5 0 0 1 6 0m-3 4h.01",
  tools: "M4 7h16M4 17h16M9 4v6m6 4v6",
  wind: "M3 8h12a3 3 0 1 0-3-3M3 12h16a3 3 0 1 1-3 3M3 16h6a3 3 0 1 1-3 3",
  sun: "M12 8a4 4 0 1 0 0 8 4 4 0 1 0 0-8M12 2v2m0 16v2M2 12h2m16 0h2M5 5l2 2m10 10l2 2M5 19l2-2M17 7l2-2",
  pin: "M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 0 1 16 0zM12 7a3 3 0 1 0 0 6 3 3 0 1 0 0-6",
  target: "M12 3v3m0 12v3M3 12h3m12 0h3M12 6a6 6 0 1 0 0 12 6 6 0 1 0 0-12",
  layers: "M3 7l9-5 9 5-9 5-9-5zm0 5l9 5 9-5M3 17l9 5 9-5",
  expand: "M8 3H3v5m13-5h5v5M3 16v5h5m8 0h5v-5",
  play: "M8 4l13 8-13 8V4",
  pause: "M8 4v16M16 4v16",
  reset: "M3 10a9 9 0 1 1 2 9M3 3v7h7",
  chevron: "M9 5l7 7-7 7",
  battery: "M3 6h16v12H3zM22 10v4M6 9h10v6H6z",
  check: "M5 12l4 4L19 6",
  close: "M6 6l12 12M18 6L6 18",
  clock: "M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18M12 7v5l3 2",
};
export function icon(name, cls = "") {
  return `<svg class="icon ${cls}" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name] ?? paths.drone}"/></svg>`;
}
