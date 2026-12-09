# Frontend điều phối UAV

Frontend dùng JavaScript ES modules và Cesium. Chạy theo [hướng dẫn local](../HOW_TO_RUN.md) để dùng ca điều phối. `npm run build` tạo `dist/`, được backend phục vụ dưới `/app/`.

| Trang | Luồng và mã nguồn |
| --- | --- |
| [Live Map](index.html) | [`app/bootstrap.js`](app/bootstrap.js) tạo cảnh. [`data/liveCampus.js`](data/liveCampus.js) lấy vị trí và sự kiện mới. [`playback/liveBuffer.js`](playback/liveBuffer.js) làm mượt chuyển động giữa các mẫu. |
| Missions | [`controls/DispatchWorkspace.js`](controls/DispatchWorkspace.js) ghép popup, tạo đơn và nhập Excel trong Live Map. |
| [System](system.html) | [`app/liveSystem.js`](app/liveSystem.js) quản lý các khối telemetry, ca, đội bay, sự cố và nhật ký. Với `?archive=1`, [`app/systemReplay.js`](app/systemReplay.js) mở bộ xem replay. |
| [Campus 3D](campus.html) | [`app/campus.js`](app/campus.js) hiển thị mô hình, điểm hẹn và tuyến minh họa. Camera dùng giới hạn Campus chung với Live Map. |
| [Simulation Lab](simulation.html) | [`app/simulation.js`](app/simulation.js) tạo phiên nghiên cứu và đọc snapshot/stream hoặc replay. |

Kết nối Live Map và System đi qua [`data/liveOperations.js`](data/liveOperations.js). Ca local tự nối cùng origin khi được backend bật. Cấu hình kết nối từ xa nằm trong `sessionStorage` của tab. Khi mất kết nối, giao diện giữ trạng thái nhận gần nhất và hiển thị nhãn mất kết nối.

Nhóm `layers/` chỉ vẽ dữ liệu; `coordinates/` chuyển tọa độ bằng hệ trục dùng chung. Tuyến, trạng thái chuyến và quyết định an toàn lấy từ backend. Tách nút/camera/lớp hiển thị khỏi logic điều phối.

Để xem giao diện mà chưa chạy backend, dùng `npm ci` rồi `npm start` tại gốc repo. Mở [Campus 3D](http://127.0.0.1:4180/web/campus.html) hoặc [System archive](http://127.0.0.1:4180/web/system.html?archive=1).

```sh
npm run check
npm run test:contracts
npm run build
```

Khi thay giao diện, kiểm tra cả desktop lẫn điện thoại với luồng thao tác tương ứng. Xem [quy tắc kiểm thử](../docs/project/RULES.md#kiểm-thử-và-phát-hành).
