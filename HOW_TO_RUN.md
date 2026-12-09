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

Giữ terminal backend mở. [Live Map](http://127.0.0.1:8000/app/) và
[System](http://127.0.0.1:8000/app/system.html) tự kết nối khi mở trên máy
chạy backend, không cần nhập URL hay API token. Nếu chưa có ca, chọn
**Mở ca điều phối**. Nếu ca khôi phục ở trạng thái **Tạm dừng**, vào
**System → Tiếp tục**. Nút **Ngắt kết nối** tắt tự kết nối trong tab đó
cho đến khi chọn **Kết nối lại**.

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

2. Sau khi tạo hoặc nhập đơn, ca đang chạy tự chọn UAV, kiểm tra tuyến
   và khởi hành khi an toàn. Đơn chưa có tuyến hoặc UAV phù hợp ở lại
   hàng đợi và được xét lại tự động. Với ca tạm dừng, chọn
   **System → Tiếp tục** để bắt đầu xử lý hàng đợi.
3. Trên Live Map, lọc **Đang bay** hoặc **Có cảnh báo** rồi chọn một UAV.
   Dùng **Bám UAV** để camera theo chuyển động, **Xem trọn tuyến** để
   thu cả tuyến vào khung nhìn và **Toàn cảnh** để quay lại Campus.
   Chọn **Lớp · Toàn bộ không phận** để xem cả mạng hành lang và vùng cấm.
   Tab **Chỉ số** hiển thị số liệu chi tiết của ca.
   Mở **System** trên header để chọn UAV, xem biểu đồ và theo dõi
   **Cảnh báo xung đột** và **Nhật ký**. Nhật ký lọc theo UAV, nhóm sự kiện,
   mức độ và mã đơn.
4. Khi UAV đang bay, vào **System → Sự cố mô phỏng → Đóng đoạn hành lang**.
   Chọn một đoạn còn ở phía trước trên tuyến đang hoạt động rồi bấm **Tạo
   sự cố**. Theo dõi đặt lại tuyến trong **Nhật ký**. Nếu mất tuyến, ca
   sẽ được giữ và tự chạy tiếp khi đã xử lý hết sự cố giữ ca.
5. Khi UAV đặt kiện đúng bãi giao, hệ thống tự lưu biên nhận mô phỏng
   trong **Missions**. UAV tự về ô được giao nếu chưa có chuyến kế tiếp
   và sạc tại hub. Kiểm tra KPI trong **System** rồi chọn **Kết thúc ca**
   sau khi mọi UAV đã về.

Ca điều phối từ phiên bản cũ vẫn xem được qua lịch sử. Mở ca mới để chạy
quy trình hub chung.

Live Map và System dùng chung phiên backend trong cùng tab. Chọn **Ngắt
kết nối** trong menu trạng thái để xóa phiên trình duyệt. Dùng **Xuất báo
cáo JSON** trong System để lấy dữ liệu ca, và **Mở replay** để xem lại
luồng nghiên cứu ở `system.html?archive=1`.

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
`docker compose up -d --build db api` ở gốc repo. Mở
[điều phối local](http://127.0.0.1:8000/app/), chọn **Kết nối backend khác**
và dùng `UAV_API_TOKEN` trong `.env`.

Bản Vercel phục vụ frontend. Chọn **Kết nối backend khác** để dùng backend
HTTPS và token của backend đó. Với backend chạy trên máy, mở trang local
để tự kết nối.
[Mở Vercel](https://uav-delivery-utc.vercel.app/)

Thiết lập PyTorch, Simulation Lab, huấn luyện NVIDIA và triển khai server
được mô tả trong [tài liệu triển khai](docs/online/IMPLEMENTATION.md).
