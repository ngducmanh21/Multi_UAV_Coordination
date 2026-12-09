# Multi UAV Coordination

Ứng dụng mô phỏng điều phối giao hàng đa UAV trên Campus UTC. Người vận hành tạo đơn hoặc nhập Excel. Hệ thống tự xếp ưu tiên, phân công UAV, đặt chỗ hành lang và xác nhận giao hàng. Vị trí, pin, sự cố và biên nhận đều do mô phỏng sinh ra.

## Bắt đầu

| Bạn muốn | Đọc ở đây |
| --- | --- |
| Cài đặt và mở ca điều phối đầu tiên | [Hướng dẫn chạy](HOW_TO_RUN.md) |
| Thử đơn thuốc khẩn, tranh bãi P-A1, đóng hành lang hoặc tải dồn 50 đơn | [Bộ diễn tập Excel](scenarios/excel/README.md) |
| Hiểu luồng xử lý từ đơn hàng đến bản đồ 3D | [Kiến trúc](docs/architecture/OVERVIEW.md) |
| Tìm schema, dữ liệu Campus, hướng dẫn triển khai hoặc kết quả nghiên cứu | [Mục lục tài liệu](docs/README.md) |
| Tiếp tục phát triển trong repo | [Quy ước đóng góp](CONTRIBUTING.md) · [Hướng dẫn cho phiên mới](AGENTS.md) |

## Một ca điều phối

- **Missions** nhận đơn thủ công hoặc theo lô Excel. Kiện giả lập có sẵn tại điểm lấy. Ca chạy với một hub, bốn UAV và các bãi lấy/giao cố định. Đơn chưa có phương án an toàn nằm trong hàng đợi để xét lại.
- **Live Map** hiển thị vị trí, tuyến, nhật ký gần nhất, cảnh báo khoảng cách và lần đổi tuyến.
- **System** theo dõi từng UAV, pin, telemetry, sự cố và KPI. Tại đây có thể tạm dừng, tiếp tục ca và xuất báo cáo. UAV tự về hub khi rảnh và chỉ sạc tại ô được giao.

Bản chạy local phục vụ Live Map và System cùng backend PostgreSQL. Bản Vercel phục vụ frontend, cần backend HTTPS để vận hành một ca. [Mở frontend trên Vercel](https://uav-delivery-utc.vercel.app/)

## Mã nguồn

| Thư mục | Trách nhiệm |
| --- | --- |
| [`backend/`](backend/) | FastAPI, nhận đơn, quản lý ca và lưu PostgreSQL |
| [`core/`](core/README.md) | Mô phỏng, phân công, đặt chỗ và công cụ nghiên cứu policy |
| [`web/`](web/README.md) | Live Map, Missions, System, Campus 3D và Simulation Lab |
| [`schemas/`](schemas/README.md) | Hợp đồng scenario, run và telemetry theo phiên bản |
| [`tests/`](tests/README.md) · [`scripts/`](scripts/README.md) | Kiểm thử, công cụ build và tiện ích thực nghiệm |

Repo chưa chọn giấy phép phát hành cho mã nguồn của nhóm. Các phụ thuộc có giấy phép riêng.
