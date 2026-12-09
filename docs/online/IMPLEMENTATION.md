# Multi-UAV: local, NVIDIA và gói triển khai


## Vận hành với đơn nhập thật trên ứng dụng

Mở `http://127.0.0.1:8000/app/` sau khi chạy backend. Dùng API token local
để kết nối và chọn **Mở ca điều phối**. Ca mới có bốn UAV tại một hub,
mỗi chiếc đỗ tại một ô sạc có hành lang đứng riêng. Bãi `P-HUB` là điểm
hẹn kiện mặc định và nằm cạnh cụm ô sạc.

1. Trong **Missions**, tạo thủ công hoặc nhập Excel. Bốn cột bắt buộc là
   `order_id`, `pad_code`, `mass_kg`, `due_in_min`. Các cột bổ sung là
   `pickup_code`, `sku`, `quantity`, `length_cm`, `width_cm`, `height_cm`,
   `priority` (`normal`, `important`, `urgent`). Tải mẫu để tra mã điểm hẹn.
   Excel tối đa 2 MB, 50 đơn và dùng ô giá trị tĩnh. Giao diện báo lỗi theo
   dòng trước khi lưu cả lô. Gửi lại cùng mã và dữ liệu gốc trong ca không
   tạo trùng. Hạn giao tính từ lúc nhận đơn theo đồng hồ mô phỏng.
2. Backend kiểm tra kiện đã đóng gói (tối đa 3 kg, 40 × 30 × 25 cm, cho
   phép xoay), hai điểm hẹn khác nhau, tải, bảo trì, sự cố, pin dự trữ và
   thời hạn. Với ca đang chạy, thuật toán tham lam xét đơn theo mức ưu tiên,
   sau đó đến hạn giao và thứ tự nhận. Trong tập UAV khả dụng, thuật toán
   chọn theo ETA, năng lượng và quãng đường. Chi phí gồm bay rỗng tới điểm
   lấy, giao kiện và quay về hub. Tuyến của từng đơn phải qua kiểm tra an
   toàn và được đặt chỗ trước khi xét đơn tiếp theo. Đơn chưa có phương án
   tiếp tục chờ với lý do trong **Cảnh báo** và **Nhật ký**. Backend xét
   lại hàng đợi sau khi điều kiện thay đổi, đồng thời kiểm tra định kỳ mỗi
   15 giây mô phỏng.
3. UAV hạ tại bãi lấy, phục vụ hai giây mô phỏng rồi nạp kiện. Hệ thống
   tự lưu biên nhận giả lập khi UAV đặt kiện tại đúng bãi giao. UAV về ô
   được giao nếu chưa có chuyến tiếp theo. Khi nhận chuyến trong lúc
   quay về, UAV đổi đích sau cạnh đã cam kết. Pin chỉ tăng khi UAV đỗ
   đúng ô hub, với tốc độ 0,05 Wh mỗi giây mô phỏng tới mức đầy.
4. Trên Live Map, thanh chỉ số và tab **Metrics** dùng số liệu của ca.
   Trang **System** có điều khiển ca, 10 KPI, đội bay và biểu đồ 300 giây
   gần nhất. Chọn UAV để xem pin, độ cao, tốc độ, tải, khoảng cách tới
   UAV gần nhất, lệnh điều hướng, điểm kế tiếp và ETA.
   **Cảnh báo** phân biệt chờ lượt đặt chỗ, hành động dự kiến bị sửa để
   giữ khoảng cách, khoảng cách tiếp cận gần và vi phạm đã đo được.
   Cảnh báo đang mở hiển thị UAV liên quan và thời điểm cập nhật.
   **Nhật ký** có bộ lọc và ghi cả mốc mở lẫn hết cảnh báo.
5. Đặt bảo trì khi UAV ở bãi, tạo và xử lý sự cố trong **System**.
   Thời tiết bất lợi giữ ca. Mất kết nối chặn UAV và giữ ca nếu đang
   có chuyến. Pin thấp có thể chặn xuất phát. Đóng đoạn hành lang lập lại
   đặt chỗ và giữ ca nếu mất tuyến. Ca tự chạy tiếp sau khi hết sự cố
   gây giữ ca. Ca tạm dừng thủ công hoặc sau khôi phục cần **Tiếp tục**.
6. **System** hiển thị tỷ lệ đúng hạn, thời gian giao, năng lượng, thời
   gian chờ và vi phạm khoảng cách. Chờ UAV về hub trước khi kết thúc ca.
   Đơn còn ở hàng đợi được ghi hủy khi kết thúc ca thủ công.

Ca lưu vào PostgreSQL mặc định trên máy hiện tại. Mỗi ca nhận tối đa 50
đơn và chạy tối đa 3.600 giây mô phỏng. Đồng hồ chờ đơn khi đội bay đã đỗ
và hoàn tất sạc. Ca kế tiếp giữ cấu hình bảo trì. Ca khôi phục ở trạng
thái tạm dừng. Ca điều phối phiên bản trước có thể đọc và xuất từ lịch sử.
Chức năng nghiên cứu vẫn ở Simulation Lab hoặc `system.html?archive=1`.

Ứng dụng nhận và lưu các đơn do người vận hành nhập. Chuyển động UAV
được sinh bởi core mô phỏng. Vercel cần một backend HTTPS tương thích để
nhận đơn từ mạng ngoài, còn bản local kết nối thẳng backend local.

Triển khai theo `Phuong_an_Multi_UAV_Graph_MAPPO_7_ngay.docx`. Phạm vi người dùng chốt: hoàn thiện local với PostgreSQL và chuẩn bị gói triển khai; chưa có quyền truy cập NVIDIA hoặc backend public. Vercel phục vụ frontend/replay, không giả làm backend live.

Xem [đối chiếu yêu cầu](ACCEPTANCE.md) và [kết quả đo](ACCEPTANCE_RESULTS.md). Checkpoint là thử nghiệm CPU, chưa hội tụ và chưa tốt hơn heuristic.

## Chạy local Windows

Từ root repo, Python 3.12 và Node >=22.17:

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.venv/Scripts/python.exe -m pip install -r requirements-online.txt
npm ci
npm run build
./scripts/setup-postgres-local.ps1
./scripts/start-local.ps1
```

Script PostgreSQL tải binary EDB được trang PostgreSQL chính thức liên kết, kiểm tra SHA-256, khởi tạo database `uav` với SCRAM và chỉ nghe `127.0.0.1:55432`. Không cài Windows service. Cluster đã có được giữ nguyên dữ liệu/mật khẩu. Dữ liệu và secrets trong `runs/` bị Git bỏ qua.

Mở `http://127.0.0.1:8000/app/simulation.html`, nhập token từ `runs/service/local-token.txt` rồi Kết nối. Chuỗi DB ở `runs/service/database-url.txt`; không gửi hai file này vào chat/Git. Thử bằng JSON: `./scripts/start-local.ps1 -JsonOnly`.

Nếu Codex cập nhật runtime và `.venv` mất Python gốc, dùng Python 3.12 hiện có chạy `python -m venv --upgrade .venv` rồi kiểm tra/cài lại requirements. Không hardcode WindowsApps của một máy vào repo.

## Diễn tập website

1. Chọn Grid, 4 UAV, 12 đơn, ALNS, Heuristic; tạo phiên rồi Chạy.
2. Thêm đơn, đóng corridor hợp lệ, giảm tốc một UAV; theo dõi đơn chưa giao, hàng/năng lượng, hành động bị sửa và lý do thất bại.
3. Tạm dừng và tải kết quả v3. Lịch sử phiên cho phép lấy replay hoặc khôi phục; phải kết thúc phiên hiện tại trước khi khôi phục phiên khác.
4. Chọn MAPPO/Graph-MAPPO để kiểm tra checkpoint có SHA-256 thực. Tải lại trang chỉ lấy snapshot và nối stream, không tạo run mới.

`scripts/verify-live.py` diễn tập API tương đương, chỉ bắt đầu khi không có phiên hoạt động: sự kiện tại snapshot đầu tiên sau mốc 15/25/35s, kiểm tra export/WS/checkpoint, để một phiên GNN tạm dừng để thử restart. Không xóa phiên người dùng.

Replay có thanh tua trên bản đồ. KPI là tổng kết toàn run; vị trí/đơn/log theo thời điểm chọn. Live nội suy 150 ms giữa các mẫu đã nhận, không thay trạng thái chuẩn backend. Mất kết nối được ghi rõ là snapshot cũ.

## Engine, phân công và năng lượng

`core/online/environment.py` dùng chung train/evaluate/API, engine `corridor-4`. Grid/Detour có tối đa 4 cạnh/node; hỗ trợ 2/4/8 UAV và 1–50 đơn ban đầu. Mỗi UAV có pad riêng trong khu kho; pad đang đỗ vẫn tham gia kiểm tra khoảng cách. Đơn chỉ được lấy ở kho; điểm giao không phải pad kho.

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

Mỗi folder chứa config, source snapshot, learning.csv, last.pt có optimizer, best.pt chọn bằng validation và benchmark. CSV ghi reward/loss/entropy, throughput, update time, GPU peak MB và validation. Training seed tách khỏi validation 10001–10003, test 20001–20003.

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

## PostgreSQL, khôi phục và backup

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

- Public `GET /health`; authenticated `/api/system`, `/api/policies`, `/api/scenarios`.
- `POST /api/scenarios/preview`: sinh config, chưa tạo run.
- `POST /api/runs`: seed/uavs/orders/map_id/dispatcher/policy/horizon_s.
- `GET /api/runs`, `GET /api/runs/{id}/export`, `POST /api/runs/{id}/restore`.
- `POST /api/control/start|pause|resume|stop`, `POST /api/events`.
- `GET /api/snapshot`, `/api/export`; `WS /api/stream`.

Thông điệp có run_id/sim_time/sequence/plan_version/failure_reason/checksum. JSON Schema tại `schemas/v3/run.schema.json`; Python cross-record validator kiểm tra ID, mẫu, vị trí cuối, tải/hàng. Frontend kiểm tra replay trước render. Energy/load/cargo ở vehicle_state; telemetry vẫn 7 cột. V2/demo cũ giữ adapter và regression tests riêng.

## Docker/HTTPS và rollback

Copy `.env.example` thành `.env`, tạo password/token ngẫu nhiên URL-safe và đặt `UAV_CODE_REVISION` bằng commit build. Git/Docker bỏ qua `.env`.

```sh
docker compose up -d --build db api
```

Dockerfile build frontend từ source, cài dependency khóa version và chứa checkpoint cố định. Compose pin tag PostgreSQL/Python/Node/Caddy; khi phát hành ghi digest image đã build để rollback, không xem tag là immutable. Giữ image/checkpoint cũ; chỉ restore snapshot tương thích, không sửa migration đã áp dụng.

Khi có server/domain, trỏ DNS, đặt UAV_DOMAIN/UAV_ORIGINS rồi `docker compose --profile https up -d`. Caddy reverse proxy HTTPS/WSS; profile HTTPS mới mở 80/443. `render.yaml` là phương án Render service+PostgreSQL, chưa tạo trên tài khoản nào; người vận hành cần chọn plan có chi phí trước deploy.

Vercel chỉ frontend/replay. Trang HTTPS cần backend HTTPS/WSS; live local mở từ localhost. Native PostgreSQL được kiểm thử; public TLS/NVIDIA chưa chạy do chưa có hạ tầng truy cập.

## Kiểm tra

```powershell
.venv/Scripts/python.exe -m unittest discover -s tests
node --test scripts/checks/contracts.test.mjs scripts/checks/system.test.mjs
node scripts/checks/javascript.mjs
```

Đặt UAV_TEST_DATABASE_URL tới DB kiểm thử để chạy test PostgreSQL; thiếu biến thì test DB skip. CI có PostgreSQL riêng, test engine/API/contracts/GAE, curriculum/process workers/resume và container đóng gói.

Nguồn: [PostgreSQL Windows](https://www.postgresql.org/download/windows/), [Psycopg transactions](https://www.psycopg.org/psycopg3/docs/basic/transactions.html), [Render Blueprint](https://render.com/docs/blueprint-spec), [PyTorch setup](https://pytorch.org/get-started/locally/).

## Engine hiện hành và tái lập kết quả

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
