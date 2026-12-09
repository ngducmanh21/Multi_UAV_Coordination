# Ca diễn tập Excel cho hub chung

Mỗi file có trang `Orders` để nạp trực tiếp vào **Missions → Nhập Excel**.
Mở một ca trống đang chạy, chọn file rồi bấm **Kiểm tra file → Nhập đơn**. Cột
`pickup_code` là điểm hẹn lấy kiện. Cột `pad_code` là điểm giao. Kiện giả lập
đã có sẵn tại điểm lấy. Mã kiện và số lượng mô tả kiện của từng đơn.

Hệ thống tự kiểm tra và điều phối sau khi nhận lô. Nếu đang tạm dừng,
hàng đợi được xử lý khi bấm **Tiếp tục**. Xem biên nhận mô phỏng trong
**Missions**, xem telemetry, cảnh báo và nhật ký của từng UAV trong
**System → Đội UAV**.
[Cách chạy ứng dụng](../../HOW_TO_RUN.md)

## 01 — Ưu tiên khi tranh lượt và hết hạn

[Tải file Excel](01-priority-deadline.xlsx)

- Theo dõi bốn chuyến được lập tự động sau khi nhập. Các đơn khẩn và
  quan trọng được xét trước `P1-EXPIRES-NORMAL` dù đơn thường có hạn
  sớm hơn. `P1-URGENT-MED` giao từ Trung tâm y tế đến Tòa A.
- Chạy tới giây mô phỏng 120 để thấy `P1-EXPIRES-NORMAL` quá hạn trong
  hàng đợi. `P1-IMPORTANT-DOC` lấy một kiện khác tại Tòa A rồi giao đến
  Tòa C.

## 02 — Bốn đơn tới cùng bãi A1 và đổi tuyến

[Tải file Excel](02-shared-pad-closure.xlsx)

- Bốn đơn từ các điểm khác nhau cùng tới bãi A1. Chuyến đi Nhà thi đấu
  chạy song song. Đợt đầu có bốn đơn được phân công, hai đơn xếp hàng.
  Xem cảnh báo chờ đặt chỗ và lọc **Nhật ký** theo mã `R2-MED-A1`.
- Để thử sự cố, xem tuyến hiện tại và chọn một đoạn còn phía trước trong
  **System → Sự cố mô phỏng → Đóng đoạn hành lang**. Kiểm tra sự kiện
  cập nhật tuyến và các UAV liên quan. Nếu ca bị giữ vì mất tuyến, xử lý
  sự cố để ca tự chạy tiếp.
- Theo dõi lượt phân công tiếp theo. `R2-SECOND-WAVE` lấy kiện **tại A1**
  rồi giao đến Tòa B. So khớp các mốc lấy kiện, giao và biên nhận trong
  **Missions** và **Nhật ký**.

## 03 — Đổi UAV do bảo trì, pin thấp và sự cố kép

[Tải file Excel](03-fleet-holds-receipts.xlsx)

- Trước khi nhập lô, đưa UAV-01 vào bảo trì và mô phỏng **Pin thấp tại
  bãi** cho UAV-03. Đơn `F3-URGENT-HUB` để trống `pickup_code`, nên lấy
  tại `P-HUB`. Xem hệ thống phân công từ các UAV còn khả dụng.
- Khi UAV chở đơn khẩn đã rời hub, tạo **Mất kết nối UAV** cho chiếc đó
  rồi thêm **Thời tiết bất lợi**. Xử lý mất kết nối trước và kiểm tra
  ca vẫn bị giữ bởi thời tiết.
- Xử lý thời tiết, chọn **Cho phép sạc** cho UAV bị pin thấp và kết thúc
  bảo trì. Ca tự chạy tiếp khi hết sự cố giữ ca. Pin chỉ tăng khi UAV
  đang đỗ đúng ô sạc tại hub. Kiểm tra phân công các đơn còn lại và biên
  nhận được tạo khi kiện được đặt đúng bãi giao.

## 04 — Lô nhập có lỗi

[Tải file Excel](04-invalid-batch.xlsx)

Dòng 2 hợp lệ. Các dòng 3–9 thử trùng mã khác chữ hoa/thường, quá tải, quá
khổ, hạn không khả thi, sai điểm lấy, sai điểm giao và điểm lấy trùng
điểm giao. Khi bấm **Kiểm tra file**, cả lô phải đứng ở bước xem trước,
hiển thị bảy lỗi theo dòng và để hàng đợi trống.

## Kết quả chạy điều phối tự động

| Ca | Kết quả | Bước vi phạm khoảng cách |
| --- | --- | ---: |
| 01 | 4 biên nhận tự động, 1 đơn quá hạn ở giây 120 | 0 |
| 02 | 6 biên nhận tự động, 5 lượt mở cảnh báo | 0 |
| 03 | 4 biên nhận tự động, 1 lượt mở cảnh báo | 0 |
| 04 | 7 lỗi từ dòng 3 đến dòng 9, 0 đơn vào ca | — |

Kết quả trên ghi nhận khi chạy các lô hợp lệ qua core theo lịch tự động,
không thêm sự cố thủ công. Có thể dùng các bước diễn tập riêng để kiểm tra
phản ứng khi điều kiện thay đổi giữa chuyến.
