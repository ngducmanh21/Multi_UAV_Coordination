# Tests

Mỗi folder theo một trách nhiệm, có `__init__.py` để unittest discover đi xuống thư mục con:

- `geometry/`: chạm biên vật cản.
- `planning/`: không có đường khi hành lang bị chặn.
- `coordination/`: xung đột giữa các mẫu, UAV chờ, lịch xác định, hết ngân sách delay.
- `validation/`: từ chối NaN.
- `telemetry/`: trạng thái và khóa dòng duy nhất.

Chạy toàn bộ từ repo root: `python3 -m unittest discover -s tests`.
Chạy một mảng: `python3 -m unittest tests.coordination.test_coordination`.

Hiện có 8 test logic, không khẳng định coverage đầy đủ. Smoke test CLI/artifact nằm trong workflow CI; kiểm tra WebGL vẫn thủ công. Thêm test bên cạnh module tương ứng khi phát triển, ưu tiên biên và trường hợp thất bại.
