# Nghiệm thu Campus Graph-MAPPO — CPU pilot

Checkpoint đã khóa trước test: `434bc72b3912ef0f62a914061a051d61203abe97cd343e2196eeecbb09f84058`.

## Kết luận

Model đã điều khiển UAV trên campus mới bằng inference neural thật. Chưa ổn định bằng heuristic: test tĩnh giao 23/24 đơn, hoàn tất 2/3 phiên; heuristic giao 24/24 đơn, hoàn tất 3/3 phiên. Không gọi tỉ lệ giao đơn là độ chính xác hay tỉ lệ hoàn thành phiên.

## Điều kiện

- 4 UAV, 8 đơn ban đầu, horizon 1.200 giây; Greedy phân đơn cho cả hai policy.
- Cùng graph 2.045 nút, 3.991 cạnh, 23 bãi, obstacles/NFZ và shield liên tục.
- CPU PyTorch 2.15.0+cpu, chưa có training NVIDIA. Warmstart 7.275 expert steps, sau đó 2.176 PPO steps; teacher loss 0,2 ở hai updates cuối.
- Validation 10001–10003 chọn checkpoint; test tĩnh 40001–40003; động 50001–50002. Không chọn lại model sau khi đọc test.
- Khởi tạo expert là heuristic được công khai; runtime model không gọi heuristic để sửa hoặc thay hành động. Safety shield vẫn có thể sửa hành động và được ghi lại.

## Test tĩnh

| Seed | Policy | Giao / tổng | Trạng thái | Thời gian mô phỏng | Chờ cộng dồn | Bước vi phạm |
|---|---|---:|---|---:|---:|---:|
| 40001 | heuristic | 8/8 | completed  | 458 s | 63 s | 0 |
| 40001 | campus-gnn-mappo | 7/8 | failed deadlock | 521 s | 661 s | 0 |
| 40002 | heuristic | 8/8 | completed  | 308 s | 17 s | 0 |
| 40002 | campus-gnn-mappo | 8/8 | completed  | 309 s | 6 s | 0 |
| 40003 | heuristic | 8/8 | completed  | 472 s | 40 s | 0 |
| 40003 | campus-gnn-mappo | 8/8 | completed  | 455 s | 6 s | 0 |

## Test động

Model giao 16/18 đơn (88,9%), hoàn tất 1/2 phiên; heuristic giao 18/18, hoàn tất 2/2 phiên. Sự kiện gồm thêm đơn, đóng/mở cạnh và giảm tốc. Giữ cả phiên deadlock; không có bước vi phạm khoảng cách trong các lượt test này.

| Seed | Policy | Giao / tổng | Trạng thái | Thời gian mô phỏng | Chờ cộng dồn | Bước vi phạm |
|---|---|---:|---|---:|---:|---:|
| 50001 | heuristic | 9/9 | completed  | 1006 s | 3 s | 0 |
| 50001 | campus-gnn-mappo | 9/9 | completed  | 996 s | 0 s | 0 |
| 50002 | heuristic | 9/9 | completed  | 478 s | 159 s | 0 |
| 50002 | campus-gnn-mappo | 7/9 | failed deadlock | 771 s | 1318 s | 0 |

## Kiểm chứng triển khai

- 50 tests Python (có PostgreSQL DB riêng), 20 tests JavaScript, syntax/build và diff check đạt.
- Browser đã chạy live inference ở Lab; replay local chọn UAV/tua cuối phiên đúng trạng thái và không có console error. Backend nạp được checkpoint đóng gói đúng manifest.
- Production [Campus AI replay](https://uav-delivery-utc.vercel.app/?policy=campus-gnn-mappo) đã kiểm tra nội dung và hash; deployment `dpl_GjYGCUGNHqPDpVLEstfzzvizUSnF`.

## Replay và giới hạn

- Replay công khai dùng seed 40001 cố định từ trước, giữ nguyên thất bại deadlock: 7/8 đơn tại 521 s. Đã kiểm tra 2.084 đoạn telemetry với hình học, không có đoạn xuyên vật cản/NFZ.
- Các bài test không chứng minh an toàn bay thật. Model chỉ học chuyển động; phân đơn vẫn Greedy/ALNS. Chưa kiểm chứng khả năng tổng quát cho campus khác, 8 UAV hoặc tải lớn.
- Lệch lịch đặt chỗ có thể gây nhiều lần replanning và chậm CPU. Đã thêm broad phase theo không gian/thời gian, dựng lại chỉ mục một lần cho mỗi leg thay vì mỗi giờ xuất phát. Kiểm tra khoảng cách liên tục, endpoint hold và điều kiện shield không thay đổi.
- Index đã qua đối chiếu với thuật toán kiểm tra cũ trên 200 bộ đoạn ngẫu nhiên, boundary contact và long stationary hold. Các lượt test trước bị dừng để chẩn đoán hiệu năng trước bản index cuối; chạy lại cùng seed/checkpoint, không thay model hoặc loại seed khó.
- Training source hashes giữ code đã train; evaluation_source_sha256 ghi code đánh giá sau tối ưu index. Trường commit trong training metadata là HEAD nền lúc train, không đại diện toàn bộ working tree; đối chiếu source hashes và config đi kèm.
- Vercel chỉ phát replay tĩnh; inference live cần backend local hoặc HTTPS riêng. Không có backend public mới.

Dữ liệu gốc: [test tĩnh](campus-learning-results/test-static.json), [test động](campus-learning-results/test-dynamic.json), [validation](campus-learning-results/correction-best-validation.json). Hướng dẫn train và provenance: [CAMPUS_LEARNING.md](CAMPUS_LEARNING.md).
