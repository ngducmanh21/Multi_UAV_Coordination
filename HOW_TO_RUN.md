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

Ca mới có một hub với bốn ô đỗ và sạc. Mỗi bãi trên Campus có thể làm điểm
hẹn lấy kiện hoặc điểm giao. Khi tạo đơn, kiện giả lập đã có sẵn ở điểm lấy.

1. Vào **Missions → Tạo thủ công**. Thử hai đơn dưới đây, mỗi đơn 1 kg,
   số lượng 1, hạn giao 20 phút mô phỏng.

   | Mã đơn | Điểm lấy | Điểm giao | Mã kiện | Ưu tiên |
   | --- | --- | --- | --- | --- |
   | `MED-A1` | `P-MEDICAL` | `P-A1` | `MED` | Khẩn cấp |
   | `DOC-SPORT` | `P-LIBRARY` | `P-SPORTS` | `DOC` | Bình thường |

   Nếu dùng Excel, chọn **Nhập Excel → Tải Excel mẫu**. Điền trang
   `Orders`. Cột `pickup_code` chỉ điểm lấy, `pad_code` chỉ điểm giao.
   Để trống `pickup_code` thì điểm lấy là hộp kiện tại `P-HUB`.
   Chọn file `.xlsx`, bấm **Kiểm tra file** rồi **Nhập đơn**.
   Có thể dùng trực tiếp [bộ file Excel diễn tập](scenarios/excel/README.md).

2. Mở chi tiết từng đơn, chọn **Xem tuyến 3D**, sau đó **Duyệt & điều phối**.
   Theo dõi **Đi lấy kiện → Đang lấy kiện → Đang giao**. Nếu có chuyến tiếp
   và UAV còn đủ pin, bạn có thể duyệt chuyến mới khi UAV đang về hub.
3. Khi UAV đang bay, vào **System → Sự cố mô phỏng → Đóng đoạn hành lang**.
   Chọn một đoạn còn ở phía trước trên tuyến đang hoạt động rồi bấm **Tạo
   sự cố**. Xem nhật ký lập lại tuyến trong System. Nếu ca bị giữ vì mất
   tuyến, xử lý sự cố rồi bấm **Tiếp tục**.
4. Khi mỗi đơn chuyển thành **Chờ xác nhận giao**, chọn tình trạng kiện
   và ghi biên nhận trong **Missions**. Kiểm tra KPI trong **System**.
   UAV tự về ô được giao nếu chưa có chuyến kế tiếp, rồi sạc tại hub.
   Sau khi ghi đủ biên nhận và mọi UAV đã về, chọn **Kết thúc ca**.

Ca điều phối từ phiên bản cũ vẫn xem được qua lịch sử. Mở ca mới để chạy
quy trình hub chung.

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
