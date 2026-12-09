# Trạng thái bàn giao

Cập nhật 2026-12-10. Kiểm tra nhánh, thay đổi local và health trước khi
tiếp tục một phiên.

## Trạng thái hiện tại

- **Vận hành.** Ca mới dùng Greedy một kiện, một hub và bốn ô sạc. Tạo đơn
  hoặc nhập Excel từ Missions. Hệ thống tự điều phối, xác nhận giao và đưa
  UAV về hub khi rảnh. [Hướng dẫn chạy](../../HOW_TO_RUN.md)
- **Giám sát.** Live Map có nhật ký gần nhất và cảnh báo khoảng cách, giữ
  ca, đổi tuyến. System có bộ lọc nhật ký, telemetry từng UAV và điều khiển
  sự cố. Camera dùng cùng giới hạn Campus và zoom theo vị trí con trỏ.
- **Phạm vi chạy.** Backend PostgreSQL được chuẩn bị cho local. Bản native
  Windows tự kết nối Live Map/System qua loopback. Docker, backend từ xa
  và Simulation Lab dùng token. Vercel phục vụ frontend. Chưa chạy backend
  public hoặc huấn luyện NVIDIA trên hạ tầng thật.
- **Mốc nghiệm thu Live Map.** Đã đạt 30 test JavaScript, 73 test Python
  với PostgreSQL kiểm thử và build tại mốc bổ sung cảnh báo trên Home.
  Bộ Excel đã thử các lô 30/50 đơn, tự đổi tuyến và giữ ca khi khóa lối
  duy nhất. [Các ca và kết quả](../../scenarios/excel/README.md)

README là điểm vào. [Mục lục](../README.md) dẫn tới tài liệu vận hành,
kỹ thuật và nghiên cứu. [Lịch sử kỹ thuật](HISTORY.md) giữ bằng chứng
trước khi rút gọn bàn giao. Lần chỉnh tài liệu này kiểm tra lại nội dung,
liên kết tương đối và Git diff.
