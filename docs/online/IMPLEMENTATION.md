# Online Multi-UAV: bản triển khai local v3

## Phạm vi thực sự đã làm

Đây là nguyên mẫu nghiên cứu theo phương án Graph-MAPPO, không phải nghiệm thu toàn bộ kế hoạch 7 ngày. Giữ nguyên simulator/replay v2. Engine v3 chạy riêng tại `core/online`, dùng chung cho training, benchmark và backend.

- Graph lưới 4×4, bước mô phỏng 1 giây, hỗ trợ 2 hoặc 4 UAV; giao diện dùng 4 UAV và 1–20 đơn. Chưa xác nhận mở rộng 8 UAV/50 đơn.
- Bốn pad cách nhau trong cùng khu kho, mỗi UAV có pad riêng. Đây là giả định để tránh các UAV xuất hiện trùng vị trí. Giao hàng xong phải quay về pad và vẫn hiện diện trong kiểm tra khoảng cách.
- Phân đơn greedy tại kho, gom theo sức tải và kiểm tra chi phí tuyến/quay về. Chưa có ALNS hoặc chuyển hàng giữa các UAV.
- Đơn xuất hiện động chỉ được lấy khi UAV ở pad; một UAV có thể thực hiện nhiều chuyến. Không chèn hàng mới lên UAV đang bay.
- Công suất mô phỏng `20 + 8*load_kg + 0.2*speed_mps^2` W, tích phân mỗi bước để tính Wh. Lấy/giao/chờ có tiêu hao; đỗ không tải tắt động cơ. Không phải mô hình pin vật lý đã hiệu chỉnh.
- Mask từng agent và reservation cho tập hành động chung, dùng hàm khoảng cách liên tục từ core cũ. Reservation giữ cả đầu mút cạnh nên khá bảo thủ, có thể gây chờ/bế tắc. Có ghi nhận vi phạm, không tuyên bố đảm bảo an toàn tuyệt đối.
- Sự kiện: thêm đơn, đóng/mở cạnh, giảm tốc từ cạnh tiếp theo. UAV đang vào cạnh trước khi đóng được đi hết cạnh đó.
- FastAPI, API token, origin allowlist, snapshot, WebSocket, pause/resume/stop, export và khôi phục ở trạng thái paused. Lưu file JSON nguyên tử cho local; **chưa phải PostgreSQL**.
- Cesium hiển thị vị trí từng UAV, trạng thái hàng/năng lượng, corridor đóng, hành động đề xuất/thực thi và KPI. Ba nguồn tách biệt: Demo v2, Replay v3 qua file, Live simulation qua backend.

## Chạy local trên Windows

Từ thư mục repo, tạo virtualenv bằng Python 3.12:

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.venv/Scripts/python.exe -m pip install -r requirements-online.txt
node scripts/build.mjs
./scripts/start-local.ps1
```

Mở `http://127.0.0.1:8000/app/simulation.html`. Đọc token từ `runs/service/local-token.txt` và nhập vào ô API token. Token không được đưa vào Git hoặc URL WebSocket. API chạy loopback; không tự mở port ra Internet.

Kết nối chỉ đọc snapshot, không tạo run. Chọn policy, tạo run rồi bấm Chạy. Muốn đổi policy phải kết thúc run trước. Dừng/pause được lưu ngay; khi chạy lưu mỗi 10 sequence, nên nếu tiến trình bị kill có thể mất tối đa 9 bước chưa lưu. Khôi phục không tự tiếp tục và từ chối nếu checksum checkpoint thay đổi.

Vercel chỉ host frontend. Trang HTTPS cần backend HTTPS/WSS và origin được cho phép. Chưa có backend public trong đợt này vì người dùng chọn chuẩn bị backend local.

## Training và checkpoint

Trainer viết trực tiếp bằng PyTorch để dễ kiểm tra, **không phải adapter TorchRL/BenchMARL**. Actor dùng chung tham số; MAPPO critic dùng local state cùng mean/max trạng thái toàn đội, IPPO critic chỉ dùng local state. GNN là attention 2 head giữa UAV trong bán kính 80 m. Trong mô hình này UAV lân cận được phép trao đổi toàn bộ local feature vector; không được diễn giải là policy chỉ nhìn cảm biến vị trí.

Observation `corridor-local-v1`: 12 đặc trưng bản thân/đích/thời gian, cộng 4 slot cạnh × 6 đặc trưng. Action 0 WAIT, 1–4 là thứ tự các node kề tăng dần. UAV trên cạnh hoặc đang phục vụ chỉ có WAIT; WAIT khi đang trên cạnh nghĩa là tiếp tục chuyển động đã cam kết.

GNN hiện dùng đồ thị liên lạc giữa UAV, chưa dùng một encoder đồ thị riêng cho toàn bộ node/cạnh bản đồ hoặc đồ thị dị thể UAV–đơn hàng. Không xem cấu hình này là bằng chứng tổng quát hóa sang bản đồ mới.

PPO dùng rollout on-policy, GAE γ=0.99 λ=0.95, clip=0.2, Adam lr=3e-4, entropy=0.01, 4 epochs, gradient clip=0.5. Log-prob và action lưu cho PPO là **action đề xuất**, lớp sửa hành động là một phần transition của environment. Episode terminated không bootstrap; truncated bootstrap nhưng cắt chuỗi GAE. Bản nhỏ chưa dùng recurrent network, vectorized environments hoặc value normalization.

```powershell
.venv/Scripts/python.exe -m core.online.learning --model mlp --algorithm mappo --seed 1 --updates 30 --output runs/training/mappo-mlp-seed1
.venv/Scripts/python.exe -m core.online.learning --model gnn --algorithm mappo --seed 1 --updates 30 --output runs/training/mappo-gnn-seed1
```

Mỗi folder có `config.json`, `learning.csv`, `last.pt`, `best.pt`, `benchmark.json`. `best.pt` chọn bằng completion trên seed validation 10001–10003; test 20001–20003 chỉ đánh giá sau training. Episode training sau episode đầu dùng seed >=100000. Mỗi checkpoint có observation version, spec, seed và số env steps; backend log SHA-256 của file đã tải. Lượt thử local ngắn chỉ chứng minh training/inference hoạt động, chưa đủ kết luận hội tụ hoặc ưu thế.

Trên máy NVIDIA, cài wheel PyTorch CUDA theo driver từ https://pytorch.org/get-started/locally/ rồi chạy:

```powershell
./scripts/train-nvidia.ps1 -Updates 1000 -Rollout 256
```

Script kiểm tra CUDA, chạy IPPO-MLP/MAPPO-MLP/MAPPO-GNN với 3 seed. Đó là ngân sách khởi đầu, không cam kết thời gian hoặc chất lượng. Simulator hiện thu rollout từng environment nên CPU có thể là nút thắt. Copy checkpoint đã chọn về backend và đặt `UAV_MAPPO_CHECKPOINT`, `UAV_GNN_CHECKPOINT`. Không train khi bấm Chạy trên web.

Máy NVIDIA Linux dùng `python3 -m venv .venv`, cài requirements và wheel CUDA bằng `.venv/bin/python -m pip`, sau đó `bash scripts/train-nvidia.sh 1000 256`. Script Windows/Linux dừng ngay nếu CUDA không khả dụng hoặc một lượt training thất bại. Lệnh này ghi vào các folder training mặc định; hãy sao lưu checkpoint thử local trước khi chạy tiếp. Chưa kiểm thử trên GPU thật vì chưa có máy truy cập.

Kết quả CPU và giới hạn xem [SMOKE_BENCHMARK.md](SMOKE_BENCHMARK.md). Gói local `runs/graph-mappo-local-handoff.zip` chứa checkpoint, cấu hình, learning CSV và báo cáo; giải nén tại root repo để backend tìm được đường dẫn mặc định. Không có API token trong gói. Trang Simulation Lab có nút **Xem replay mẫu** dùng dữ liệu engine đã ghi lại, hoạt động cả khi chưa có backend.

## Dữ liệu v3 và migration

`schemas/v3/run.schema.json` kiểm tra envelope và các record telemetry/state/decision; một số nested object mới chỉ có kiểm tra trường chính, chưa phải contract chặt như v2.

| Nhóm | Nội dung |
|---|---|
| config.fleet | UAV, home pad, capacity_kg, battery_wh, reserve_wh, speed_mps |
| config.orders / snapshot.orders | Đơn, goal, mass_kg, release_time_s, deadline_s, trạng thái, assigned_uav, delivered_at |
| assignments | order_id, uav_id, pickup_node, thời điểm lấy và plan_version |
| trips | ID chuyến, UAV, danh sách đơn, bắt đầu và kết thúc quay về kho |
| plan_versions | Phiên bản, thời điểm và lý do dispatch/sự kiện; chưa có tối ưu lại tuyến toàn cục |
| telemetry | Giữ đúng 7 cột run_id, uav_id, time_s, x, y, z, status |
| vehicle_state | Trạng thái vận hành, energy_wh, load_kg, cargo |
| policy_decisions | Đề xuất, thực thi, lý do can thiệp, UAV và plan_version |
| snapshot | run_id, sequence, sim_time, plan_version, trạng thái phiên, policy/checksum, fleet, orders, KPI |

V3 không giả vờ là v2: UAV đỗ vẫn có telemetry waiting, returning ánh xạ flying ở bảng 7 cột và lưu returning trong vehicle_state. Một UAV có nhiều lần giao hàng; hoàn thành run là tất cả đơn đã giao và đội UAV về pad, không còn quy tắc “một dòng completed cuối mỗi UAV” của v2. Deadline là mềm khi thực thi, có thể giao trễ; greedy chỉ nhận đơn dự kiến kịp hạn. Run có thể truncated/failed/stopped và còn đơn chưa phục vụ.

`on_time_rate` dùng toàn bộ đơn làm mẫu số, gồm đơn được thêm vào run. Makespan chỉ có khi run completed, gồm quay về pad; các run khác có elapsed_s. Vi phạm đếm theo cặp-UAV/bước, không phải số sự cố độc lập. Tỷ lệ can thiệp hiện chia trên tất cả agent-step, kể cả bước bị ép WAIT khi đang bay; phải giữ cùng định nghĩa khi so sánh. Chưa có bộ phát hiện deadlock riêng hoặc đo latency tái tối ưu; timeout không đồng nghĩa đã chứng minh bế tắc.

## Kiểm thử và các phần còn lại

```powershell
.venv/Scripts/python.exe -m unittest discover -s tests
node --test scripts/checks/system.test.mjs scripts/checks/contracts.test.mjs
node scripts/checks/javascript.mjs
```

API test kiểm tra auth, phiên duy nhất, sự kiện, export, khôi phục và stream. Test learning kiểm tra masking và actor không phụ thuộc agent ngoài graph liên lạc. Test engine kiểm tra hàng, năng lượng, trở về kho, thời gian cắt episode, tái lập seed và reservation xung đột.

Còn cần làm trước nghiệm thu nghiên cứu: training dài trên NVIDIA; curriculum và nhiều map; đo đầy đủ ablation/độ phân tán; chỉnh reward/reservation giảm bế tắc; hoàn thiện contract v3; PostgreSQL/migration/backup và backend HTTPS public. Không xem phần public frontend là bằng chứng các phần đó đã triển khai.

Nguồn thiết kế PPO: https://proceedings.neurips.cc/paper_files/paper/2022/file/9c1535a02f0ce079433344e14d910597-Supplemental-Datasets_and_Benchmarks.pdf
