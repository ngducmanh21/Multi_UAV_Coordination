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

## Ca tải dồn, tranh bãi P-A1 và giới hạn nhập

Mở một ca trống lúc `t=0` cho từng file. Nạp cả file trong một lần qua
**Missions → Nhập Excel**. Đơn khẩn được mã hóa `urgent` và có mã kiện
bắt đầu bằng `MED-`. Hạn trong Excel tính theo phút mô phỏng kể từ khi
nhận đơn.

| File | Số dòng đơn | Điều cần quan sát |
| --- | ---: | --- |
| [05 · Đóng cạnh giữa chuyến](05-a1-12-midflight-closure.xlsx) | 12 | Toàn bộ giao ở P-A1, lấy từ nhiều bãi. Đóng một cạnh phía trước UAV đang chở kiện để kiểm tra tuyến vòng và thứ tự sử dụng bãi. |
| [06 · 30 đơn dồn về A1](06-a1-30-burst.xlsx) | 30 | Nhập một lần, nhiều bãi lấy, cùng bãi giao. Theo dõi lượt chờ, đơn khẩn và biên nhận sau khi giao. |
| [07 · Chạm giới hạn 50 đơn](07-50-shift-capacity.xlsx) | 50 | Giao và lấy từ P-A1 xen với các tuyến khác, thử tải đến 3 kg và khay 40 × 30 × 25 cm. Gửi lại cùng lô để kiểm tra chống trùng, sau đó thử tạo một đơn với mã mới. |
| [08 · A1 hai chiều, khóa lối duy nhất](08-a1-two-way-access-hold.xlsx) | 10 | Năm đơn giao tới A1 và năm đơn lấy từ A1. Đóng trục duy nhất để kiểm tra giữ ca và tiếp tục sau khi mở lại. |
| [09 · Thuốc khẩn và hết hạn](09-a1-priority-expiry.xlsx) | 10 | Đơn thuốc đến ở cuối file, trong khi nhiều đơn khác có hạn 4 phút. Theo dõi phân công ưu tiên và đơn hết hạn trong hàng đợi. |
| [10 · File vượt giới hạn](10-51-over-limit.xlsx) | 51 | Bước **Kiểm tra file** báo tối đa 50 đơn. Hàng đợi của ca mới phải trống. |

### Tạo sự cố từ System

Excel chứa dữ liệu đơn. Khi UAV đã cất cánh, vào **System → Sự cố mô phỏng
→ Đóng đoạn hành lang**, chọn cạnh ở danh sách **Đoạn tuyến**, rồi gửi
sự cố. Có thể đối chiếu mốc `t` trên thanh ca. Xem sự kiện đổi tuyến,
danh sách hành lang đóng và chỉ số khoảng cách trong **System**.

- **Ca 05.** Đóng cạnh **129 ↔ 130** lúc khoảng `t=105 s`, khi UAV
  đang chở đơn `C05-10`. Cạnh ở tầng 35 m, giữa `(-180, -45)` và
  `(-180, -25)` trên mặt bằng. Trong lần chạy thử, ca tự lập lại tuyến
  cho bốn nhiệm vụ và chạy tiếp với cạnh này đóng.
- **Ca 08.** Đóng cạnh **310 ↔ 2042** lúc khoảng `t=31 s`, khi UAV đang
  chở đơn `C08-01` đến A1. Đây là trục tiếp cận duy nhất của P-A1. Hệ
  thống giữ ca do bãi bị cô lập. Bấm **Xử lý** ở sự cố đã mở để mở lại
  cạnh, rồi quan sát ca tiếp tục và phát biên nhận.

### Kết quả kiểm thử trên ca riêng

Các file được kiểm thử qua API nhập đơn và mô phỏng với bốn UAV. Bước
vi phạm được xác định theo ngưỡng 6 m. Khoảng cách nhỏ nhất được đối
chiếu độc lập giữa các mẫu telemetry. Các lô tải lớn được gửi một lần
lúc `t=0`.

| Ca | Kết quả | Khoảng cách nhỏ nhất | Bước vi phạm |
| --- | --- | ---: | ---: |
| 05 | 12/12 đúng hạn, 4 nhiệm vụ đổi tuyến, 0 lượt đi vào cạnh sau khi đóng | 20,00 m | 0 |
| 06 | 30/30 đúng hạn, 26 đơn chờ lúc nhập | 20,00 m | 0 |
| 07 | 50/50 đúng hạn. Gửi lại lô nhận 0 đơn mới. Đơn mới thứ 51 bị từ chối. | 10,00 m | 0 |
| 08 | Giữ ca khi khóa trục A1, mở lại rồi giao đúng hạn 10/10 | 11,18 m | 0 |
| 09 | Giao đúng hạn 5/10, gồm đủ ba đơn khẩn. Năm đơn hết hạn trong hàng đợi. | 11,18 m | 0 |
| 10 | Từ chối cả file 51 đơn ở bước xem trước, nhận 0 đơn | — | — |
