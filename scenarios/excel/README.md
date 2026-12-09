# Ca diễn tập điều phối từ Excel

> Bộ file này ghi lại các ca kiểm tra của phiên bản trước. Để diễn tập
> các kết quả dưới đây, dùng [commit 24cbd3a](https://github.com/ngducmanh21/Multi_UAV_Coordination/tree/24cbd3a).
> Với ca hub chung hiện hành, tải mẫu từ **Missions → Nhập Excel** và
> dùng hướng dẫn [chọn điểm lấy, điểm giao](../../HOW_TO_RUN.md#diễn-tập-một-ca-giao-hàng).

Mỗi file có trang `Orders` theo mẫu của Missions. Mở một ca Campus trống,
nhập tồn theo bảng của ca, rồi vào **Missions → Nhập Excel**, chọn file,
bấm **Kiểm tra file** và **Nhập đơn**. Thao tác sự cố thực hiện trong **System**.
Xem cách khởi động backend trong [HOW_TO_RUN.md](../../HOW_TO_RUN.md).

## 01 — Tranh hàng, tranh UAV và hết hạn

[Tải file Excel](01-priority-stock-deadline.xlsx)

| Kho | SKU | Tồn đầu |
| --- | --- | ---: |
| `P-MEDICAL` | `P1-MED` | 1 |
| `P-MEDICAL` | `P1-DOC` | 2 |
| `P-LOGISTICS` | `P1-REPORT` | 1 |

1. Kiểm tra `P1-URGENT-MED` giữ UAV-02 và kiện thuốc duy nhất. Đơn
   `P1-NORMAL-MED` có hạn sớm hơn nhưng phải chờ hàng.
2. Duyệt đơn thuốc khẩn và `P1-PARALLEL-SPORT`. Nhập thêm một kiện
   `P1-MED` trong khi UAV-02 đang bay. Đơn thường chuyển từ thiếu tồn
   sang chờ UAV.
3. Quan sát `P1-EXPIRES-NORMAL` quá hạn ở giây mô phỏng 120 khi các UAV
   đang giao. Khi UAV-02 quay về, duyệt `P1-IMPORTANT-DOC`, sau đó
   `P1-NORMAL-MED` ở lượt tiếp theo. Ghi biên nhận cho các đơn đã giao.

## 02 — Nhiều đơn cùng bãi A1 và đóng hành lang

[Tải file Excel](02-shared-pad-closure.xlsx)

| Kho | SKU | Tồn đầu |
| --- | --- | ---: |
| `P-HUB` | `R2-KIT` | 2 |
| `P-MEDICAL` | `R2-MED` | 1 |
| `P-LOGISTICS` | `R2-KIT` | 2 |
| `P-LIBRARY` | `R2-KIT` | 1 |

1. Duyệt `R2-UAV02-A1` trước. Theo dõi `R2-UAV01-A1` từ chờ duyệt
   trở về chờ điều phối sau khi hệ thống đặt chỗ cho chuyến thuốc.
2. Đổi `R2-PARALLEL-SPORT` sang **Quan trọng** và duyệt để UAV-03
   phục vụ điểm giao khác. Duyệt `R2-UAV04-A1` nếu có đề xuất và quan sát
   UAV-04 chờ lượt theo lịch dùng bãi A1.
3. Khi có ít nhất hai UAV trên không, chọn **Đóng đoạn hành lang** cho
   đoạn 289–310 trên tuyến của `R2-UAV02-A1` khi đoạn đó còn ở phía trước.
   Lần kiểm tra đóng ở giây mô phỏng 33. Xem log lập lại tuyến. Khi bãi
   và tuyến rảnh, tiếp tục duyệt các đơn được đề xuất lại, gồm cả
   `R2-SECOND-WAVE`. Ghi biên nhận và xử lý sự cố trước khi đóng ca.

## 03 — Đổi UAV do bảo trì, pin thấp và mất kết nối

[Tải file Excel](03-fleet-holds-receipts.xlsx)

| Kho | SKU | Tồn đầu |
| --- | --- | ---: |
| `P-HUB` | `F3-CARE` | 1 |
| `P-MEDICAL` | `F3-CARE` | 1 |
| `P-MEDICAL` | `F3-REPORT` | 1 |
| `P-LOGISTICS` | `F3-REPORT` | 1 |
| `P-LIBRARY` | `F3-REPORT` | 1 |

1. Đơn `F3-URGENT-AUTO` để trống kho lấy hàng. Đặt UAV-01 vào bảo trì
   để chuyển đề xuất sang UAV-02. Tạo **Pin thấp tại bãi** cho UAV-02,
   kiểm tra đơn khẩn chuyển sang chờ.
2. Nhập một `F3-CARE` vào `P-LIBRARY`. Duyệt đề xuất mới của đơn
   khẩn trên UAV-04 và duyệt `F3-KIT-LOG`.
3. Khi đang bay, tạo **Mất kết nối UAV** cho UAV-04, rồi tạo **Thời tiết
   bất lợi**. Thử **Tiếp tục** trước và sau khi chỉ xử lý mất kết nối.
   Ca vẫn phải tạm dừng khi sự cố thời tiết còn mở.
4. Xử lý thời tiết, thay pin UAV-02, kết thúc bảo trì UAV-01 và tiếp tục
   ca. Duyệt các đơn còn chờ khi có đề xuất. Với `F3-KIT-LOG`, chọn
   **Hư hỏng → Ghi nhận giao thất bại**. Ghi biên nhận nguyên kiện
   cho ba đơn còn lại.

## 04 — Lô nhập có lỗi

[Tải file Excel](04-invalid-batch.xlsx)

Mở ca trống và chọn **Kiểm tra file**. Dòng 2 hợp lệ. Các dòng 3–8 lần
lượt thử trùng mã khác chữ hoa/thường, quá tải, quá khổ, hạn không khả
thi, sai mã kho lấy và sai mã bãi giao. Kết quả phải trả sáu lỗi theo
dòng và để hàng đợi trống.

## Kết quả kiểm tra

Các file được nạp qua API xem trước và nhập đơn của Missions vào ca thử
riêng. Gửi lại cùng lô hợp lệ giữ nguyên số đơn.

| Ca | Kết quả | Khoảng cách nhỏ nhất | Bước vi phạm khoảng cách |
| --- | --- | ---: | ---: |
| 01 | 4 xác nhận, 1 quá hạn trước xuất kho | 34,83 m | 0 |
| 02 | 6 xác nhận, UAV-04 chờ lượt, 2 tuyến được lập lại lúc đóng hành lang | 20 m | 0 |
| 03 | 3 xác nhận, 1 biên nhận từ chối do kiện hư hỏng | 34,83 m | 0 |
| 04 | 6 lỗi từ dòng 3 đến dòng 8, 0 đơn vào ca | — | — |

Ca 02 có bốn đơn tới cùng bãi A1. Đơn thuốc tới trước ở giây 118.
Không UAV nào đi qua đoạn 289–310 trong thời gian đóng.
