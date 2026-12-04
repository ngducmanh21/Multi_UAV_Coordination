# Kiểm chứng pipeline local — chưa phải kết quả nghiên cứu

Ngày 04/12/2026. CPU, 4 UAV, 12 đơn ban đầu, lưới 4×4, horizon 240 giây. Mỗi cấu hình học chạy 3 seed; mỗi seed 30 updates × 128 = 3.840 bước môi trường (11.520 bước/phương pháp). Checkpoint chọn bằng validation 10001–10003, đánh giá riêng test 20001–20003. Kịch bản động thêm đơn ở giây 15, đóng cạnh 5–6 ở giây 25 và giảm tốc UAV-01 ở giây 35.

Bảng lấy trung bình 3 test seed trong từng training seed, sau đó mean ± sample SD của 3 training seed. Heuristic chỉ chạy 3 test seed một lần; SD ghi là độ phân tán giữa test seed, không tương đương SD của mô hình học. Đúng hạn chia cho toàn bộ đơn. Vi phạm là tổng cặp-UAV/bước; can thiệp chia trên tất cả agent-step kể cả bước buộc WAIT.

| Kịch bản | Phương pháp | Giao được (%) | Đúng hạn (%) | Can thiệp (%) | Vi phạm | Run hoàn tất / tổng |
|---|---|---:|---:|---:|---:|---:|
| Tĩnh | heuristic | 97.2 ± 4.8 | 97.2 ± 4.8 | 0.1 ± 0.1 | 0 | 2 / 3 |
| Tĩnh | ippo-mlp | 14.8 ± 6.4 | 13.9 ± 4.8 | 64.8 ± 18.7 | 0 | 0 / 9 |
| Tĩnh | mappo-mlp | 7.4 ± 8.5 | 7.4 ± 8.5 | 43.8 ± 38.0 | 0 | 0 / 9 |
| Tĩnh | mappo-gnn | 13.9 ± 13.9 | 13.9 ± 13.9 | 53.7 ± 37.9 | 0 | 0 / 9 |
| Động | heuristic | 100.0 ± 0.0 | 100.0 ± 0.0 | 0.0 ± 0.0 | 0 | 3 / 3 |
| Động | ippo-mlp | 14.5 ± 7.4 | 12.8 ± 4.4 | 65.1 ± 18.3 | 0 | 0 / 9 |
| Động | mappo-mlp | 7.7 ± 9.2 | 7.7 ± 9.2 | 45.7 ± 39.6 | 0 | 0 / 9 |
| Động | mappo-gnn | 14.5 ± 17.1 | 12.8 ± 14.3 | 50.8 ± 38.6 | 0 | 0 / 9 |

Mô hình học chưa vượt heuristic trong lượt thử ngắn. Không dùng kết quả này để tuyên bố hội tụ, an toàn tuyệt đối hoặc Graph-MAPPO tốt hơn MAPPO. Tỷ lệ can thiệp cao cho thấy policy còn phụ thuộc reservation; failed/truncated đều giữ trong thống kê. Heuristic cũng có thể hết năng lượng hoặc không phục vụ hết đơn.

![Validation completion](results/validation.svg)

Đường validation chỉ có 2 mốc/seed; không phải learning curve đủ dài để kết luận. CSV đầy đủ reward/loss/entropy nằm trong gói checkpoint. JSON/CSV kết quả giữ status, năng lượng, elapsed, makespan, khoảng cách và latency; latency CPU trong lúc máy làm nhiều việc chỉ có giá trị tham khảo.

Provenance trong `results/smoke.json` lưu commit/hash mã training theo từng lượt và hash environment dùng đánh giá lại. Bản đánh giá đã sửa tiêu hao năng lượng khi giảm tốc giữa cạnh: cạnh đang bay giữ tốc độ cũ. Training tĩnh không có sự kiện này. Checkpoint và token không đưa lên Git.

Tái tạo báo cáo sau khi có đủ 9 folder: `.venv/Scripts/python.exe scripts/report-online.py`. Chạy NVIDIA theo `IMPLEMENTATION.md`; cần tăng ngân sách, cải thiện reward/dispatch và đánh giá đa bản đồ trước nghiệm thu.
