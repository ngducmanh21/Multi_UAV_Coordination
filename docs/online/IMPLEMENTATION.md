# Triển khai, lưu trữ và huấn luyện

Tài liệu kỹ thuật cho backend local, PostgreSQL, gói triển khai và
Simulation Lab. Cài đặt lần đầu và thao tác mở ca nằm trong
[hướng dẫn chạy](../../HOW_TO_RUN.md).

## Ca điều phối

- Tối đa 50 đơn và 3.600 giây mô phỏng mỗi ca. Excel dùng ô giá trị tĩnh,
  tối đa 2 MB. Trường bắt buộc là `order_id`, `pad_code`, `mass_kg`,
  `due_in_min`. Trường bổ sung gồm `pickup_code`, `sku`, `quantity`,
  ba kích thước cm và `priority` (`normal`, `important`, `urgent`).
  File lỗi được báo theo dòng trước khi lưu. Gửi lại cùng mã và dữ liệu gốc
  trong một ca giữ nguyên số đơn. Hạn tính theo thời gian mô phỏng từ lúc
  nhận đơn.
- Kiện tối đa 3 kg và 40 × 30 × 25 cm, cho phép xoay. Hai bãi hẹn phải
  khác nhau. Phân công kiểm tra pin dự trữ, sự cố, bảo trì, tải và hạn giao.
  Đơn chưa có phương án được xét lại khi điều kiện đổi hoặc sau 15 giây
  mô phỏng.
- UAV phục vụ hai giây tại bãi lấy rồi nạp kiện. Sau giao, UAV về hub
  nếu chưa có chuyến tiếp theo. Nếu nhận chuyến trong lúc quay về, UAV
  đổi đích sau cạnh đã cam kết. Pin tăng 0,05 Wh mỗi giây mô phỏng khi
  đỗ đúng ô hub. Đồng hồ chờ đơn khi đội bay đã đỗ và sạc xong.
- Thời tiết bất lợi giữ ca. Mất kết nối chặn UAV và có thể giữ ca đang
  có chuyến. Pin thấp có thể chặn xuất phát. Đóng đoạn thử đặt lại chỗ
  và giữ ca nếu mất tuyến. Sau khi hết nguyên nhân giữ, ca tự tiếp tục.
  Ca được khôi phục hoặc tạm dừng thủ công cần lệnh **Tiếp tục**.
- Trạng thái bảo trì được giữ qua ca kế tiếp. Ca điều phối phiên bản cũ
  có thể đọc và xuất từ lịch sử. [Hướng dẫn thử lỗi và giới hạn nhập](../../scenarios/excel/README.md)

## PostgreSQL, khôi phục và backup

`setup-postgres-local.ps1` lấy binary PostgreSQL Windows, kiểm SHA-256 và
tạo database `uav` với SCRAM ở `127.0.0.1:55432`. Script giữ cluster đã có
và chạy PostgreSQL local. Chuỗi kết nối và dữ liệu nằm trong `runs/`.

`DATABASE_URL` bật PostgreSQL, yêu cầu `UAV_API_TOKEN` environment. Migration có version/checksum và transaction lock. Tables: runs/active, telemetry đúng 7 cột, orders, fleet; records JSONB cho state/decision/event/assignment/trip/plan. Full engine snapshot trong payload phục vụ khôi phục.

Snapshot và luồng dữ liệu cùng transaction. Advisory lock giữ suốt đời service, chỉ một worker/replica được sở hữu DB. Snapshot sequence cũ không ghi đè mới. Mất DB/lease thì pause và health lỗi. Token qua Bearer HTTP/message WS đầu tiên; kiểm tra origin, không dùng URL/localStorage để chứa token.

Lưu mỗi 10 sequence khi chạy, ngay khi pause/event/stop; crash có thể mất tối đa 9 bước chưa ghi. Restore kiểm tra engine/fleet/clock/cargo/overload/số hữu hạn/hash checkpoint. Run hoạt động về paused; terminal giữ ended. Không tự resume. Snapshot không tương thích vẫn giữ để replay/export.

```powershell
$env:DATABASE_URL = (Get-Content runs/service/database-url.txt -Raw).Trim()
.venv/Scripts/python.exe scripts/database.py backup --file runs/backups/uav.dump --pg-bin runs/tools/pgsql/bin
# Đặt DATABASE_URL sang DB RỖNG riêng trước khi restore.
.venv/Scripts/python.exe scripts/database.py restore --file runs/backups/uav.dump --pg-bin runs/tools/pgsql/bin
```

Restore một transaction, không `--clean`/DROP. Không restore vào DB đang vận hành. Công cụ/diễn tập có sẵn, chưa tự lập lịch backup ngoài máy. Lịch sử JSON cũ còn trong `runs/service`, không bị tự xóa/nhập thành active PostgreSQL run.

## API và contract

- `GET /health` kiểm tra dịch vụ và lưu trữ.
- `/api/operations/status` đọc trạng thái ca. `/api/operations/map` đọc vị
  trí, trạng thái và nhật ký tăng dần cho Live Map. System đọc JSON đầy đủ ở
  `/api/operations/{run_id}/export`. Các thao tác nhập, mở ca và xử lý sự cố
  nằm trong nhóm route `/api/operations/`.
- Simulation Lab dùng `/api/system`, `/api/policies`, `/api/scenarios`,
  `/api/scenarios/preview`, `/api/runs`, `/api/control/`, `/api/events`,
  `/api/snapshot`, `/api/export` và WebSocket `/api/stream`. Các route run
  theo ID hỗ trợ xuất kết quả và khôi phục phiên tương thích.
- Với backend từ xa hoặc Docker, dùng token xác thực. Native Windows
  cho phép Live Map/System dùng nhóm API điều phối cùng origin trên
  loopback. Simulation Lab luôn dùng xác thực.

JSON Schema tại [`schemas/v3/run.schema.json`](../../schemas/v3/run.schema.json).
Validator Python kiểm tra tham chiếu, thứ tự mẫu, vị trí cuối và dữ liệu tải.
Pin và kiện nằm trong `vehicle_state`. Bảng vị trí vẫn giữ bảy cột. Frontend
kiểm tra v3 trước khi hiển thị replay và có adapter hồi quy cho v2.

## Docker/HTTPS và rollback

Copy `.env.example` thành `.env`, tạo password/token ngẫu nhiên URL-safe và đặt `UAV_CODE_REVISION` bằng commit build. Git/Docker bỏ qua `.env`.

```sh
docker compose up -d --build db api
```

Dockerfile build frontend từ source, cài dependency khóa version và chứa checkpoint cố định. Compose pin tag PostgreSQL/Python/Node/Caddy; khi phát hành ghi digest image đã build để rollback, không xem tag là immutable. Giữ image/checkpoint cũ; chỉ restore snapshot tương thích, không sửa migration đã áp dụng.

Khi có server/domain, trỏ DNS, đặt UAV_DOMAIN/UAV_ORIGINS rồi `docker compose --profile https up -d`. Caddy reverse proxy HTTPS/WSS; profile HTTPS mới mở 80/443. `render.yaml` là phương án Render service+PostgreSQL, chưa tạo trên tài khoản nào; người vận hành cần chọn plan có chi phí trước deploy.

Vercel chỉ frontend/replay. Trang HTTPS cần backend HTTPS/WSS; live local mở từ localhost. Native PostgreSQL được kiểm thử; public TLS/NVIDIA chưa chạy do chưa có hạ tầng truy cập.

## Simulation Lab trên Windows

Hoàn tất [thiết lập local](../../HOW_TO_RUN.md#1-khởi-động-trên-windows) trước.
Cài PyTorch cho suy luận policy hoặc huấn luyện. Ví dụ cài CPU:

```powershell
.venv/Scripts/python.exe -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
```

Mở [Simulation Lab](http://127.0.0.1:8000/app/simulation.html), nhập token từ
`runs/service/local-token.txt` và chọn **Kết nối**. Có thể kiểm tra thiết lập
bằng `./scripts/start-local.ps1 -JsonOnly`. Nếu môi trường `.venv` không còn
trỏ đến Python gốc, chạy `python -m venv --upgrade .venv` với Python 3.12 rồi
kiểm tra lại dependencies.

## Diễn tập trong Simulation Lab

1. Chọn Grid, 4 UAV, 12 đơn, ALNS, Heuristic; tạo phiên rồi Chạy.
2. Thêm đơn, đóng corridor hợp lệ, giảm tốc một UAV; theo dõi đơn chưa giao, hàng/năng lượng, hành động bị sửa và lý do thất bại.
3. Tạm dừng và tải kết quả v3. Lịch sử phiên cho phép lấy replay hoặc khôi phục; phải kết thúc phiên hiện tại trước khi khôi phục phiên khác.
4. Chọn MAPPO/Graph-MAPPO để kiểm tra checkpoint có SHA-256 thực. Tải lại trang chỉ lấy snapshot và nối stream, không tạo run mới.

`scripts/verify-live.py` diễn tập API tương đương, chỉ bắt đầu khi không có phiên hoạt động: sự kiện tại snapshot đầu tiên sau mốc 15/25/35s, kiểm tra export/WS/checkpoint, để một phiên GNN tạm dừng để thử restart. Không xóa phiên người dùng.

Replay có thanh tua trên bản đồ. KPI là tổng kết toàn run; vị trí/đơn/log theo thời điểm chọn. Live nội suy 150 ms giữa các mẫu đã nhận, không thay trạng thái chuẩn backend. Mất kết nối được ghi rõ là snapshot cũ.

## Engine nghiên cứu corridor-4

`core/online/environment.py` dùng chung train/evaluate/API, engine `corridor-4`. Grid/Detour có tối đa 4 cạnh/node; hỗ trợ 2/4/8 UAV và 1–50 đơn ban đầu. Mỗi UAV có pad riêng trong kịch bản nghiên cứu; pad đang đỗ vẫn tham gia kiểm tra khoảng cách. Đơn được lấy tại bãi home và giao ở bãi đích.

ALNS khởi tạo greedy insertion, random/late-order removal, cheapest feasible insertion, trọng số operator thích nghi và simulated annealing, giữ best qua 48 lượt. Mục tiêu ưu tiên số đơn nhận rồi quãng đường, với tải/deadline/năng lượng/quay về. Chỉ đơn chưa lấy được phân công lại. Hàng onboard chỉ đổi thứ tự giao tại nút quyết định; không đổi chủ hoặc cạnh đang bay. Đây không phải chứng minh tối ưu toàn cục.

Công suất gần đúng `20 + 8*load_kg + 0.2*speed_mps²` W; bay/chờ/lấy/giao tiêu hao, đỗ không tải tắt động cơ. Giảm tốc áp dụng từ cạnh tiếp theo, giữ tốc độ/công suất cạnh cam kết. Mask kiểm tra cạnh và chi phí quay về, nhưng policy chờ lâu vẫn có thể cạn pin. Không phải mô hình pin vật lý hiệu chỉnh.

Shield kiểm tra chuyển động liên tục, giữ endpoint cạnh cam kết, sửa tập hành động rồi kiểm tra lại. Bế tắc: 30 giây không có chuyển động/phục vụ khi còn UAV có đích, ghi event và failed/deadlock. Hết horizon là truncated. UAV tiếp tục hiện diện sau giao; mọi thất bại được giữ.

## MARL và training

Observation `corridor-local-v2`: 40 số, gồm 12 đặc trưng bản thân/đích/deadline, 4 cạnh × 6 đặc trưng, vận tốc x/y/z và độ cao. Action WAIT hoặc slot 1–4 theo ID node kề tăng dần. Khi bay/phục vụ chỉ WAIT, tiếp tục chuyển động cam kết.

Actor dùng chung MLP hoặc Graph Attention 2 head, hidden 64. UAV trong bán kính 80 m trao đổi local features; cạnh ứng viên nằm trong observation. Không phải graph dị thể toàn bản đồ. MAPPO critic nhận local + mean/max toàn đội; IPPO critic chỉ local. Actor không nhận global critic features.

Trainer PPO PyTorch trực tiếp thay adapter TorchRL/BenchMARL được gợi ý. GAE .99/.95, PPO clip .2, Adam 3e-4, 4 epochs, entropy .01, grad clip .5. Giữ action đề xuất và log-prob; shield là transition. Actor loss chỉ tính khi có nhiều action hợp lệ; critic học mọi bước. Truncated bootstrap nhưng cắt GAE, terminated không bootstrap; có test riêng.

Reward: +5/giao, +.1/tiến gần theo đơn vị 40m, −.02/agent-giây chờ, −1/Wh, −.01/đơn trễ mỗi bước, −10/failure, −1/deadlock. Đổi qua `--reward-json`; config/checkpoint lưu đầy đủ trọng số.

```powershell
.venv/Scripts/python.exe -m core.online.learning --model gnn --algorithm mappo --updates 100 --rollout 128 --num-envs 4 --processes --curriculum-updates 25 --output runs/my-training
.venv/Scripts/python.exe -m core.online.learning --model gnn --algorithm mappo --updates 200 --rollout 128 --num-envs 4 --processes --curriculum-updates 25 --resume runs/my-training/last.pt --output runs/my-training
```

CPU workers giữ environment riêng, inference batch ở trainer. Curriculum 2→số UAV đích chuyển giữa update, không trộn kích thước agent trong rollout. Resume giữ optimizer và RNG CPU/Python nhưng tạo rollout mới; không phải tiếp tục bitwise. Dùng cùng cấu hình khi resume; GPU RNG và trạng thái rollout không được lưu để tái lập từng bit.

Mỗi folder chứa config, source snapshot, learning.csv, last.pt có optimizer, best.pt chọn bằng validation và benchmark. CSV ghi reward/loss/entropy, throughput, update time, GPU peak MB và validation. Tách seed training, validation và đối chứng theo [CORE_V4.md](CORE_V4.md#huấn-luyện-và-tương-thích).

Trên NVIDIA, cài CUDA wheel theo driver từ PyTorch chính thức rồi:

```powershell
./scripts/train-nvidia.ps1 -Updates 1000 -Rollout 256 -NumEnvs 16
```

Linux: `bash scripts/train-nvidia.sh 1000 256 16` sau khi tạo `.venv` và cài dependencies/CUDA wheel. Script dừng nếu CUDA không có; không tự lùi CPU. Suite IPPO/MAPPO/GNN × 3 seed, curriculum 2→4, lưu `runs/nvidia-training`. Ngân sách 1000×256×16 = 4.096.000 env-step/seed; giảm worker nếu CPU/RAM nghẽn. Chưa có số đo GPU thật.

Tái tạo CPU pilot và báo cáo:

```powershell
.venv/Scripts/python.exe -m pip install -r requirements-analysis.txt
.venv/Scripts/python.exe scripts/experiment-suite.py --updates 12 --rollout 64 --num-envs 4
.venv/Scripts/python.exe scripts/acceptance-report.py
```

CPU pilot: 3.072 env-step/seed, 3 seed/phương pháp. ALNS, Detour, 8 UAV/50 đơn là thăm dò với training seed 1 cố định, không phải kết luận tổng quát hóa. Báo cáo cũ thuộc engine/observation khác được giữ riêng, không so trực tiếp.

## Checkpoint cố định

`models/mappo.pt`, `models/gnn-mappo.pt` chứa trọng số suy luận đã train, không có optimizer; manifest ghi hash đóng gói và hash nguồn. Seed 1 được chọn cố định, best checkpoint theo validation, không chọn seed bằng test. Backend kiểm tra hash rồi mới tải. Override bằng `UAV_MAPPO_CHECKPOINT`/`UAV_GNN_CHECKPOINT` hoặc đóng gói release mới.

Checkpoint v1 vẫn đọc qua adapter lấy 36 features đầu; không coi là đã học vận tốc mới. Engine và policy ghi observation version riêng. Không resume optimizer v1 bằng trainer v2; snapshot engine cũ chỉ replay, không tiếp tục bằng engine mới.

## Tái lập kết quả và tạo gói local

Chi tiết thuật toán, giới hạn và tương thích: [CORE_V4.md](CORE_V4.md).
Snapshot cũ chỉ replay; checkpoint inference/resume phải cùng engine corridor-4.
Lịch nhận chuyến đã tính WAIT theo reservation và dự phòng 30 giây hover.
Pad riêng không dùng làm tuyến quá cảnh. Map 8 UAV mặc định chỉ nhận 4 chuyến
hoạt động đồng thời; giới hạn được lưu trong config và hiện trên Simulation Lab.

Tái lập lượt CPU hiện hành (ba phương pháp × ba seed):

```powershell
.venv/Scripts/python.exe scripts/experiment-suite.py --updates 24 --rollout 64 --num-envs 2 --processes --warmstart-episodes 12 --output runs/acceptance-corridor4-final
.venv/Scripts/python.exe scripts/acceptance-report.py --input runs/acceptance-corridor4-final
```

Không ghi đè kết quả đang chạy. Dùng output mới khi thử budget khác.
Có thể chia `--methods ippo-mlp` / `mappo-mlp` / `mappo-gnn`, `--seeds 1 2 3`.
Seed khởi tạo actor và seed PPO độc lập với validation/test; chi phí behavior
cloning được báo riêng, không giấu trong ngân sách PPO.

CLI training và suite bật sự kiện động theo seed. `--no-dynamic-training` của
CLI dùng cho đối chứng tĩnh. NVIDIA wrappers dùng warmstart 12 episodes mặc định,
có thể đổi tham số thứ tư hoặc `-WarmstartEpisodes`; chưa có số đo GPU thực.

Sau `verify-live.py`, dừng/khởi động lại backend do mình quản lý rồi chạy
`python scripts/verify-recovery.py`. Script xác minh cùng run/checkpoint,
vị trí/năng lượng/hàng, trạng thái paused trước resume và ghi cả kết quả thất bại
nếu policy không hoàn tất. Không gọi model tốt hơn baseline chỉ vì API hoạt động.

Tạo gói local từ commit đã kiểm tra:

```powershell
git archive --format=zip --output=runs/multi-uav-corridor4-local.zip HEAD
```

Gói gồm code, schema, checkpoint, frontend, Docker/Compose và hướng dẫn.
Không chứa secrets, database, venv, raw model hoặc dependencies tải về.

## Kiểm tra

```powershell
.venv/Scripts/python.exe -m unittest discover -s tests
node --test scripts/checks/contracts.test.mjs scripts/checks/system.test.mjs
node scripts/checks/javascript.mjs
```

Đặt UAV_TEST_DATABASE_URL tới DB kiểm thử để chạy test PostgreSQL; thiếu biến thì test DB skip. CI có PostgreSQL riêng, test engine/API/contracts/GAE, curriculum/process workers/resume và container đóng gói.

Nguồn: [PostgreSQL Windows](https://www.postgresql.org/download/windows/), [Psycopg transactions](https://www.psycopg.org/psycopg3/docs/basic/transactions.html), [Render Blueprint](https://render.com/docs/blueprint-spec), [PyTorch setup](https://pytorch.org/get-started/locally/).
