# Hợp đồng dữ liệu

Telemetry giữ nguyên bảy cột qua các phiên bản. Dữ liệu bổ sung được lưu riêng theo loại record, ví dụ đơn hàng, trạng thái phương tiện, kế hoạch và sự kiện.

| Phiên bản | Sử dụng | Nguồn |
| --- | --- | --- |
| **v3.0** | Ca điều phối và phiên Simulation Lab, có `vehicle_state` cho dữ liệu pin, tải và chuyển động | [Schema kết quả v3](v3/run.schema.json) · [API và lưu trữ](../docs/online/IMPLEMENTATION.md#api-và-contract) |
| **v2.0** | Hợp đồng đề xuất cho baseline và replay, gồm scenario, mission, plan, telemetry, event và metrics | [Từ điển và chuyển đổi](../docs/data/SCHEMA_V2.md) · [Schema v2](v2/) |
| **v1.0** | Đầu vào baseline cũ, dùng cho tương thích và hồi quy | [Quy ước v1 và hệ tọa độ](../docs/data/CONTRACTS.md) |

V2 sử dụng JSON Schema Draft 2020-12. Các quy tắc liên dòng như khóa telemetry duy nhất, thứ tự thời gian và quan hệ ID cần thêm validator. Khi sửa hợp đồng, cập nhật schema, core, fixture, frontend và kiểm thử liên quan. Thay đổi không tương thích cần tăng phiên bản và mô tả cách chuyển đổi.

Chạy `node scripts/generate-contracts.mjs` để tái tạo bộ schema v2 và `npm run test:contracts` để kiểm tra hợp đồng trên frontend.
