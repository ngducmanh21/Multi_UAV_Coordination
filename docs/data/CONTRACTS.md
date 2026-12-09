# Hợp đồng dữ liệu v1.0

Tài liệu này mô tả dữ liệu v1 cho tương thích và hồi quy. Baseline xuất run v2. Ca điều phối và Simulation Lab dùng v3. Bảy cột telemetry được giữ qua các [phiên bản schema](../../schemas/README.md).

## Telemetry CSV / JSON

Mỗi dòng: một UAV, một thời điểm mô phỏng. Khóa duy nhất `(run_id, uav_id, time_s)`.

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| run_id | string | ID thí nghiệm, chữ ASCII/số/gạch ngang/gạch dưới |
| uav_id | string | UAV duy nhất trong scenario |
| time_s | number >= 0 | Giây kể từ đầu run, không phải thời gian gửi qua mạng |
| x, y, z | number hữu hạn | ENU mét so với origin |
| status | enum | waiting, pickup, flying, delivery, completed |

CSV UTF-8, dấu phẩy, dòng đầu tên cột. Chu kỳ mặc định 1 giây, thêm thời điểm chuyển trạng thái chính xác nên không luôn cách đều. Tọa độ giữ số thực. Completed chỉ tại điểm cuối; sau đó UAV không còn hiện diện trong mô phỏng.

`schemas/telemetry/telemetry.schema.json` mô tả từng dòng. Validation khóa duy nhất/thứ tự thời gian là quy tắc liên dòng, không thể chỉ dùng schema từng dòng.

## Scenario và run

Scenario có schema_version, coordinate_frame, origin, nodes, edges, obstacles, rules, missions. `core/validation/scenario.py` kiểm tra thêm tham chiếu và khoảng giá trị. Các node là điểm hành lang; start/goal của mỗi nhiệm vụ phải khác nhau. Hộp obstacle có min < max trên cả ba trục.

Run lưu bản sao scenario, plans (t0,t1,a,b,status), telemetry, metrics để tái lập. `minimum_separation_m` là cực tiểu liên tục giữa các cặp UAV hiện diện; một UAV thì null. `duration_s` là makespan; `total_delay_s` là tổng thời gian trì hoãn trước lấy hàng.

## Địa lý

Origin viewer: [longitude_deg, latitude_deg, ellipsoid_height_m] WGS84. Local ENU được chuyển sang ECEF qua Cesium. Demo dùng neo minh họa và z tương đối. Dữ liệu UTC VN-2000/Hòn Dấu phải chuyển CRS và xử lý datum cao độ rõ ràng trước khi tích hợp; tuyệt đối không gắn trực tiếp z Hòn Dấu vào ellipsoid WGS84.
