import { icon } from "./icons.js";
import { campusPage, campusReplayFor, campusReplays } from "../data/campusSessions.js";

const sessionLabels = {
  loading: "Đang tải",
  replay: "Replay",
  live: "Live mô phỏng",
  connecting: "Kết nối",
  offline: "Mất kết nối",
  error: "Lỗi tải",
};

export function setSessionStatus(status) {
  const summary = document.querySelector("#session-selector summary");
  if (summary.dataset.status === status) return;
  summary.dataset.status = status;
  document.getElementById("session-label").textContent = sessionLabels[status];
}

export function mountControlHeader(page, query) {
  const header = document.querySelector(".control-header");
  const isMap = page === "map";
  const live = isMap && query.has("live");
  const { key: policy } = campusReplayFor(query);
  const system = campusPage("system.html", { policy, archive: true });
  const map = campusPage("./", { policy });
  const missions = campusPage("./", { policy, view: "missions" });
  const analytics = campusPage("./", { policy, view: "analytics" });
  const systemIcon = icon("system");
  header.innerHTML = `
    <a class="control-brand" href="${isMap && live ? "./" : map}" aria-label="UTC UAV Control Center">
      ${icon("drone")}<span>UTC <strong>UAV Control</strong></span>
    </a>
    <nav class="control-nav" aria-label="Điều hướng chính">
      ${isMap
        ? `<button type="button" class="active" data-view="map" disabled aria-pressed="true">${icon("map")}<span>Live Map</span></button>
           <button type="button" data-view="missions" disabled aria-pressed="false">${icon("mission")}<span>Missions</span></button>`
        : `<a href="${map}">${icon("map")}<span>Live Map</span></a>
           <a href="${missions}">${icon("mission")}<span>Missions</span></a>`}
      <a href="${system}" ${isMap ? (live ? 'title="System · mở replay đã lưu"' : "") : 'aria-current="page"'}>${systemIcon}<span>System</span></a>
    </nav>
    <div class="control-actions">
      <details id="session-selector" class="control-menu">
        <summary aria-labelledby="session-prefix session-label">
          <span class="session-dot" aria-hidden="true"></span>
          <span id="session-prefix" class="control-sr">Phiên </span><span id="session-label" role="status">Đang tải</span>
          ${icon("chevron", "menu-chevron")}
        </summary>
        <div class="control-popover">
          <p>Phiên campus</p>
          <a href="./?live=1" ${live ? 'aria-current="true"' : ""}>
            ${icon("signal")}<span>Kết nối phiên live<small>Backend mô phỏng</small></span>
          </a>
          ${!isMap ? `<a href="system.html">${systemIcon}<span>System live</span></a>` : ""}
          ${campusReplays.map(replay => `
            <a href="${campusPage(isMap ? "./" : "system.html", {policy: replay.key, archive: !isMap})}"
               ${!live && replay.key === policy ? 'aria-current="true"' : ""}>
              ${icon("clock")}<span>${replay.title}<small>Replay</small></span>
            </a>`).join("")}
        </div>
      </details>
      <details class="control-menu">
        <summary class="tools-trigger" aria-label="Công cụ">${icon("tools")}<span>Công cụ</span></summary>
        <div class="control-popover">
          <p>Công cụ</p>
          ${isMap
            ? `<button type="button" data-view="analytics" disabled>${icon("chart")}<span>Báo cáo phiên</span></button>`
            : `<a href="${analytics}">${icon("chart")}<span>Báo cáo phiên</span></a>`}
          <a href="simulation.html">${icon("tools")}<span>Simulation Lab</span></a>
          <a href="schema.html">${systemIcon}<span>Data schema</span></a>
        </div>
      </details>
    </div>`;
  const menus = [...header.querySelectorAll("details")];
  for (const menu of menus) {
    menu.addEventListener("toggle", () => {
      if (menu.open) menus.filter(other => other !== menu).forEach(other => { other.open = false; });
    });
  }
  document.addEventListener("click", event => {
    for (const menu of menus) {
      if (!menu.contains(event.target)) menu.open = false;
    }
  });
  document.addEventListener("keydown", event => {
    const open = menus.find(menu => menu.open);
    if (event.key === "Escape" && open) {
      event.preventDefault();
      open.open = false;
      open.querySelector("summary").focus();
    }
  });
  if (live) setSessionStatus("connecting");
}
