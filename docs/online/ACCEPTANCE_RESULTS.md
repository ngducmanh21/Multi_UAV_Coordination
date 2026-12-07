# Kết quả nghiệm thu phần mềm

Đây là lượt CPU nhỏ để kiểm chứng pipeline, không phải bằng chứng hội tụ. Mỗi phương pháp có 3 seed training, cùng dispatcher greedy, model năng lượng và safety shield. Cấu hình đầy đủ, hash và mọi run thất bại nằm trong JSON/CSV bên cạnh.

Engine: `corridor-4`. Khởi tạo actor bằng behavior cloning nếu config có `warmstart`; ngân sách và seed riêng được lưu trong provenance. Sau đó chạy PPO thực; inference không thay bằng heuristic.

Primary: validation 10001–10003 chọn checkpoint, test cố định 40001–40003 chỉ dùng đánh giá. Bảng primary lấy mean ± sample SD của trung bình từng training seed; heuristic dùng mean ± SD giữa ba test seed. Bộ thăm dò ALNS/map khác/8 UAV dùng training seed 1 cố định và test 30001–30003; chưa đủ kết luận tổng quát hóa.

Đội 8 UAV giới hạn tối đa 4 chuyến hoạt động đồng thời trên lưới; không phải 8 UAV bay cùng lúc. Xem [thiết kế core](CORE_V4.md) về giới hạn admission, pin và reservation.

| Nhóm | Policy | Giao được (%) | Hoàn tất / số run | Bế tắc | Vi phạm | Can thiệp (%) |
|---|---|---:|---:|---:|---:|---:|
| primary tĩnh | heuristic | 100.0 ± 0.0 | 3 / 3 | 0 | 0 | 0.0 |
| primary tĩnh | ippo-mlp | 62.0 ± 8.9 | 0 / 9 | 9 | 0 | 24.8 |
| primary tĩnh | mappo-mlp | 73.1 ± 7.0 | 0 / 9 | 9 | 0 | 27.3 |
| primary tĩnh | mappo-gnn | 83.3 ± 8.3 | 3 / 9 | 6 | 0 | 30.1 |
| primary động | heuristic | 100.0 ± 0.0 | 3 / 3 | 0 | 0 | 0.0 |
| primary động | ippo-mlp | 62.4 ± 8.2 | 0 / 9 | 9 | 0 | 28.7 |
| primary động | mappo-mlp | 61.5 ± 9.2 | 0 / 9 | 9 | 0 | 28.2 |
| primary động | mappo-gnn | 70.1 ± 10.4 | 2 / 9 | 6 | 0 | 32.4 |
| alns động | heuristic | 100.0 ± 0.0 | 3 / 3 | 0 | 0 | 0.0 |
| alns động | ippo-mlp | 82.1 ± 4.4 | 0 / 3 | 3 | 0 | 10.0 |
| alns động | mappo-mlp | 61.5 ± 15.4 | 0 / 3 | 2 | 0 | 17.4 |
| alns động | mappo-gnn | 100.0 ± 0.0 | 3 / 3 | 0 | 0 | 3.8 |
| unseen-map động | heuristic | 100.0 ± 0.0 | 3 / 3 | 0 | 0 | 0.0 |
| unseen-map động | ippo-mlp | 74.4 ± 27.0 | 1 / 3 | 1 | 0 | 19.7 |
| unseen-map động | mappo-mlp | 79.5 ± 16.0 | 0 / 3 | 3 | 0 | 35.7 |
| unseen-map động | mappo-gnn | 84.6 ± 26.6 | 2 / 3 | 1 | 0 | 19.4 |
| scale-8 động | heuristic | 100.0 ± 0.0 | 3 / 3 | 0 | 0 | 0.0 |
| scale-8 động | ippo-mlp | 41.8 ± 25.0 | 0 / 3 | 3 | 0 | 2.3 |
| scale-8 động | mappo-mlp | 51.0 ± 10.4 | 0 / 3 | 3 | 0 | 6.9 |
| scale-8 động | mappo-gnn | 22.9 ± 10.8 | 0 / 3 | 3 | 0 | 1.2 |

![Validation curves](acceptance-results/learning-curves.png)

Đường validation ngắn không đủ suy ra hội tụ. Learning CSV còn lưu reward, loss, entropy, throughput, thời gian update và bộ nhớ GPU (0 trong lượt CPU). Resume giữ optimizer/RNG nhưng tạo rollout mới; không tuyên bố tiếp tục bitwise.

Chạy mở rộng giữ shield bật: số vi phạm bằng 0 không chứng minh policy tự an toàn. Bế tắc là 30 giây không di chuyển/phục vụ khi còn UAV có đích. Tỷ lệ can thiệp chia cho mọi agent-step. KPI năng lượng, chờ, makespan (chỉ khi completed), unserved, inference và replan latency có trong CSV; không loại các run failed/truncated.

Bản cũ `SMOKE_BENCHMARK.md` thuộc engine/observation cũ và ngân sách khác; không so trực tiếp để tuyên bố cải thiện. NVIDIA chưa được truy cập nên chưa có số đo CUDA.
