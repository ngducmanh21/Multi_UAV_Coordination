# Cấu trúc core

## Core online

Ca điều phối dùng `online/hub_workflow.py`, graph Campus và bộ đặt chỗ. Simulation Lab dùng `online/environment.py` cùng các module phân công, policy và huấn luyện. Xem [kiến trúc](../docs/architecture/OVERVIEW.md) để lần từ API tới core.

## Cấu trúc baseline v1/v2

Các package được tách theo trách nhiệm thực tế; không tạo folder rỗng cho tính năng chưa triển khai. `python3 -m core` vẫn là entry point từ repo root.

| Package | Chức năng | Không đặt ở đây |
|---|---|---|
| `application` | Tham số CLI, đọc scenario, gọi pipeline, lưu run JSON | Thuật toán tìm đường / hình học |
| `validation` | Hợp lệ của scenario, ID, tọa độ, tham chiếu, tham số | Quyết định lịch bay |
| `geometry` | Phép toán không gian, giao/chạm vật cản | Đọc file IFC hoặc trạng thái UAV |
| `planning` | Chọn tuyến theo mạng hành lang và vật cản | Thời gian xuất phát đa UAV |
| `coordination` | Lập lịch nhiều UAV, kiểm tra separation | Render hoặc ghi CSV |
| `simulation` | Quỹ đạo một UAV, vị trí trên đoạn theo thời gian | Chính sách ưu tiên nhiều UAV |
| `telemetry` | Lấy mẫu quỹ đạo, cấu trúc dòng, xuất CSV | Sửa tuyến hoặc lịch |
| `evaluation` | Tính metric từ plans/telemetry | Thay đổi dữ liệu đầu vào |

## Hướng phụ thuộc

```text
application → validation, coordination, telemetry, evaluation
coordination.scheduler → planning.routes, simulation.trajectory, coordination.separation
planning.routes → geometry.obstacles
coordination.separation → simulation.trajectory
telemetry.sampling → simulation.trajectory
evaluation.metrics → coordination.separation
```

`geometry` và `simulation` không import `application` hoặc `coordination`. Không tạo vòng import. Baseline trao đổi với frontend qua run JSON.

## Import mẫu

```python
from core.validation.scenario import validate
from core.coordination.scheduler import simulate
from core.telemetry.sampling import telemetry
from core.evaluation.metrics import summarize

validate(scene)  # scene là dict đọc từ scenario JSON
plans = simulate(scene)
rows = telemetry(plans, run_id="example", step=1)
metrics = summarize(plans, rows)
```

## Thêm chức năng ở đâu?

- Thuật toán A*: thêm `planning/astar.py`, thống nhất đầu ra route với `routes.py`.
- Chính sách điều phối khác: thêm module trong `coordination/`, giữ định dạng plans.
- Chỉ số mới: thêm trong `evaluation/`, không nhét vào CLI.
- Định dạng telemetry mới: thêm exporter trong `telemetry/`.
- Primitive va chạm mới: thêm trong `geometry/`, có test biên và trường hợp giao nhau.
- Import IFC/LAS hoặc PX4: chỉ tạo adapter khi triển khai thật; tách IO/SDK khỏi các package tính toán.

Không dùng một file `utils.py` chung để gom những chức năng không liên quan. Với thay đổi hợp đồng dữ liệu, cập nhật schema, tài liệu và test cùng lúc.

## Di chuyển từ cấu trúc phẳng

| Cũ | Mới |
|---|---|
| `core.planner.intersects` | `core.geometry.obstacles.intersects` |
| `core.planner.shortest_path` | `core.planning.routes.shortest_path` |
| `core.simulation.position/trajectory` | `core.simulation.trajectory.position/trajectory` |
| `core.simulation.separation` | `core.coordination.separation.separation` |
| `core.simulation.simulate` | `core.coordination.scheduler.simulate` |
| `core.simulation.telemetry` | `core.telemetry.sampling.telemetry` |
| `core.validation.validate` | `core.validation.scenario.validate` |

Các import cũ không còn được giữ; CLI, schema và định dạng kết quả không đổi. Tests trong repo đã cập nhật import mới.
