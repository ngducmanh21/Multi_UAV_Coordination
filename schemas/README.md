# Schemas

- `scenario/scenario.schema.json`: cấu hình đầu vào, graph, vật cản, quy tắc và mission.
- `telemetry/telemetry.schema.json`: một dòng vị trí/trạng thái.

Dùng JSON Schema Draft 2020-12. Đây là hợp đồng cho nhóm; runtime Python chưa gọi JSON Schema validator đầy đủ. Các điều kiện như ID tham chiếu hợp lệ, min < max, tọa độ hữu hạn và khóa duy nhất theo thời gian cần logic bổ sung.

Khi thay đổi hợp đồng: cập nhật schema, core validation, fixture, consumer web, test và docs/data/CONTRACTS.md cùng nhau. Đổi không tương thích cần tăng schema_version và hướng dẫn migration. Chưa có schema cho toàn bộ run JSON; mục này vẫn nằm trong lộ trình.
