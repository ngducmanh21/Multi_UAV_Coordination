# Multi UAV Coordination

**Bản online hiện hành:** engine corridor-4, Greedy/ALNS + reservation theo thời gian, IPPO/MAPPO/Graph-MAPPO, API/WebSocket và PostgreSQL local. Bắt đầu từ [hướng dẫn chạy local](docs/online/IMPLEMENTATION.md), [thiết kế core](docs/online/CORE_V4.md), [đối chiếu DOCX](docs/online/ACCEPTANCE.md) và [kết quả đo](docs/online/ACCEPTANCE_RESULTS.md). Các mục baseline bên dưới giữ cho hồi quy v1/v2.

**Campus 3D từ model nguồn của trường:** mở `/campus.html` hoặc mục Campus 3D
trên dashboard. [Nguồn dữ liệu và cách build model](docs/data/CAMPUS_3D.md).
[Bản mở rộng và mạng hành lang](docs/data/CAMPUS_AIRSPACE.md): 23 khối chức năng,
23 bãi đỗ dưới đất, 78 vật cản mới, 3 vùng cấm, các tầng bay 35/65/105 m mô phỏng.

**Campus và quản lý multi-UAV đã dùng chung dữ liệu:** trang chính mở replay core campus; Simulation Lab và Live Map kết nối backend dùng cùng graph, bãi đỗ, vật cản và vùng cấm. Xem [hướng dẫn tích hợp campus](docs/online/CAMPUS_INTEGRATION.md). Campus hỗ trợ heuristic và [Graph-MAPPO riêng](docs/online/CAMPUS_LEARNING.md), không dùng checkpoint grid.

**Dành cho phiên làm việc mới:** đọc [AGENTS.md](AGENTS.md),
[instructions](docs/project/INSTRUCTIONS.md), [rules](docs/project/RULES.md)
và [trạng thái bàn giao](docs/project/SESSION_STATE.md) trước khi sửa project.

**Hợp đồng dữ liệu v2.0:** [dictionary và hướng dẫn chuyển đổi](docs/data/SCHEMA_V2.md), [JSON Schemas](schemas/v2/), [kịch bản mẫu](scenarios/examples/small-campus-v2.json), [kết quả mẫu](tests/fixtures/run-v2.json). Python nhận scenario v1/v2 và xuất run v2; telemetry giữ nguyên bảy cột. Mục kiến trúc/schema bên dưới mô tả baseline ban đầu; tài liệu v2 có quy ước hiện hành.

**Flight Corridors and Multi-UAV Coordination** — khung mã nguồn cho nghiên cứu thiết kế hành lang bay và điều phối đa UAV trong môi trường mô phỏng.

Repo này là nền tảng để nhóm chia việc, thống nhất dữ liệu và ghép các module. Phạm vi hiện tại là **nguyên mẫu mô phỏng end-to-end trên local, kèm frontend/replay trên Vercel**. Chưa phải hệ thống điều hành UAV thật hoặc sản phẩm nghiên cứu hoàn chỉnh.

## Mục lục

1. [Phạm vi và trạng thái](#1-phạm-vi-và-trạng-thái)
2. [Cài đặt và chạy từ đầu](#2-cài-đặt-và-chạy-từ-đầu)
3. [Cấu trúc thư mục](#3-cấu-trúc-thư-mục)
4. [Kiến trúc và hợp đồng module](#4-kiến-trúc-và-hợp-đồng-module)
5. [Dữ liệu và hệ tọa độ](#5-dữ-liệu-và-hệ-tọa-độ)
6. [Cấu hình kịch bản](#6-cấu-hình-kịch-bản)
7. [Quy tắc điều phối](#7-quy-tắc-điều-phối)
8. [Kết quả và cách đọc](#8-kết-quả-và-cách-đọc)
9. [Kiểm thử và CI](#9-kiểm-thử-và-ci)
10. [Quy trình phát triển nhóm](#10-quy-trình-phát-triển-nhóm)
11. [Quản lý dữ liệu lớn](#11-quản-lý-dữ-liệu-lớn)
12. [Khắc phục lỗi](#12-khắc-phục-lỗi)
13. [Giới hạn và lộ trình](#13-giới-hạn-và-lộ-trình)
14. [Tài liệu và giấy phép](#14-tài-liệu-và-giấy-phép)

## 1. Phạm vi và trạng thái

Không có UAV thật gửi dữ liệu về trung tâm. “Dữ liệu gửi về” trong đề tài là bảng vị trí theo thời gian do Python sinh ra. CesiumJS đọc kết quả đó để hiển thị lại trên trình duyệt.

| Hạng mục | Trạng thái hiện tại |
|---|---|
| Engine online | reset/step chung train/API, corridor-4, đơn động, nhiều chuyến, pin/tải/đỗ |
| Phân đơn và lập lịch | Greedy/ALNS, A* node/tick, lịch chờ/quay về, admission capacity |
| Điều phối | Heuristic joint beam hoặc policy IPPO/MAPPO/Graph-MAPPO; mask + joint shield |
| Dữ liệu | Telemetry 7 cột, schema v3 và validator, giữ replay v2 |
| Backend | FastAPI/WebSocket, auth/origin, PostgreSQL, history/paused recovery/backup |
| Frontend | Dashboard, System, Simulation Lab, Campus 3D; demo/replay/live tách nguồn |
| Mô hình UTC | GLB từ FBX người dùng, chưa georeference/collision cho core |
| Training | CPU thực, checkpoint thực, nhiều seed; kết quả và giới hạn trong báo cáo |
| NVIDIA / backend public | Có bộ chạy và gói triển khai; chưa có hạ tầng để thực thi |
| UAV thật / PX4 | Ngoài phạm vi đợt mô phỏng này |

Không cần mô hình nội thất LOD 300 cho nhiệm vụ bay ngoài trời. AirSim và AirMap không nằm trong stack của repo.

## 2. Cài đặt và chạy baseline v1/v2

Để chạy **bản online theo DOCX**, dùng [IMPLEMENTATION.md](docs/online/IMPLEMENTATION.md). Các lệnh trong mục này chỉ dành cho baseline file tĩnh.

### Yêu cầu

- Git để clone và quản lý thay đổi.
- Python **3.10 trở lên**. Baseline dùng standard library; bản online cần Python 3.12, requirements-online.txt và PyTorch theo hướng dẫn riêng.
- Node.js **22.17.0 trở lên**, kèm npm, theo yêu cầu của CesiumJS đang khóa phiên bản.
- Trình duyệt hỗ trợ WebGL.
- Internet khi clone/cài npm. Sau khi cài, viewer dùng Cesium và dữ liệu cục bộ; không cần token Cesium ion.

Các lệnh dưới đây chạy tại **thư mục gốc repo**, không phải bên trong `core/` hoặc `web/`.

### Linux / macOS

```bash
git clone https://github.com/ngducmanh21/Multi_UAV_Coordination.git
cd Multi_UAV_Coordination
python3 --version
node --version
npm ci
python3 -m unittest discover -s tests
python3 -m core --scenario scenarios/examples/small-campus.json --run-id demo-001
npm start
```

Nếu đã có repo trên máy, vào thư mục hiện có thay vì clone đè. Hướng dẫn clone giả định bộ khung đã được push; nếu repo remote còn trống, dùng bản local được bàn giao.

### Windows / PowerShell

```powershell
git clone https://github.com/ngducmanh21/Multi_UAV_Coordination.git
cd Multi_UAV_Coordination
npm ci
py -3 -m unittest discover -s tests
py -3 -m core --scenario scenarios/examples/small-campus.json --run-id demo-001
py -3 -m http.server 4180 --bind 127.0.0.1
```

`npm start` dùng Node.js trên cả Windows, Linux và macOS. Lệnh `py -3 -m http.server` phía trên vẫn có thể dùng thay thế.

### Mở giao diện

Mở **http://127.0.0.1:4180/web/**.

- **Phát / Dừng:** chạy hoặc dừng đồng hồ phát lại.
- **Về đầu:** trở về giây 0 và dừng.
- **Timeline:** chọn thời điểm cần xem.
- Kéo/zoom để quan sát các khối vật cản và UAV.

Server chỉ phục vụ file tĩnh ở loopback. Cách mở baseline này không khởi động backend. API/WebSocket/PostgreSQL có trong bản online; không gửi lệnh đến UAV thật. Không mở HTML trực tiếp bằng `file://` vì ES modules và fetch cần HTTP.

Dùng `Ctrl+C` trong terminal để dừng server. Không có bước build frontend; các ES module được trình duyệt tải trực tiếp.

### Chạy lại với run mới

```bash
python3 -m core --scenario scenarios/examples/small-campus.json --run-id demo-002
```

Sau đó tải lại trang. Không dùng lại ID đã tồn tại: CLI chủ động báo lỗi để bảo vệ kết quả cũ. ID chỉ gồm chữ ASCII, chữ số, `-`, `_`.

## 3. Cấu trúc thư mục

```text
Multi_UAV_Coordination/
├── core/
│   ├── __init__.py
│   ├── __main__.py              # Entry point ổn định: python -m core
│   ├── application/
│   │   └── cli.py               # Đọc file, ghép pipeline, lưu run
│   ├── validation/
│   │   └── scenario.py          # Kiểm tra đầu vào và tham chiếu
│   ├── geometry/
│   │   └── obstacles.py         # Giao đoạn thẳng/hộp có đệm
│   ├── planning/
│   │   └── routes.py            # Tìm đường trên graph hành lang
│   ├── coordination/
│   │   ├── scheduler.py         # Ưu tiên, thử trì hoãn, chọn lịch
│   │   └── separation.py        # Khoảng cách liên tục giữa hai UAV
│   ├── simulation/
│   │   └── trajectory.py        # Đoạn quỹ đạo và nội suy vị trí
│   ├── telemetry/
│   │   ├── sampling.py          # Sinh bảng vị trí/trạng thái
│   │   └── export.py            # Ghi CSV
│   └── evaluation/
│       └── metrics.py           # Tổng hợp chỉ số mỗi run
├── web/
│   ├── README.md                    # Hợp đồng và cách ghép module frontend
│   ├── index.html                   # HTML và điểm tải CSS/Cesium/app
│   ├── app/bootstrap.js             # Ghép ứng dụng, hiển thị summary/lỗi
│   ├── data/loadRun.js              # Đọc JSON kết quả qua HTTP
│   ├── coordinates/localFrame.js    # Chuyển ENU sang ECEF theo origin
│   ├── scene/SceneViewer.js         # Khởi tạo viewer và nền ellipsoid
│   ├── layers/
│   │   ├── campus/CampusLayer.js    # Vật cản hộp và mạng hành lang
│   │   └── uav/UavLayer.js          # UAV, nhãn, vệt bay theo telemetry
│   ├── playback/clock.js            # Khoảng thời gian và mốc replay
│   ├── controls/PlaybackControls.js # Phát/dừng/về đầu, cập nhật đồng hồ
│   ├── styles/app.css              # Bố cục, màu và kích thước UI
│   └── run.json                    # Sinh tự động; không commit
├── scenarios/
│   ├── README.md                    # Cách thêm và chạy kịch bản
│   └── examples/small-campus.json  # Ví dụ giả lập nhỏ dùng chung
├── schemas/
│   ├── README.md                    # Phiên bản và cách sửa hợp đồng
│   ├── scenario/scenario.schema.json   # Hợp đồng đầu vào mô phỏng
│   └── telemetry/telemetry.schema.json # Hợp đồng một dòng telemetry
├── tests/
│   ├── README.md                    # Cách chạy và phạm vi kiểm thử
│   ├── __init__.py                  # Package để discover test
│   ├── geometry/test_geometry.py    # Giao/chạm vật cản
│   ├── planning/test_planning.py    # Đường bay bị chặn
│   ├── coordination/test_coordination.py # Separation và lịch
│   ├── validation/test_validation.py     # Dữ liệu đầu vào lỗi
│   └── telemetry/test_telemetry.py  # Trạng thái, khóa dòng
├── docs/
│   ├── README.md                    # Mục lục tài liệu theo nhóm
│   ├── architecture/OVERVIEW.md     # Luồng dữ liệu và ranh giới module
│   ├── data/CONTRACTS.md            # Trường dữ liệu, đơn vị, tọa độ
│   ├── domain/COORDINATION_RULES.md # Quy tắc và giả định điều phối
│   └── development/TECH_STACK.md    # Công cụ, phiên bản và trạng thái
├── data/
│   ├── README.md                    # Quy ước nguồn khảo sát/metadata
│   └── raw/.gitkeep                 # Giữ folder; bỏ qua dữ liệu lớn
├── runs/
│   ├── README.md                    # Quy tắc lưu kết quả thí nghiệm
│   ├── .gitkeep                     # Giữ folder trống trong Git
│   └── <run_id>/                    # Sinh tự động; không commit
│       ├── telemetry.csv           # Bảng vị trí và trạng thái
│       └── run.json                # Scenario, plans, telemetry, metrics
├── scripts/
│   ├── README.md                    # Mục đích và cách chạy script
│   └── checks/javascript.mjs        # Kiểm tra cú pháp frontend
├── .github/workflows/ci.yml         # Test và smoke run trên GitHub
├── CONTRIBUTING.md                 # Quy tắc code và đóng góp
├── .editorconfig                   # Encoding, newline, indent
├── .gitignore                      # Loại dữ liệu/cache/generated
├── package.json                    # Lệnh npm và dependency frontend
├── package-lock.json               # Khóa phiên bản dependency
└── pyproject.toml                  # Metadata và yêu cầu Python
```

`pyproject.toml` hiện là metadata; cách chạy được hỗ trợ là `python3 -m core` từ repo root, chưa đóng gói thành CLI cài toàn máy.

## 4. Kiến trúc và hợp đồng module

![Luồng dữ liệu mô phỏng đa UAV](docs/architecture/diagrams/pipeline.svg)

### Python

Mỗi package Python con trong core và tests có `__init__.py` (cây thư mục lược bớt các file đánh dấu này). Hướng phụ thuộc và nơi thêm tính năng được mô tả trong [core/README.md](core/README.md).

| Hàm | Đầu vào → đầu ra | Trách nhiệm |
|---|---|---|
| `validate(scene)` | dict → None hoặc exception | Kiểm tra số hữu hạn, tọa độ, ID, cạnh, tham số |
| `shortest_path(scene, start, goal)` | scene + node IDs → danh sách `[x,y,z]` | Đường ngắn nhất qua cạnh không chạm vật cản |
| `intersects(a, b, box, margin)` | đoạn thẳng + hộp → bool | Có giao/chạm hộp được nới theo mỗi trục |
| `simulate(scene)` | scene đã validate → plans | Lập lịch cố định trước khi phát lại |
| `separation(left, right)` | hai danh sách segment → khoảng cách nhỏ nhất | Tính cực tiểu trên thời gian đồng hiện diện; nội bộ trả infinity nếu không giao thời gian |
| `telemetry(plans, run_id, step)` | plans → danh sách dòng telemetry | Lấy mẫu đều và thêm thời điểm đổi trạng thái |

Core không phụ thuộc Cesium. Khi gọi trực tiếp ngoài CLI, bên gọi cần `validate(scene)` trước `simulate(scene)`.

### Component trình duyệt

| Component | Đầu vào chính | Phụ trách |
|---|---|---|
| `SceneViewer` | namespace Cesium | Tạo Viewer với ellipsoid cục bộ |
| `CampusLayer` | viewer, run, hàm chuyển tọa độ | Vẽ hộp và hành lang |
| `UavLayer` | viewer, run, thời gian và chuyển tọa độ | Vị trí UAV, nhãn, vệt bay |
| `PlaybackControls` | viewer, run, mốc thời gian | Nút và đồng hồ |
| `app/bootstrap.js` | `web/run.json` | Khởi tạo và ghép các phần |

Chi tiết các thư mục web: [web/README.md](web/README.md). Các component là ES module JavaScript, không dùng React/Vue. Bản đầu gắn một lần khi tải trang; chưa có lifecycle tháo/gắn lớp hay lựa chọn nhiều run. Viewer hiển thị kết quả, không tự quyết định điều phối hoặc kiểm tra an toàn.

## 5. Dữ liệu và hệ tọa độ

### Telemetry

Mỗi dòng cho biết một UAV ở đâu, lúc nào, đang làm gì. Khóa duy nhất là `(run_id, uav_id, time_s)`.

| Trường | Kiểu / đơn vị | Ý nghĩa |
|---|---|---|
| `run_id` | string | Mã lần chạy |
| `uav_id` | string | Mã UAV |
| `time_s` | số ≥ 0, giây | Thời gian tương đối kể từ đầu mô phỏng |
| `x` | số, mét | Hướng Đông |
| `y` | số, mét | Hướng Bắc |
| `z` | số, mét | Hướng lên so với origin |
| `status` | enum | `waiting`, `pickup`, `flying`, `delivery`, `completed` |

Ví dụ định dạng:

```csv
run_id,uav_id,time_s,x,y,z,status
demo-001,UAV-01,0.0,-100.0,0.0,35.0,pickup
```

CSV UTF-8, dấu phẩy, có header. Thời gian không phải thời gian mạng hoặc timestamp GPS. Tần suất mặc định 1 giây; các mốc chuyển trạng thái được thêm vào nên không giả định khoảng cách giữa mọi dòng luôn bằng nhau.

### Tọa độ

- Core dùng ENU cục bộ: `[East, North, Up]`, đơn vị mét.
- `origin.lon_lat_height` là `[kinh độ, vĩ độ, cao độ ellipsoid]` WGS84.
- Viewer chuyển ENU → ECEF bằng Cesium.
- Neo gần UTC trong ví dụ chỉ để đặt cảnh trên địa cầu, không xác nhận vị trí khảo sát.
- `z` không mặc nhiên là độ cao trên mặt đất tại vị trí UAV. Chưa có địa hình thật.
- Dữ liệu VN-2000/Hòn Dấu phải có quy trình chuyển hệ và datum cao độ trước khi nhập. Không coi cao độ Hòn Dấu là cao độ ellipsoid.

Schema JSON nằm ở `schemas/`. Validator tại `core/validation/scenario.py` hiện kiểm tra các điều kiện nghiệp vụ cơ bản, **không thay thế đầy đủ JSON Schema**; lỗi thiếu trường có thể còn là `KeyError`. Chuẩn hóa lỗi đầu vào là việc cần làm trước khi nhận scenario từ bên ngoài.

## 6. Cấu hình kịch bản

Bắt đầu bằng sao chép `scenarios/examples/small-campus.json` sang file mới rồi sửa:

| Nhóm | Nội dung |
|---|---|
| `schema_version` | Hiện là `1.0` |
| `coordinate_frame` | Hiện chỉ `ENU` |
| `origin` | Neo địa lý và mô tả tham chiếu cao độ |
| `nodes` | Map node ID → tọa độ `[x,y,z]` |
| `edges` | Các cặp node ID, mặc định hai chiều |
| `obstacles` | Hộp `id`, `min`, `max`; min < max trên mỗi trục |
| `missions` | UAV, node bắt đầu/kết thúc, tốc độ, ưu tiên |
| `rules` | Tham số chung ở bảng dưới |

| Tham số | Mẫu | Ý nghĩa |
|---|---:|---|
| `separation_m` | 12 | Khoảng cách 3D tối thiểu giữa tâm UAV |
| `obstacle_clearance_m` | 5 | Đệm hộp vật cản theo từng trục |
| `max_delay_s` | 120 | Ngân sách trì hoãn, số nguyên 0–3600 |
| `pickup_s` | 3 | Thời gian lấy hàng, phải > 0 |
| `delivery_s` | 3 | Thời gian giao hàng, phải > 0 |
| `sample_step_s` | 1 | Bước lấy mẫu telemetry, phải > 0 |

Mỗi mission có `uav_id` duy nhất, `start`/`goal` trỏ tới node tồn tại và khác nhau, `speed_mps > 0`, `priority` là số hữu hạn. Ưu tiên lớn hơn được xếp trước. Không đặt hai UAV cùng điểm chờ nếu không có phương án tách chúng: scheduler kiểm tra cả thời gian chờ.

Không thêm tên trường mới rồi kỳ vọng core tự hỗ trợ; phải cập nhật schema, validation, code, test và tài liệu liên quan.

## 7. Quy tắc điều phối

1. Lọc các cạnh chạm vật cản sau khi nới đệm; tìm đường ngắn nhất bằng Dijkstra.
2. Xếp UAV theo ưu tiên giảm dần, hòa thì theo `uav_id` tăng dần.
3. Thử trì hoãn từ 0 đến `max_delay_s`, bước 1 giây.
4. Với mỗi lịch thử, kiểm tra liên tục trên từng cặp đoạn tuyến tính, gồm đoạn đứng yên.
5. Nhận lịch đầu tiên thỏa khoảng cách; không tìm được thì báo lỗi.

Đây là baseline heuristic, chưa tối ưu tổng thời gian hoặc năng lượng, chưa tự đổi tuyến khi lịch thất bại. “Không tìm được lịch” không chứng minh mọi phương án đều vô nghiệm.

UAV bắt đầu ở độ cao hành lang ngay tại t=0, kết thúc hiện diện sau giao hàng. Chưa có cất/hạ cánh hoặc đỗ sau nhiệm vụ. Quy tắc chi tiết: [RULES.md](docs/domain/COORDINATION_RULES.md).

## 8. Kết quả và cách đọc

```text
runs/demo-001/
├── telemetry.csv
└── run.json
web/run.json                 # Bản sao run mới nhất cho viewer
```

`run.json` gồm:

- `run_id`: mã chạy.
- `scenario`: bản sao cấu hình đầu vào.
- `plans`: `uav_id`, `delay_s`, `segments`.
- `segments`: mỗi đoạn là `[t0, t1, position_start, position_end, status]`.
- `telemetry`: các dòng vị trí/trạng thái.
- `metrics`: chỉ số bên dưới.

| Metric | Định nghĩa |
|---|---|
| `minimum_separation_m` | Khoảng cách liên tục nhỏ nhất giữa các cặp UAV; null nếu chỉ có một UAV |
| `duration_s` | Thời gian kết thúc nhiệm vụ cuối cùng |
| `total_delay_s` | Tổng trì hoãn trước lấy hàng |

Kịch bản mẫu hiện cho **98 dòng**, khoảng cách tối thiểu **14.142 m**, thời lượng **50 giây**, tổng trì hoãn **4 giây**. Các số này chỉ là mốc kiểm tra baseline, không phải kết quả thực nghiệm UTC.

Viewer dùng một mốc ngày cố định để dựng timeline; ngày trên timeline không phải ngày thu dữ liệu. Đối chiếu thí nghiệm bằng `time_s` và `run_id`.

## 9. Kiểm thử và CI

```bash
python3 -m unittest discover -s tests
npm run check
```

Hiện có 8 test Python: xung đột giữa hai thời điểm mẫu, tính xác định của lịch, UAV đang chờ, cạnh bị chặn, chạm biên vật cản, đầu vào NaN, hết ngân sách trì hoãn, trạng thái và khóa telemetry.

CI trong `.github/workflows/ci.yml` chạy test trên Python 3.10/3.12, kiểm tra cú pháp frontend, sinh một run và kiểm tra artifact CSV/JSON. CI không chạy WebGL hoặc đánh giá chất lượng hình ảnh.

Khi đổi frontend, mở viewer và kiểm tra thủ công: tải được cảnh, phát/dừng, về đầu, nhãn UAV, console không có lỗi. Khi đổi thuật toán, thêm test tương ứng và so sánh metric; không chỉ dựa vào ảnh.

## 10. Quy trình phát triển nhóm

Các nhóm công việc dưới đây là ranh giới kỹ thuật đề xuất, không phải phân công cá nhân chính thức:

| Mảng | Nơi sửa chính | Đầu ra bàn giao |
|---|---|---|
| Core / thuật toán | `core/`, `tests/` | Planner/scheduler có test và hợp đồng rõ |
| Data / mô hình | `schemas/`, `scenarios/`, importer tương lai | Metadata tọa độ, mesh hiển thị, vật cản kiểm tra |
| Viewer | `web/layers/ và web/controls/` | Component đọc cùng run/schema |
| Tích hợp / tài liệu | CLI, docs, CI | Quy trình chạy tái lập từ máy mới |

Quy trình một thay đổi:

1. Tạo nhánh tính năng, ví dụ `feature/scenario-validation`.
2. Chốt đầu vào/đầu ra với module liên quan trước khi sửa schema.
3. Thay đổi nhỏ theo một mục tiêu; thêm test cho logic quan trọng.
4. Chạy test và lệnh kiểm tra; cập nhật README/docs nếu thay cách dùng.
5. Mở PR ghi mục tiêu, cách kiểm tra, giới hạn và ảnh nếu đổi viewer.

Chi tiết quy ước: [CONTRIBUTING.md](CONTRIBUTING.md). Repo chưa đặt branch protection hoặc yêu cầu reviewer trên GitHub.

## 11. Quản lý dữ liệu lớn

- Đặt LAS/LAZ/TIFF/IFC gốc trong `data/raw/`; không commit.
- `runs/`, `web/run.json`, `node_modules/`, `.venv/`, cache Python bị bỏ qua.
- Chỉ commit scenario nhỏ giả lập, schema, code và metadata không nhạy cảm.
- Không sửa file khảo sát gốc. Khi thêm pipeline, ghi nguồn, checksum, đơn vị, CRS, datum và phép biến đổi.
- `.gitignore` dựa theo thư mục: đặt dữ liệu ở chỗ khác sẽ không tự được loại. Kiểm tra `git status` trước commit.
- Không copy folder dữ liệu UTC từ repo cũ vào Git mới.

## 12. Khắc phục lỗi

| Triệu chứng | Kiểm tra / cách xử lý |
|---|---|
| `No module named core` | Chạy tại repo root và kiểm tra đúng Python |
| `python3` không có trên Windows | Dùng `py -3` như hướng dẫn |
| npm báo engine không phù hợp | Node cần >= 22.17.0 |
| Cesium không tải / mất CSS | Chạy `npm ci` tại root; mở `/web/` qua server phục vụ root |
| Không tìm thấy `run.json` | Chạy `python3 -m core --run-id <ID-mới>` |
| `FileExistsError` khi chạy | Dùng run ID mới; không xóa kết quả cũ chỉ để chạy tiếp |
| `No obstacle-free corridor` | Kiểm tra graph liên thông, hộp và clearance |
| `Cannot safely schedule` | Kiểm tra điểm chờ, tuyến giao nhau, ưu tiên và ngân sách delay; không tự giảm ngưỡng để ép chạy |
| `Address already in use` | Dùng server đang chạy hoặc đổi port trong lệnh http.server |
| Cảnh trống / WebGL lỗi | Kiểm tra WebGL và tăng tốc đồ họa của trình duyệt, đọc console |
| Viewer vẫn hiện run cũ | Tải lại trang sau khi CLI sinh run mới |

## 13. Giới hạn và lộ trình

**Đủ để bắt đầu chia module và phát triển baseline; chưa đủ để triển khai UAV thực tế.**

Các giới hạn đã biết:

- Chỉ graph hành lang cố định, vật cản hộp tĩnh và đoạn bay tuyến tính.
- Tốc độ đổi tức thời ở góc; chưa có gia tốc, bán kính quay, gió hoặc sai số định vị. Năng lượng là mô hình gần đúng.
- Baseline v2 chỉ một mission/UAV; online v3 có hàng đợi, nhiều chuyến và sự kiện.
- Chưa có importer IFC/LAS hoặc địa hình khảo sát. Mesh UTC đã có để hiển thị, chưa kiểm chứng tọa độ/kích thước.
- Online có validator/API/database/auth; chưa có adapter PX4.
- Đã có experiment suite, manifest/hash và báo cáo nhiều seed. Chưa có bằng chứng policy hội tụ, ưu việt hay tổng quát hóa rộng.
- Không có cam kết an toàn bay thật từ kết quả mô phỏng.

Thứ tự mở rộng đề xuất sau khi nhóm chốt khung:

1. Hoàn thiện validation/error contract và schema cho toàn bộ run.
2. Chuẩn hóa metadata bản đồ và thêm importer với dữ liệu nhỏ.
3. Mở rộng thuật toán, ma trận thí nghiệm và metrics.
4. Ghép mô hình ngoài trời thật với viewer và vật cản cùng tọa độ.
5. Tích hợp PX4 SITL/QGroundControl qua adapter riêng khi baseline ổn định.

## 14. Tài liệu và giấy phép

- [Kiến trúc](docs/architecture/OVERVIEW.md)
- [Schema và tọa độ](docs/data/CONTRACTS.md)
- [Quy tắc điều phối](docs/domain/COORDINATION_RULES.md)
- [Stack và nguồn chính thức](docs/development/TECH_STACK.md)
- [Quy ước đóng góp](CONTRIBUTING.md)

CesiumJS đang khóa ở `1.147.0` trong package/lockfile. Tài liệu chính thức: [CesiumJS](https://cesium.com/learn/cesiumjs-learn/cesiumjs-quickstart/) và [IfcOpenShell geometry processing](https://docs.ifcopenshell.org/ifcopenshell-python/geometry_processing.html).

Repo chưa chọn giấy phép phát hành cho mã nguồn của nhóm. Cần thống nhất trước khi công bố để bên ngoài tái sử dụng. Các dependency vẫn có giấy phép riêng; không xóa attribution của Cesium trong viewer.

### Frontend control-center preview

Run `npm ci` followed by `npm start`, then open http://127.0.0.1:4180/web/. `npm start` now uses the cross-platform Node server, so Python is only required to generate solver runs. When `web/run.json` is absent, a four-UAV illustrative demo loads automatically. See [web/README.md](web/README.md#delivery-control-center-preview) for UI features and data limitations.


## Online simulator and Graph-MAPPO prototype

See [local setup, schema v3, training and limitations](docs/online/IMPLEMENTATION.md). Run the backend and open `/app/simulation.html` for authenticated live simulation or local v3 replay. The original v2 demo remains available. Experimental checkpoints do not imply convergence or superiority to the heuristic.


## Local PostgreSQL and deployment acceptance

The online implementation now includes ALNS, PostgreSQL migrations/history/recovery, scenario selection, batched PPO curriculum and packaged inference checkpoints. See [DOCX requirements checklist](docs/online/ACCEPTANCE.md), [setup and deployment](docs/online/IMPLEMENTATION.md), and [measured CPU results](docs/online/ACCEPTANCE_RESULTS.md). NVIDIA training and a public live backend require infrastructure not yet available; Vercel remains the frontend/replay host.
