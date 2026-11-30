# Phạm vi và kiến trúc

## Mục tiêu bản đầu

Hai UAV giao hàng trên mạng hành lang nhỏ; có các trạng thái chờ, lấy hàng, bay, giao hàng, hoàn tất. Tách lõi Python khỏi hiển thị để thay thế dữ liệu bản đồ và thuật toán sau này.

Luồng: scenario JSON → validate → Dijkstra trên hành lang không chạm vật cản → giãn lịch xuất phát → kiểm tra khoảng cách liên tục → CSV/JSON → CesiumJS replay.

## Ranh giới module

- planning/routes: mạng vô hướng, độ dài Euclid, hộp vật cản có đệm an toàn.
- simulation/trajectory: vận tốc hằng theo từng đoạn; dựng các đoạn bay và đoạn đứng yên.
- coordination: đặt lịch ưu tiên và kiểm tra chuyển động tương đối.
- telemetry: lấy mẫu trạng thái và xuất CSV.
- evaluation: tổng hợp chỉ số separation, thời lượng và trì hoãn.
- validation/scenario: dữ liệu hữu hạn, định danh, quan hệ tham chiếu, tham số dương.
- application/cli: lưu kết quả, không ghi đè run cũ; không phải dịch vụ telemetry trực tiếp.
- viewer: chỉ đọc kết quả; không tự sửa đường bay hoặc quyết định an toàn.

## Mở rộng theo giai đoạn

1. Baseline hiện tại: 2 UAV, graph nhỏ, log, kiểm thử, replay.
2. Đọc IFC bằng IfcOpenShell; làm sạch đám mây điểm với CloudCompare. Xuất mesh GLB/3D Tiles để hiển thị và hộp/voxel riêng để kiểm tra va chạm. Bắt buộc thống nhất đơn vị, trục, gốc và cao độ; không dùng phép dịch tùy ý để coi là khảo sát đúng.
3. Thí nghiệm nhiều số UAV, độ rộng hành lang, tốc độ, độ trễ; so sánh baseline không điều phối với scheduler. Bổ sung batch runner và metrics trước khi tuyên bố kết quả nghiên cứu.
4. PX4 SITL + QGroundControl, qua adapter riêng. Phải mô phỏng động học, gia tốc, cất/hạ cánh và sai số bám quỹ đạo trước khi tiến tới thực địa.

Không làm LOD 300 nội thất cho nhiệm vụ bay ngoài trời. Chưa có mô hình pin, gió, nhiễu GNSS, kết nối mạng, điều khiển bay, hoặc chứng nhận an toàn thực địa.

## Component giao diện

- `SceneViewer`: khởi tạo Cesium, nền ellipsoid và cấu hình viewer.
- `CampusLayer`: vật cản và cạnh hành lang từ scenario.
- `UavLayer`: vị trí theo thời gian, nhãn và vệt bay.
- `PlaybackControls`: phát/dừng, về đầu và đồng hồ.
- `app/bootstrap.js`: tải run, chuyển ENU, ghép các component.

Theo phạm vi hiện tại, dừng ở codebase/component và ví dụ kết nối nhỏ. Không mở rộng thuật toán hoặc dữ liệu thật trước khi chốt thiết kế với nhóm.

Cây thư mục chi tiết và nguyên tắc phụ thuộc: [core/README.md](../../core/README.md).
