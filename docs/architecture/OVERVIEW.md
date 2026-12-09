# Kiến trúc Multi UAV Coordination

## Luồng vận hành

1. **Nhận đơn.** Missions gửi đơn thủ công hoặc đọc file Excel qua API để xem lỗi từng dòng trước khi nhập. Đơn có bãi lấy, bãi giao, thông tin kiện, hạn và mức ưu tiên.
2. **Phân công và đặt chỗ.** Trong ca đang chạy, core chọn đơn theo ưu tiên, hạn và thứ tự nhận. Greedy so phương án UAV theo ETA, pin và quãng đường. Mỗi chuyến phải dành chỗ cho hành lang và các điểm phục vụ. Khi thiếu điều kiện, hệ thống lưu lý do chờ để xét lại.
3. **Thực thi trong mô phỏng.** UAV bay tới bãi lấy, nhận kiện đã đặt sẵn, giao và tự tạo biên nhận. Khi rảnh, UAV về ô được giao tại hub để sạc. Sự cố đóng đoạn có thể làm đổi tuyến hoặc giữ ca.
4. **Lưu và hiển thị.** Backend lưu ca, trạng thái và sự kiện vào PostgreSQL. Live Map lấy mẫu vị trí tăng dần qua API và nội suy trong cửa sổ ngắn. System đọc báo cáo ca để hiển thị biểu đồ, cảnh báo, nhật ký và các lệnh vận hành. Lịch bay do core quyết định.

## Ranh giới mã nguồn

| Khu vực | Trách nhiệm |
| --- | --- |
| [`backend/operations.py`](../../backend/operations.py) | Kiểm tra đơn, Excel và mã điểm hẹn |
| [`backend/app.py`](../../backend/app.py) | API điều phối, API/WebSocket cho Lab và vòng đời phiên |
| [`backend/storage.py`](../../backend/storage.py) | Ghi snapshot, sự kiện và dữ liệu thời gian trong PostgreSQL |
| [`core/online/hub_workflow.py`](../../core/online/hub_workflow.py) · [`reservations.py`](../../core/online/reservations.py) | Ca một hub, các chặng lấy/giao/về sạc và đặt chỗ |
| [`core/online/campus.py`](../../core/online/campus.py) · [`web/assets/campus/`](../../web/assets/campus/) | Graph Campus, bãi, giới hạn hình học và dữ liệu hiển thị |
| [`web/`](../../web/README.md) | Kết nối backend, bản đồ Cesium, Missions và System |

Telemetry gồm `run_id`, `uav_id`, `time_s`, `x`, `y`, `z`, `status`. `time_s` là giây mô phỏng. Tọa độ là mét trong hệ ENU cục bộ. Pin, tải và tốc độ nằm trong trạng thái phương tiện. [Hợp đồng theo phiên bản](../../schemas/README.md)

## Các chế độ

| Chế độ | Mục đích |
| --- | --- |
| **Live Map / Missions / System** | Vận hành ca một hub trên Campus, nhận đơn tự động và giám sát đội bay. [Hướng dẫn sử dụng](../../HOW_TO_RUN.md) |
| **Campus 3D** | Khảo sát các khu vực, bãi đỗ và thử tuyến minh họa trên graph Campus. [Dữ liệu không phận](../data/CAMPUS_AIRSPACE.md) |
| **Simulation Lab / System archive** | Tạo phiên đối chứng hoặc xem replay. Lab hỗ trợ các phương án heuristic và checkpoint học theo kịch bản, bao gồm Campus Graph-MAPPO. [Nghiên cứu Campus](../online/CAMPUS_LEARNING.md) |

Kích thước, cao độ và vùng cấm là quy ước của mô hình. Thực nghiệm và chỉ số khoảng cách áp dụng trong môi trường mô phỏng.

## Baseline v1/v2

CLI hồi quy nhận kịch bản JSON, chạy Dijkstra trên các đoạn đã loại vật cản, giãn lịch theo ưu tiên và tính khoảng cách liên tục. Kết quả gồm `run.json` và `telemetry.csv` dưới `runs/<run_id>/`. Phiên chạy mới cần mã riêng. Dùng các package trong [core](../../core/README.md#cấu-trúc-baseline-v1v2) để đọc luồng thuật toán.

```sh
python -m core --scenario scenarios/examples/small-campus.json --run-id baseline-001
```

Đọc [quy tắc v0.1](../domain/COORDINATION_RULES.md), [hợp đồng v1](../data/CONTRACTS.md) hoặc [schema v2](../data/SCHEMA_V2.md) khi làm việc với replay hoặc dữ liệu cũ.
