# Bộ kiểm thử nhận đơn liên tục (`continuous_intake`)

Thư mục này chứa bộ script và kiểm thử để mô phỏng luồng nhận đơn hàng **liên tục, ngẫu nhiên vị trí, thời gian và mức độ ưu tiên** (trong đó đơn `urgent` xuất hiện ít hơn `important` và `normal`), giúp quan sát trực tiếp cách bộ điều phối xử lý khi đang giao đơn thường mà có đơn khẩn cấp chen vào.

## Thành phần

| Tệp | Mục đích |
| :--- | :--- |
| [generator.py](generator.py) | Sinh đơn hàng ngẫu nhiên hợp lệ theo schema ca Campus UTC và client HTTP kết nối backend local. |
| [scenario_urgent_interrupt.py](scenario_urgent_interrupt.py) | Kịch bản thả đơn `normal` cho đội UAV cất cánh, sau đó chèn đơn `urgent` giữa chuyến để quan sát ưu tiên & chèn động. |
| [stream_random_orders.py](stream_random_orders.py) | Script bắn đơn ngẫu nhiên liên tục theo khoảng thời gian ngẫu nhiên cho đến khi nhấn `Ctrl+C`. |
| [test_continuous_intake.py](test_continuous_intake.py) | Bộ `unittest` kiểm tra phân phối ưu tiên, validate đơn, chèn đơn khẩn giữa chuyến và dừng an toàn. |

## Cách chạy cùng giao diện Live Map 3D

### Bước 1: Mở backend local

Mở cửa sổ PowerShell thứ nhất tại thư mục gốc repo:

```powershell
.\scripts\start-local.ps1 -JsonOnly
```

*(Nếu máy đã cấu hình PostgreSQL theo `HOW_TO_RUN.md`, bỏ cờ `-JsonOnly`.)*

Sau đó mở trình duyệt vào `http://127.0.0.1:8000/app/` để xem bản đồ 3D, bảng **Toàn cảnh lập lịch** và trạm pin.

### Bước 2A: Thử kịch bản đang giao đơn thường thì có đơn khẩn cấp

Mở cửa sổ PowerShell thứ hai:

```powershell
.\.venv\Scripts\python.exe tests\continuous_intake\scenario_urgent_interrupt.py
```

- Mặc định: thả `4` đơn `normal`, đợi `12 s` cho UAV đang bay trên bản đồ, rồi chèn `2` đơn `urgent` và theo dõi `25 s`.
- Nếu muốn chạy thử thuần trong bộ nhớ (không cần mở backend):

```powershell
.\.venv\Scripts\python.exe tests\continuous_intake\scenario_urgent_interrupt.py --offline
```

### Bước 2B: Chạy bắn đơn ngẫu nhiên liên tục cho đến khi tự ngừng (`Ctrl+C`)

```powershell
.\.venv\Scripts\python.exe tests\continuous_intake\stream_random_orders.py
```

Các tùy chọn hữu ích:

- `--min-interval 3 --max-interval 10`: mỗi `3–10` giây thực lại chèn ngẫu nhiên một đơn mới.
- `--weights normal=0.68,important=0.22,urgent=0.10`: chỉnh tỉ lệ xuất hiện các mức độ ưu tiên (`urgent` mặc định `10%`, ít nhất).
- `--batch-min 1 --batch-max 2`: mỗi lần chèn ngẫu nhiên `1` hoặc `2` đơn.
- `--auto-rotate` (mặc định bật): vì mỗi ca giới hạn tối đa `50` đơn, khi chạm `50` đơn hoặc gần hết giờ, script tự đợi đội UAV hoàn tất về hub, đóng ca cũ và mở ca mới để tiếp tục bắn đơn liên tục. Dùng `--no-auto-rotate` nếu muốn tự mở ca trên web.
- `--dry-run`: chỉ sinh và in danh sách đơn ra màn hình, không gửi lên server.
- `--offline`: chạy vòng lặp mô phỏng liên tục trực tiếp trong bộ nhớ (nhấn `Ctrl+C` để dừng và xem thống kê).

Nhấn **`Ctrl+C`** bất cứ lúc nào để **ngừng tạo đơn ngay lập tức** và in bảng tổng kết số đơn theo từng mức ưu tiên.

## Chạy kiểm thử tự động

```powershell
.\.venv\Scripts\python.exe -m unittest tests.continuous_intake.test_continuous_intake -v
```
