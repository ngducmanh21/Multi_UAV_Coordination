# Đề xuất và hợp đồng dữ liệu mô phỏng UAV v2.0

Tài liệu này đã được hiện thực bằng các JSON Schema trong `schemas/v2/`, bộ xuất Python và bộ đọc frontend. Đây là mô hình dữ liệu logic trao đổi qua JSON/CSV, chưa phải thiết kế cơ sở dữ liệu SQL. Không có UAV thật hoặc kênh truyền telemetry qua mạng trong phạm vi hiện tại.

## 1. Phạm vi và mục đích

Giữ nguyên bảng thầy cung cấp: `run_id, uav_id, time_s, x, y, z, status`. Mỗi dòng mô tả một UAV ở đâu, tại thời điểm mô phỏng nào, đang làm gì. Bảng này là **đầu ra**. Đầu vào cho việc nghiên cứu lập lịch gồm môi trường, nhiệm vụ được gán sẵn, thời gian phục vụ, thời điểm phát hành nhiệm vụ, hạn hoàn thành và ràng buộc khoảng cách.

Luồng xử lý: scenario → lập đường/lập lịch → plans → mô phỏng → telemetry/events/metrics → bản đồ và System Monitor. Baseline ưu tiên và trì hoãn hiện có được giữ lại để kiểm tra hợp đồng; việc có schema chưa chứng minh baseline là phương pháp tối ưu hoặc phương pháp cuối cùng của đề tài.

## 2. Các thực thể và liên kết

| Thực thể | Khóa | Liên kết |
|---|---|---|
| Scenario | scenario_id | Nhiều nhiệm vụ, node, hành lang, vật cản |
| Mission | mission_id trong scenario | Một UAV được gán sẵn; hai node lấy/giao |
| Run | run_id | Một bản sao scenario; thông tin phương pháp và kết quả |
| Plan | (run_id, plan_id) | Một mission và một UAV |
| Segment | (run_id, plan_id, segment_id) | Một khoảng hoạt động trong plan |
| Telemetry | (run_id, uav_id, time_s) | Vị trí/trạng thái theo plan |
| Event | (run_id, event_id) | Có thể gắn với UAV/mission hoặc toàn run |

Một UAV chỉ nhận một nhiệm vụ trong mỗi scenario của phiên bản này. Bài toán tự phân công đơn cho UAV, nhiều nhiệm vụ nối tiếp, quay về trạm và sạc pin chưa được triển khai.

## 3. Dictionary: đầu vào scenario

| Trường | Kiểu / đơn vị | Ý nghĩa |
|---|---|---|
| schema_version | string = 2.0 | Phiên bản hợp đồng |
| scenario_id, name | string | Mã và tên kịch bản |
| coordinate_frame | ENU | Hệ tọa độ cục bộ |
| origin.lon_lat_height | [độ, độ, mét] | Kinh độ, vĩ độ, cao ellipsoid WGS84 |
| origin.height_reference | string | Mô tả mốc cao độ |
| nodes | map ID → [x,y,z] | Tọa độ node, mét |
| node_metadata | map ID → {name,kind} | Tên hiển thị; loại pickup/delivery/junction/hub; có thể rỗng |
| edges | mảng [node_a,node_b] | Hành lang hai chiều |
| obstacles | mảng {id,min,max} | Hộp vật cản ENU |
| rules.separation_m | number > 0, m | Khoảng cách tâm UAV yêu cầu |
| rules.obstacle_clearance_m | number > 0, m | Đệm vật cản theo từng trục |
| rules.max_delay_s | integer 0..3600, s | Ngân sách chờ thêm sau release |
| rules.pickup_s, delivery_s | number > 0, s | Giá trị phục vụ mặc định khi chuyển dữ liệu v1 |
| rules.sample_step_s | number > 0, s | Bước lấy mẫu định kỳ |
| missions | mảng Mission | Danh sách nhiệm vụ |

Trong v2, thời gian phục vụ ở mission là giá trị có hiệu lực. Các giá trị mặc định trong rules được giữ để chuyển đổi v1, không ghi đè mission v2.

### Mission

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| mission_id, uav_id | string | ID nhiệm vụ và UAV, duy nhất trong scenario |
| start_node_id, goal_node_id | string | Tham chiếu hai node khác nhau |
| speed_mps | number > 0 | Tốc độ bay giả định, m/s |
| priority | number | Số lớn được xét trước trong baseline |
| release_time_s | number ≥ 0 | Sớm nhất được bắt đầu lấy hàng |
| deadline_s | number ≥ release hoặc null | Hạn hoàn thành giao hàng; null nghĩa là không ràng buộc |
| pickup_duration_s, delivery_duration_s | number > 0 | Thời gian phục vụ riêng của nhiệm vụ |

UAV vẫn hiện diện tại node bắt đầu từ t=0, kể cả khi chưa đến release. Release là thời điểm được phép bắt đầu phục vụ, không phải thời điểm UAV xuất hiện. Khi completed, UAV rời miền kiểm tra xung đột. Không suy ra an toàn cất/hạ cánh hay bãi đỗ từ mô hình này.

## 4. Dictionary: kết quả run và plan

Run chứa `schema_version`, `run_id`, `scenario_id`, `data_source`, `run_status`, `failure_reason`, bản sao `scenario`, cấu hình `scheduler`, các `plans`, `telemetry`, `events` và `metrics`.

- `data_source`: `simulation` hoặc `illustrative_demo`. Demo không được công bố đánh giá an toàn đã đạt.
- `run_status`: `success`, `infeasible`, `failed`. `infeasible` trong baseline có nghĩa **phương pháp này không tìm được lịch trong giới hạn đã đặt**, không phải chứng minh mọi lịch đều bất khả thi.
- `failure_reason`: null khi thành công; chuỗi mô tả khi thất bại. Run thất bại không chứa plans/telemetry thành công giả.
- `scheduler`: name, version và parameters gồm delay_step_s, max_delay_s. Tên baseline là `priority-delay-baseline`; demo là `illustrative-fixture`.

| Plan field | Ý nghĩa |
|---|---|
| plan_id, run_id, mission_id, uav_id | Định danh và tham chiếu |
| route_node_ids | Node đi qua theo thứ tự, các cặp liên tiếp phải có cạnh |
| pickup_start_s | release_time_s + delay_s |
| departure_time_s | Thời điểm bắt đầu đoạn flying đầu tiên |
| completion_time_s | Kết thúc đoạn cuối |
| delay_s | Chờ thêm do lịch; không bao gồm khoảng trước release hoặc thời gian lấy hàng |
| delay_reason | separation_constraint khi baseline phải trì hoãn; null nếu không trì hoãn; demo ghi rõ illustrative_departure_delay |
| segments | Các object đoạn hoạt động, liên tục theo thời gian và vị trí |

Segment gồm `segment_id`, `start_time_s`, `end_time_s`, `start_position`, `end_position`, `status`. Khoảng hoạt động là [start,end), độ dài dương. Trạng thái đoạn là waiting/pickup/flying/delivery; completed là mẫu kết thúc, không phải đoạn có thời lượng bằng 0.

## 5. Bảng telemetry: bảy cột gốc được giữ nguyên

| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| run_id | string | Mã lượt chạy |
| uav_id | string | UAV trong lượt chạy |
| time_s | number ≥ 0 | Giây kể từ đầu mô phỏng, không phải thời gian truyền mạng |
| x, y, z | number hữu hạn | ENU mét; x Đông, y Bắc, z lên |
| status | enum | waiting, pickup, flying, delivery, completed |

Không thêm cột pin/GPS/sóng giả vào bảng này. Tốc độ trên frontend là độ dịch chuyển giữa hai mẫu chia cho thời gian; ở góc cua hoặc lúc đổi trạng thái có thể khác tốc độ danh định. z là cao độ tương đối so với origin, không phải khoảng cách tới mặt đất.

Lấy mẫu định kỳ và thêm chính xác các mốc chuyển trạng thái, kể cả completion lẻ giây. Mỗi UAV chỉ có một dòng completed tại cuối plan, không tiếp tục xuất mẫu sau completed. Frontend có thể giữ vị trí cuối để xem lại, nhưng không được tính đó là UAV còn chiếm không gian trong mô phỏng. Khóa ghép phải duy nhất; thời gian mỗi UAV tăng nghiêm ngặt. CSV UTF-8 có header ngay cả khi run thất bại và không có dòng dữ liệu.

## 6. Sự kiện và đánh giá

Event gồm event_id, run_id, time_s, uav_id, mission_id, severity, event_type, message, source. UAV/mission có thể null. Severity là info/warning/error. Nguồn là scheduler/simulator/validator/derived. Các loại sự kiện được dành sẵn: state_changed, departure_delayed, scheduling_failed, validation_failed, conflict_detected. Hiện bộ xuất phát sinh chuyển trạng thái, quyết định trì hoãn và lỗi lập lịch; không bịa các sự kiện xung đột mà solver chưa ghi lại.

Metrics gồm duration_s (makespan), total_delay_s, completed_missions, minimum_separation_m và hai nhóm đánh giá:

- separation: status, required_m, minimum_m. Cực tiểu được tính trên các đoạn chuyển động liên tục, không kết luận an toàn chỉ từ mẫu telemetry.
- obstacles: status, violation_count. Baseline thành công sử dụng đường đã kiểm tra vật cản; demo và run không có lịch ghi chưa đánh giá.

Status đánh giá: passed/failed/not_evaluated/not_applicable. Một UAV: separation không áp dụng. Chưa đo: null, không điền 0. Chỉ kiểm tra khoảng cách/vật cản của mô hình hình học; không phải chứng nhận an toàn UAV thật.

## 7. Các kiểm tra và trách nhiệm

JSON Schema Draft 2020-12 trong `schemas/v2/` kiểm tra kiểu, enum, trường bắt buộc và trường lạ bằng Ajv ở bộ test/CI. `web/data/validateContract.js` kiểm tra liên dòng: tham chiếu, duy nhất, liên tục, trạng thái/vị trí khớp plan, deadline, tổng hợp metrics và nguồn demo. Frontend chạy kiểm tra liên dòng khi đọc v2. Python kiểm tra các ràng buộc đầu vào và sinh output từ cấu trúc chuẩn; Python không nhúng trình JSON Schema đầy đủ. CI kiểm tra output Python bằng cùng bộ JSON Schema và kiểm tra liên dòng.

## 8. Chuyển đổi và ví dụ

- Các schema v1 ở `schemas/scenario/` và `schemas/telemetry/` được giữ nguyên.
- Python nhận scenario v1 hoặc v2, xuất run v2. Với v1: sinh mission_id theo thứ tự, release=0, deadline=null và lấy thời gian phục vụ từ rules.
- Frontend đọc run v1 chưa có version, v1.0 hoặc v2.0. Dữ liệu cũ thiếu run_id ở từng mẫu nhận ID của run; transit được đổi thành flying trong bản view, không sửa file đầu vào.
- V2 dùng segment object; adapter tạo segment tuple riêng cho các lớp Cesium cũ. File xuất vẫn là v2.
- Không đổi đường hoặc tối ưu phương pháp mới trong lần nâng hợp đồng này.

Ví dụ đầu vào: `scenarios/examples/small-campus-v2.json`. Ví dụ kết quả: `tests/fixtures/run-v2.json` và `tests/fixtures/run-v2-infeasible.json`.

```sh
python -m core --scenario scenarios/examples/small-campus-v2.json --run-id experiment-001
python -m unittest discover -s tests
npm run test:contracts
npm run build
```

Để lựa chọn phương pháp lập lịch tiếp theo, nhóm cần chốt mục tiêu tối ưu (tổng chờ, makespan hay hạn giao), quyền đổi tuyến và cách so sánh trên cùng một tập scenario. Hợp đồng này hỗ trợ ghi nhận dữ liệu đó; chưa bổ sung hệ thống phân công đơn, pin hoặc phần cứng thật.
