# Web: các module hiển thị

Entry point là `index.html` → `app/bootstrap.js`. Chạy server từ repo root và mở `/web/`; không chạy server riêng bên trong thư mục này vì Cesium nằm tại `../node_modules/`.

| Folder / file | Chức năng | Đầu vào → đầu ra |
|---|---|---|
| `app/bootstrap.js` | Ghép các phần, cập nhật summary, bắt lỗi | Run → cảnh và điều khiển |
| `data/loadRun.js` | Tải JSON qua HTTP | URL → Promise run |
| `coordinates/localFrame.js` | Chuyển ENU sang ECEF | Cesium, WGS84 origin → origin + world(point) |
| `scene/SceneViewer.js` | Tạo Cesium Viewer và nền ellipsoid | Cesium → viewer |
| `layers/campus/CampusLayer.js` | Vẽ vật cản và cạnh hành lang | viewer, run, world → entities |
| `layers/uav/UavLayer.js` | Vẽ UAV, nhãn và vệt theo telemetry | viewer, run, world, start, at → entities |
| `playback/clock.js` | Khoảng thời gian phát lại | viewer, duration → start + at(seconds) |
| `controls/PlaybackControls.js` | Nút phát/dừng, về đầu, đồng hồ | viewer, run, start → DOM handlers |
| `styles/app.css` | Màu, kích thước và bố cục | CSS cho index.html |

## Quy tắc ghép module

- `bootstrap` là nơi ghép phụ thuộc. Các layer nhận viewer và hàm chuyển tọa độ qua tham số; không tự fetch run hoặc tự tạo viewer khác.
- `data` chỉ đọc; không sửa lịch. Hiện chưa validate run JSON đầy đủ trên browser.
- `coordinates` không sửa telemetry gốc. Tất cả layer dùng cùng `world` để tránh lệch trục.
- `playback` quyết định thời gian, `controls` phản ánh thao tác người dùng.
- `styles` chỉ quản lý trình bày. Không nhúng thuật toán điều phối vào frontend.
- Cesium được tải từ npm cục bộ; không cần token ion.

## Mở rộng

Lớp mô hình thật có thể thêm tại `layers/campus/`; importer và xử lý CRS phải ở pipeline riêng. Widget mới đặt tại `controls/`. Khi hỗ trợ chuyển run không reload, cần bổ sung cơ chế dispose entity/event handlers; hiện các module khởi tạo một lần.

## Kiểm tra

`npm run check` từ root kiểm tra cú pháp. Sau thay đổi UI, kiểm tra HTTP tải JS/CSS, không lỗi console, cảnh xuất hiện và nút phát/dừng/về đầu hoạt động. CI hiện không có browser/WebGL test tự động.

## Delivery Control Center preview

The frontend now includes a procedural Cesium campus, selectable UAVs, Fleet / Missions / Orders / Analytics views, route layers, 3D / overhead camera presets, and a playback scrubber with speed controls. All views describe simulation data; Orders are delivery requests derived from scenario missions, not an external order service.

```sh
npm ci
npm start
```

Open http://127.0.0.1:4180/web/. The server uses Node.js and works on Windows without Python. If `web/run.json` is absent, the viewer loads a deterministic four-UAV visual preview from `data/demoRun.js`. This preview is illustrative and is not validated by the Python coordination solver. If a generated `run.json` exists, it takes precedence; invalid data displays an error rather than silently switching to the demo.

Battery and cargo are unavailable in the existing telemetry contract and are shown as N/A / Not provided. Height is local ENU z, not height above terrain. Alerts are not evaluated in this UI. The 2D button is an overhead camera preset on the same 3D scene. Campus buildings and vegetation are procedural illustrations, not surveyed UTC assets.

New files: `controls/Dashboard.js` binds the operational panels to the simulation clock; `data/demoRun.js` supplies the standalone preview; `scripts/serve.mjs` serves local assets without extra dependencies.

Verification: `npm run check`; then check selection, play/pause, seek, reset, tabs, layer filters, camera reset, overhead view, panel visibility and narrow-screen scrolling in a WebGL-enabled browser.

Responsive inspector: desktop width is capped at 320px. Below 900px it becomes a bottom sheet, initially collapsed to fleet totals; tap or swipe the handle to open/close details. Header and summary remain fixed while the panel body scrolls, with playback controls always outside the sheet. Camera reset centers the campus on narrow screens.

Public demo: https://uav-delivery-utc.vercel.app/ (Vercel project: sonic-tin-gvy6baw, team: ndmcoder211005s-projects). This deployment was uploaded from the local build; Git auto-deploy is not connected yet. Rebuild with npm run build before deploying changes.

## Polished demo presentation

The preview includes deterministic mock order IDs, cargo, battery estimates, GPS/link quality, weather, an activity feed and daily analytics. These values are presentation data in `data/demoPresentation.js`, guarded by `run.preview`; they do not modify solver outputs or claim real UAV measurements. Imported runs retain unavailable battery/payload values. Fleet cards update in place during playback to preserve selection, focus and scroll. Demo playback starts automatically unless reduced motion is requested.

Laptop layouts show the complete primary fleet card at 1366×768. Phone layouts use a 2×2 aircraft selector in the expandable bottom sheet. The campus includes a pond, plazas, rooftop solar arrays and destination markers; all geometry remains illustrative.

## System Monitor

Open /system.html (or /web/system.html locally) for per-aircraft position and derived speed, signal history, raw telemetry JSON, playback and filterable transition events. Exports contain the selected aircraft or filtered events up to replay time. The page uses the same run.json loader and demo fallback as the map. Source health describes local dataset checks; live server logs, CPU, network, battery and radio metrics need a backend integration. No live monitoring connection is claimed.

Run monitor model checks with: node --test scripts/checks/system.test.mjs
