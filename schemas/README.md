# Schemas

Hợp đồng mới: **v2.0**, xem [tài liệu tiếng Việt](../docs/data/SCHEMA_V2.md). Các schema trong `v2/` gồm scenario, mission, segment, plan, telemetry, event, metrics và run. Chạy `node scripts/generate-contracts.mjs` để tái tạo schema từ định nghĩa có kiểm soát; chạy `npm run test:contracts` để kiểm tra schema và quan hệ liên dòng. Các file phía dưới là hợp đồng v1 được giữ để tham khảo và chuyển đổi.

- `scenario/scenario.schema.json`: cấu hình đầu vào, graph, vật cản, quy tắc và mission.
- `telemetry/telemetry.schema.json`: một dòng vị trí/trạng thái.

Dùng JSON Schema Draft 2020-12. Đây là hợp đồng cho nhóm; runtime Python chưa gọi JSON Schema validator đầy đủ. Các điều kiện như ID tham chiếu hợp lệ, min < max, tọa độ hữu hạn và khóa duy nhất theo thời gian cần logic bổ sung.

Khi thay đổi hợp đồng: cập nhật schema, core validation, fixture, consumer web, test và tài liệu cùng nhau. Đổi không tương thích cần tăng schema_version và hướng dẫn migration. V2 đã có schema cho toàn bộ run JSON.
