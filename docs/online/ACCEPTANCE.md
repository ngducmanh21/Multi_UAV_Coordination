# Đối chiếu phương án DOCX

Phạm vi đã chốt: hoàn thiện local với PostgreSQL và gói triển khai; chưa có NVIDIA/backend public truy cập được. DOCX là phương án, không phải bằng chứng hội tụ.

| Yêu cầu | Triển khai / bằng chứng | Trạng thái |
|---|---|---|
| Chung engine reset/step train/deploy | core/online/environment.py, engine tests | Có |
| 4 UAV/10–20 đơn, tuyến thay thế | Grid/Detour, scenario API | Có |
| 8 UAV/50 đơn | Regression development 3 seeds × Greedy/ALNS; 4 chuyến đồng thời trên đội 8 UAV, giữ failed/truncated | Regression development đạt; xem benchmark policy riêng |
| Reservation theo thời gian | A* node/tick, WAIT/energy/deadline/return, pad riêng, admission capacity; xem CORE_V4.md | Có |
| Greedy → ALNS | Adaptive destroy/repair, annealing, giữ best, kiểm tra feasible | Có |
| Sự kiện/tái lập kế hoạch | Thêm đơn, đóng/mở cạnh, giảm tốc; không đổi cạnh cam kết/chủ hàng | Có |
| Pin/tải/nhiều chuyến/quay về/đỗ | Power theo tải/tốc độ, reserve, parked UAV vẫn hiện diện | Có trong mô hình gần đúng |
| Observation/action/CTDE | 40 features gồm vận tốc, shared actor, joint critic | Có |
| GNN UAV + corridor features | Attention bán kính 80m, 4 cạnh ứng viên | Có |
| Reward/bế tắc | Weights lưu config, 30s không tiến triển, failure_reason | Có |
| Mask + shield chung | Liên tục giữa mẫu, proposed/executed/reason, cùng train/deploy | Có |
| GAE terminated/truncated | Test bootstrap và cắt trace | Có |
| Curriculum và env CPU | 2→4, process workers, inference batch, resume optimizer | Có |
| Checkpoint/inference thật | 3 phương pháp × 3 seed CPU, fixed models + manifest | Có, chưa hội tụ |
| TorchRL/BenchMARL gợi ý | Dùng PPO PyTorch trực tiếp, kiểm thử CTDE/PPO tương ứng | Khác lựa chọn thư viện gợi ý |
| NVIDIA 32GB | Script Windows/Linux kiểm tra CUDA, 16 env, throughput/memory | Chuẩn bị xong; chưa chạy GPU thật |
| Schema v3, telemetry 7 cột | JSON Schema, cross-record validator, frontend validation | Có |
| Adapter v2 | Contract/replay regression cũ giữ nguyên | Có |
| API scenario/run/control/events/export | FastAPI, auth, một phiên, history/restore | Có |
| Frontend demo/replay/live | Source label, reconnect snapshot, stable entities, nội suy | Có |
| Unserved/interrupted/failure | Orders table, KPI, failure_reason, paused restore | Có |
| PostgreSQL/migration | Atomic persistence, checksum migration, single-owner lease | Test DB thật đạt |
| Snapshot/recovery | Kiểm tra fleet/clock/cargo/model, không auto-resume | Có; crash tối đa 9 bước chưa ghi |
| Backup/restore | Native pg_dump/pg_restore vào DB rỗng riêng | Diễn tập local |
| Benchmark/ablation | Primary 3 train seeds, ALNS/map khác/8 UAV; giữ mọi thất bại | Có, CPU budget nhỏ |
| Learning curves/chi phí | CSV reward/loss/entropy/throughput/update/GPU MB + plot | Có |
| Deploy/HTTPS/rollback | Docker, Compose, Caddy, Render, checkpoint manifest và hướng dẫn | Gói triển khai, chưa public backend |
| URL demo | Vercel replay và local live cổng 8000 | Có |

Chi tiết đo trong [ACCEPTANCE_RESULTS.md](ACCEPTANCE_RESULTS.md); thao tác trong [IMPLEMENTATION.md](IMPLEMENTATION.md). Không gọi checkpoint CPU là kết quả nghiên cứu đã đạt hoặc training NVIDIA đã hoàn thành. Người dùng chọn chưa triển khai backend public nên replay Vercel không gắn nhãn live.
