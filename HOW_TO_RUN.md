# Chạy một ca điều phối UAV

## 1. Khởi động trên Windows

Cần Git, Python 3.12, Node.js từ 22.17.0 và trình duyệt hỗ trợ WebGL. Chạy PowerShell tại gốc repo. Nếu đã clone, dùng thư mục hiện có.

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

Nếu thiếu launcher `py`, có thể dùng `python -m venv .venv` khi `python --version` đã là 3.12. Các lần sau, chạy `start-local.ps1`. Chạy lại script PostgreSQL nếu database chưa khởi động, và build lại sau khi đổi frontend. Giữ terminal backend mở trong lúc dùng.

Mở [Live Map](http://127.0.0.1:8000/app/) hoặc [System](http://127.0.0.1:8000/app/system.html) trên máy chạy backend. Hai trang tự kết nối. Chọn **Mở ca điều phối** nếu chưa có ca. Ca khôi phục ở trạng thái tạm dừng, dùng **System → Tiếp tục** để chạy.

## 2. Tạo đơn hoặc nhập Excel

Vào **Missions → Tạo thủ công**. Thử hai đơn, mỗi đơn là một kiện 1 kg, hạn giao 20 phút mô phỏng.

| Mã đơn | Điểm lấy | Điểm giao | Mã kiện | Ưu tiên |
| --- | --- | --- | --- | --- |
| `MED-A1` | `P-MEDICAL` | `P-A1` | `MED` | Khẩn cấp |
| `DOC-SPORT` | `P-LIBRARY` | `P-SPORTS` | `DOC` | Bình thường |

Để nhập lô, vào **Missions → Nhập Excel → Tải Excel mẫu**. Điền trang `Orders`, chọn file `.xlsx`, bấm **Kiểm tra file** rồi **Nhập đơn**. Mã bãi lấy nằm ở `pickup_code`, có thể để trống để lấy tại `P-HUB`. Mã bãi giao nằm ở `pad_code`. Bộ Excel có sẵn ca 6 đơn, ca tranh bãi và ca tải dồn. [Mẫu và kịch bản Excel](scenarios/excel/README.md)

Ca đang chạy tự kiểm tra đơn, chọn UAV và khởi hành khi có tuyến an toàn. Đơn đang chờ được tự xét lại. Ca tạm dừng chỉ xử lý tiếp sau khi chọn **Tiếp tục**.

## 3. Theo dõi và thử sự cố

- **Live Map** — Chọn UAV rồi nhấn **Bám UAV** hoặc **Xem trọn tuyến**. Cuộn để zoom quanh vị trí con trỏ. **Toàn cảnh** đưa camera về toàn Campus. Dùng lớp **Toàn bộ không phận** để xem mạng hành lang và vùng cấm.
- **Cảnh báo và Nhật ký** — Ngay trên Live Map, chọn cảnh báo để định vị UAV hoặc đoạn đóng. Chọn **Xem toàn bộ** để mở System và lọc nhật ký theo UAV, sự kiện, mức độ hoặc mã đơn.
- **Sự cố mô phỏng** — Trong System, chọn **Đóng đoạn hành lang** và chọn một đoạn còn ở phía trước UAV. Xem nhật ký để phân biệt đổi tuyến và giữ ca vì mất tuyến. Xử lý hết sự cố gây giữ ca để tự chạy tiếp. Có thể dùng workbook số 05 và 08 cùng các cạnh/mốc thời gian đã ghi sẵn. [Diễn tập sự cố có kịch bản](scenarios/excel/README.md#ca-tải-dồn-tranh-bãi-p-a1-và-giới-hạn-nhập)

## 4. Xác nhận và kết thúc

Kiểm tra biên nhận tự động trong **Missions** sau khi kiện được đặt đúng bãi giao. Khi rảnh, UAV về hub và sạc tại ô được giao. Xem KPI trong **System**, dùng **Xuất báo cáo JSON** nếu cần, rồi chọn **Kết thúc ca** sau khi đội bay về. Đơn còn chờ được ghi hủy khi kết thúc thủ công.

Các ca cũ xem qua lịch sử. Replay nghiên cứu có ở [System archive](http://127.0.0.1:8000/app/system.html?archive=1). **Ngắt kết nối** xóa phiên trình duyệt và tắt tự kết nối trong tab đến khi chọn **Kết nối lại**.

## Khi không kết nối được

| Kiểm tra | Cách xử lý |
| --- | --- |
| [`/health`](http://127.0.0.1:8000/health) không mở được | Xem log terminal của `start-local.ps1`. Nếu cổng 8000 đã có đúng backend của repo, dùng tiến trình đó. |
| Health báo lỗi lưu trữ | Kiểm tra PostgreSQL. Health của ca local trả `"status": "ok"` và `"storage": "postgresql"` khi kết nối được. |
| Giao diện cũ hoặc thiếu file | Chạy lại `npm.cmd run build` rồi tải lại trang. Nếu mới cài Node.js, mở PowerShell mới để nhận PATH. |

## Docker, Vercel và Simulation Lab

- **Docker** — Sao chép `.env.example` thành `.env`, đặt mật khẩu PostgreSQL và token ngẫu nhiên dùng ký tự an toàn trong URL. Chạy `docker compose up -d --build db api` tại gốc repo, mở [Live Map local](http://127.0.0.1:8000/app/) và dùng **Kết nối backend khác** với `UAV_API_TOKEN`. [Triển khai Docker và HTTPS](docs/online/IMPLEMENTATION.md#dockerhttps-và-rollback)
- **Vercel** — Chọn **Kết nối backend khác** rồi nhập địa chỉ backend HTTPS và token. Với backend chạy trên máy, dùng trang local để tự kết nối. [Mở frontend Vercel](https://uav-delivery-utc.vercel.app/)
- **Simulation Lab** — Dùng cho Grid, Campus nghiên cứu và policy học. [Thiết lập Lab và checkpoint](docs/online/IMPLEMENTATION.md#simulation-lab-trên-windows)
