# Ca diễn tập Excel cho hub chung

Mỗi file có trang `Orders` để nạp trực tiếp vào **Missions → Nhập Excel**.
Mở một ca trống, chọn file rồi bấm **Kiểm tra file → Nhập đơn**. Cột
`pickup_code` là điểm hẹn lấy kiện. Cột `pad_code` là điểm giao. Kiện giả lập
đã có sẵn tại điểm lấy. Mã kiện và số lượng mô tả kiện của từng đơn.

Để hai chuyến bắt đầu cùng mốc mô phỏng khi diễn tập, có thể **Tạm dừng** ca,
duyệt cả hai đơn rồi chọn **Tiếp tục**. Khi một đơn chờ xác nhận, ghi biên
nhận trong **Missions**. **System** hiển thị sự cố, pin và các ô sạc tại hub.
[Cách chạy ứng dụng](../../HOW_TO_RUN.md)

## 01 — Ưu tiên khi tranh lượt và hết hạn

[Tải file Excel](01-priority-deadline.xlsx)

- Duyệt `P1-URGENT-MED` (Trung tâm y tế → Tòa A) và `P1-PARALLEL-SPORT`
  (Thư viện → Nhà thi đấu). Các đơn khẩn và quan trọng được đề xuất trước
  `P1-EXPIRES-NORMAL` dù đơn thường có hạn sớm hơn.
- Chạy tới giây mô phỏng 120 để thấy `P1-EXPIRES-NORMAL` quá hạn trong
  hàng đợi. Sau đó duyệt các đề xuất còn lại. `P1-IMPORTANT-DOC` lấy một
  kiện khác tại Tòa A rồi giao đến Tòa C.

## 02 — Bốn đơn tới cùng bãi A1 và đổi tuyến

[Tải file Excel](02-shared-pad-closure.xlsx)

- Duyệt `R2-MED-A1` và `R2-PARALLEL-SPORT` trước. Bốn đơn từ các điểm
  khác nhau cùng tới bãi A1. Chuyến đi Nhà thi đấu chạy song song.
- Khi UAV chở thuốc đang trên đường từ Trung tâm y tế đến Tòa A, vào
  **System → Sự cố mô phỏng → Đóng đoạn hành lang**, chọn đoạn 289–310
  trên tuyến `R2-MED-A1` lúc đoạn này còn nằm phía trước. Ca kiểm tra
  tạo sự cố ở giây mô phỏng 76. Xem log lập lại tuyến.
- Duyệt tiếp những đơn được đề xuất. `R2-SECOND-WAVE` lấy kiện **tại A1**
  rồi giao đến Tòa B. Xử lý sự cố và xác nhận giao trước khi kết thúc ca.

## 03 — Đổi UAV do bảo trì, pin thấp và sự cố kép

[Tải file Excel](03-fleet-holds-receipts.xlsx)

- Đơn `F3-URGENT-HUB` để trống `pickup_code`, nên lấy kiện tại `P-HUB`.
  Cho UAV được đề xuất vào bảo trì, sau đó tạo **Pin thấp tại bãi** cho
  UAV thay thế. Ca kiểm tra đổi từ UAV-01 qua UAV-03 rồi sang UAV-02.
- Duyệt đơn khẩn và `F3-KIT-SPORT` nếu có đề xuất. Khi UAV chở đơn khẩn
  đã rời hub, tạo **Mất kết nối UAV** cho chiếc đó rồi thêm **Thời tiết
  bất lợi**. Ca kiểm tra kích hoạt cả hai ở giây 30. Xử lý mất kết nối
  trước và kiểm tra ca vẫn bị giữ bởi thời tiết.
- Xử lý thời tiết, chọn **Cho phép sạc** cho UAV bị pin thấp và kết thúc
  bảo trì. Pin bắt đầu tăng khi ca chạy và UAV đang đỗ tại hub. Duyệt các
  đơn còn lại. Với `F3-KIT-SPORT`, chọn **Hư hỏng → Ghi nhận giao thất
  bại**. Ghi nhận nguyên kiện cho ba đơn còn lại.

## 04 — Lô nhập có lỗi

[Tải file Excel](04-invalid-batch.xlsx)

Dòng 2 hợp lệ. Các dòng 3–9 thử trùng mã khác chữ hoa/thường, quá tải, quá
khổ, hạn không khả thi, sai điểm lấy, sai điểm giao và điểm lấy trùng
điểm giao. Khi bấm **Kiểm tra file**, cả lô phải đứng ở bước xem trước,
hiển thị bảy lỗi theo dòng và để hàng đợi trống.

## Kết quả chạy trên hub chung

| Ca | Kết quả | Khoảng cách nhỏ nhất | Bước vi phạm khoảng cách |
| --- | --- | ---: | ---: |
| 01 | 4 xác nhận, 1 quá hạn ở giây 120 | 20 m | 0 |
| 02 | 6 xác nhận, 2 tuyến lập lại khi đóng hành lang ở giây 76 | 11,18 m | 0 |
| 03 | 3 xác nhận, 1 biên nhận từ chối do hư hỏng | 11,18 m | 0 |
| 04 | 7 lỗi từ dòng 3 đến dòng 9, 0 đơn vào ca | — | — |

Ba ca hợp lệ đã qua API xem trước, nhập đơn và kiểm tra nhập lại cùng mã.
Từng lần nạp kiện khớp vị trí điểm lấy, và pin chỉ tăng tại các ô sạc
ở hub. Ca 02 không có UAV đi qua đoạn 289–310 trong thời gian đoạn đó đóng.
