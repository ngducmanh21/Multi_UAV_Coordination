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
