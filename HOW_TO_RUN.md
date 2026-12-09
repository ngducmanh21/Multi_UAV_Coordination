# Chạy Multi UAV Coordination

Trang điều phối nhận đơn và chạy mô phỏng UAV theo thời gian thực. Đơn hàng,
biên nhận và trạng thái ca được lưu trong PostgreSQL.

## Chạy local trên Windows

Dùng PowerShell, Git, Python 3.12 và Node.js từ 22.17.0 kèm npm. Nếu đã có repo,
mở PowerShell tại thư mục gốc repo và cập nhật nhánh `main`.

```powershell
git clone https://github.com/ngducmanh21/Multi_UAV_Coordination.git
cd Multi_UAV_Coordination

py -3.12 -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements-online.txt
npm.cmd ci
npm.cmd run build
./scripts/setup-postgres-local.ps1
./scripts/start-local.ps1
```

Nếu Python 3.12 đã nằm trong PATH mà máy thiếu launcher `py`, dùng
`python -m venv .venv`. Chạy script PostgreSQL vào lần đầu và sau khi khởi động
lại máy nếu database chưa chạy. Khi mở lại backend với dependencies và
frontend đã build, chỉ cần `./scripts/start-local.ps1`. Sau khi cập nhật code
giao diện, chạy lại `npm.cmd run build`.

Giữ terminal backend mở. Mở [trang điều phối local](http://127.0.0.1:8000/app/),
dùng Backend URL `http://127.0.0.1:8000` và nhập token từ
`runs/service/local-token.txt`. Chọn **Kết nối backend → Mở ca điều phối**.
Nếu ca khôi phục ở trạng thái **Tạm dừng**, vào **System → Tiếp tục**.
Giữ token và cấu hình database trong máy chạy backend.

## Diễn tập một ca giao hàng

Mở một ca trống để dùng các mã đơn mẫu bên dưới.
Để thử nhiều loại xung đột qua Excel, dùng [bộ ca diễn tập và bảng tồn mẫu](scenarios/excel/README.md).

1. Vào **Missions → Kho hàng**. Nhập mỗi dòng dưới đây với số lượng +1.

   | Kho | Mã hàng | Tên hàng |
   | --- | --- | --- |
   | `P-MEDICAL` | `DOC` | Hồ sơ |
   | `P-MEDICAL` | `MED` | Thuốc |
   | `P-LOGISTICS` | `DOC` | Tài liệu |

2. Vào **Missions → Tạo thủ công**. Tạo ba đơn theo thứ tự dưới đây, mỗi đơn
   1 kg, số lượng 1, hạn giao 20 phút mô phỏng. Mở chi tiết đơn để xem đề
   xuất trước khi duyệt.

   | Mã đơn | Kho lấy hàng | Điểm giao | Mã hàng | Ưu tiên |
   | --- | --- | --- | --- | --- |
   | `DOC-B` | `P-MEDICAL` | `P-B` | `DOC` | Bình thường |
   | `MED-A1` | `P-MEDICAL` | `P-A1` | `MED` | Khẩn cấp |
   | `DOC-SPORT` | `P-LOGISTICS` | `P-SPORTS` | `DOC` | Bình thường |

   Sau khi tạo đơn thuốc, đơn hồ sơ cùng kho sẽ trở về **Chờ điều phối**.
   Với lô có sẵn, vào **Nhập Excel → Tải Excel mẫu**, điền trang `Orders`,
   chọn file `.xlsx`, kiểm tra kết quả xem trước rồi bấm **Nhập đơn**.

3. Mở đơn thuốc và đơn tài liệu, chọn **Xem tuyến 3D** để xem hành lang,
   sau đó **Duyệt & xuất kho** từng đơn. Khi UAV chở thuốc quay về bãi,
   hệ thống lập lại đề xuất cho đơn hồ sơ để bạn duyệt tiếp.
4. Khi UAV đang bay, vào **System → Sự cố mô phỏng → Đóng đoạn hành lang**.
   Chọn một đoạn còn ở phía trước trên tuyến đang hoạt động rồi bấm **Tạo
   sự cố**. Xem nhật ký lập lại tuyến trong System. Nếu ca bị giữ vì mất
   tuyến, xử lý sự cố rồi bấm **Tiếp tục**.
5. Khi mỗi đơn chuyển thành **Chờ xác nhận giao**, chọn tình trạng kiện
   và ghi biên nhận trong **Missions**. Kiểm tra KPI trong **System**.
   Sau khi ghi đủ biên nhận và mọi UAV đã về bãi, chọn **Kết thúc ca**.

## Kiểm tra khi không kết nối được

- Mở [`/health`](http://127.0.0.1:8000/health). Kết quả `"status": "ok"`
  xác nhận backend đã chạy. Trường `"storage": "postgresql"` xác nhận
  kết nối được database.
- Nếu cổng 8000 đã được dùng bởi backend của repo, mở trang từ tiến trình đó.
  Nếu server không lên, xem lỗi trong terminal chạy `start-local.ps1`.
- Nếu vừa đổi frontend, build lại rồi tải lại trang. Nếu cài Node.js trong
  lúc PowerShell đang mở, mở terminal mới để nhận PATH.

## Chạy bằng Docker hoặc mở bản Vercel

Với Docker Compose, sao chép `.env.example` thành `.env`, đặt mật khẩu
PostgreSQL và API token ngẫu nhiên dùng ký tự an toàn trong URL, rồi chạy
`docker compose up -d --build db api` ở gốc repo. Mở cùng trang
[điều phối local](http://127.0.0.1:8000/app/) và dùng `UAV_API_TOKEN` trong `.env`.

Bản Vercel phục vụ frontend. Để điều phối từ trang HTTPS, cần kết nối
backend HTTPS. Với backend chạy trên máy, truy cập bằng trang local ở trên.
[Mở Vercel](https://uav-delivery-utc.vercel.app/)

Thiết lập PyTorch, Simulation Lab, huấn luyện NVIDIA và triển khai server
được mô tả trong [tài liệu triển khai](docs/online/IMPLEMENTATION.md).
