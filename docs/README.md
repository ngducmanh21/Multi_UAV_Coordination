# Tài liệu Multi UAV Coordination

## Vận hành và diễn tập

| Tài liệu | Nội dung |
| --- | --- |
| [Hướng dẫn chạy](../HOW_TO_RUN.md) | Cài local, mở ca, tạo đơn, theo dõi cảnh báo, xử lý sự cố và xuất báo cáo |
| [Bộ ca Excel](../scenarios/excel/README.md) | Workbook, bước diễn tập và kết quả đối chứng khi tranh bãi hoặc đóng hành lang |
| [Triển khai và lưu trữ](online/IMPLEMENTATION.md) | Giới hạn ca, API, PostgreSQL, backup/restore, Docker và HTTPS |

## Kiến trúc và dữ liệu

| Tài liệu | Nội dung |
| --- | --- |
| [Tổng quan kiến trúc](architecture/OVERVIEW.md) | Luồng nhận đơn → phân công → đặt chỗ → cập nhật giao diện và ranh giới giữa các chế độ |
| [Campus và mạng hành lang](data/CAMPUS_AIRSPACE.md) | Bãi đỗ, tầng cao, vật cản, vùng cấm và kiểm tra hình học |
| [Nguồn mô hình 3D](data/CAMPUS_3D.md) · [Tích hợp Campus với core](online/CAMPUS_INTEGRATION.md) | Nguồn GLB, xuất graph và dữ liệu dùng chung |
| [Phiên bản schema](../schemas/README.md) · [Schema đề xuất v2](data/SCHEMA_V2.md) | Telemetry bảy cột, quy ước tọa độ và các phiên bản run |

## Nghiên cứu và nghiệm thu

| Tài liệu | Nội dung |
| --- | --- |
| [Engine corridor-4](online/CORE_V4.md) · [Triển khai và huấn luyện](online/IMPLEMENTATION.md#marl-và-training) | Thiết kế engine, checkpoint, cách chạy trên CPU và NVIDIA |
| [Huấn luyện Campus](online/CAMPUS_LEARNING.md) · [Kết quả](online/CAMPUS_LEARNING_RESULTS.md) · [Độ ổn định](online/CAMPUS_STABILITY.md) | Thiết lập policy theo graph Campus, đối chứng heuristic và xử lý bế tắc |
| [Đối chiếu đề xuất](online/ACCEPTANCE.md) · [Kết quả nghiệm thu](online/ACCEPTANCE_RESULTS.md) | Phạm vi đã kiểm tra và giới hạn của thực nghiệm |
| [Đánh giá chất lượng policy](online/QUALITY_TRAINING.md) · [Smoke benchmark](online/SMOKE_BENCHMARK.md) | Các lượt thử, ngân sách và điều kiện đánh giá |
| [Baseline v1/v2](architecture/OVERVIEW.md#baseline-v1v2) · [Hợp đồng v1](data/CONTRACTS.md) · [Quy tắc v0.1](domain/COORDINATION_RULES.md) | CLI, replay và quy tắc phục vụ hồi quy |

## Đóng góp và bàn giao

- [Báo cáo kỹ thuật tổng hợp](project/REPORT.md) ([bản Word A4](project/REPORT_Multi_UAV_Coordination.docx)) tổng kết bài toán, sơ đồ khối phương pháp, kết quả và hướng phát triển.
- [Quy trình đóng góp](../CONTRIBUTING.md) và [stack kỹ thuật](development/TECH_STACK.md).
- [Hướng dẫn phiên mới](../AGENTS.md), [quy tắc project](project/RULES.md) và [trạng thái bàn giao](project/SESSION_STATE.md).
- [Lịch sử kỹ thuật](project/HISTORY.md) lưu các mốc triển khai, số đo và kiểm thử theo từng phiên bản.
