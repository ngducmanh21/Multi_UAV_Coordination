# Campus dùng chung giữa core và các bản đồ

## Nguồn dữ liệu

`web/assets/campus/airspace.json` chứa bãi đỗ, công trình mở rộng, vật cản và vùng cấm. `collision-source.json` chứa hình học va chạm trích từ mô hình gốc. `scripts/export-campus-core.mjs` dùng chính `campus-network.js` để xuất `network.json`: 2.045 nút, 3.991 cạnh, 23 bãi đỗ trên mặt đất. Build frontend tự xuất lại artifact này.

Campus 3D độc lập, Live Map quản lý và Simulation Lab dùng cùng ba mô hình GLB, hệ trục và dữ liệu hành lang. Core Python đọc graph xuất sẵn và kiểm tra độc lập từng đoạn với vật cản/vùng cấm. Hash graph bao gồm dữ liệu bố trí, mạng đường và ba GLB; frontend từ chối replay khác phiên bản thay vì ghép sai mô hình.

## Sử dụng

- Trang chính `/`: replay thực sự xuất từ core campus, có 4 UAV, 8 đơn; bấm Play hoặc tua thời gian.
- `/simulation.html`: chọn UTC Campus và heuristic hoặc Campus Graph-MAPPO, tạo phiên trên backend local. Bãi đích chỉ gồm bãi đỗ cố định. Có thể đóng/mở cạnh, tạo đơn và theo dõi telemetry.
- `/?live=1`: kết nối phiên Campus đang có trên backend, hiển thị snapshot thật trên bản đồ quản lý. Token chỉ giữ trong bộ nhớ, không lưu URL hoặc localStorage.
- Backend local HTTP: mở `http://127.0.0.1:8000/app/simulation.html`, sau đó `http://127.0.0.1:8000/app/?live=1`. Không kết nối HTTP từ trang Vercel HTTPS. Backend public HTTPS là giai đoạn triển khai riêng.

Khi cập nhật hình học, tạo phiên mới. Khôi phục phiên campus cũ với hash/nút/cạnh khác bị từ chối; replay lịch sử cần giữ bộ assets tương ứng.

## Core mô phỏng

UAV chỉ di chuyển trên cạnh hành lang đã kiểm tra, hạ thẳng đứng ở trục tiếp cận bãi cố định. Tốc độ hiện tại 3 m/s, khoảng cách tối thiểu yêu cầu 6 m, tải tối đa 3 kg. Mỗi UAV nhận hàng ở bãi home được phân công; bãi trung tâm và y tế là hai trong các kho home. Đây là kịch bản nghiên cứu, không phải tọa độ khảo sát hay mô hình động lực bay thật.

Đặt chỗ theo không gian/thời gian và shield kiểm tra khoảng cách liên tục. Planner ưu tiên đường không gian với thời gian chờ xuất phát được kiểm tra; nếu không tìm được giờ xuất phát an toàn trong ngân sách, hoãn phân công/tái lập lịch thay vì tìm kiếm không giới hạn. Grid cũ vẫn dùng tìm kiếm theo thời gian. Không tuyên bố tối ưu toàn cục.

Campus có tối đa 6 cạnh kề (7 action gồm WAIT); grid cũ vẫn 5 action. API từ chối checkpoint MAPPO/Graph-MAPPO của grid trên campus, tránh dùng sai action layout. Model campus có observation 66 đặc trưng, 7 action và checkpoint riêng; xem [training campus](CAMPUS_LEARNING.md).

## Tạo lại và kiểm tra

```text
node scripts/export-campus-core.mjs
python scripts/run-campus-core.py
python -m unittest tests.test_campus_core tests.test_online_api
node --test scripts/checks/campus.test.mjs
node scripts/build.mjs
```

Vercel phục vụ frontend và replay, không tự chạy Python/PostgreSQL. Chế độ live chỉ được ghi nhận khi kết nối thành công backend; mất kết nối giữ snapshot cũ và báo rõ.
