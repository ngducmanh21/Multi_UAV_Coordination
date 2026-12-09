# Lịch sử kỹ thuật

Các mốc bàn giao qua ngày 2026-12-10. Mỗi phần ghi phạm vi và kết quả tại thời
điểm thử. Xem [trạng thái bàn giao](SESSION_STATE.md) để tiếp tục dự án.

## Cảnh báo trên Live Map và điều khiển Campus 3D

- Live Map hiển thị cảnh báo khoảng cách, sự cố giữ ca và lần đổi tuyến
  gần nhất cùng bản đồ. Chọn một cảnh báo để định vị UAV hoặc đoạn đóng.
  Nhật ký trên Home có ba sự kiện gần nhất, bộ lọc an toàn/đổi tuyến và
  liên kết đến nhật ký đầy đủ trong System.
- API map gửi tối đa 40 sự kiện và cursor riêng cho mỗi ca. Client chỉ
  nhận sự kiện mới trong các lần poll sau, đồng thời giữ nhãn dữ liệu
  cuối khi mất kết nối. Không thêm dữ liệu vào bảng telemetry.
- Camera Live Map và trang Campus 3D dùng chung giới hạn điểm nhìn theo
  bounds của mô hình. Cuộn chuột dùng vị trí con trỏ trên mặt phẳng
  Campus làm tâm zoom. Kéo để di chuyển, Shift+kéo hoặc chọn Xoay để đổi
  góc. Đổi 2D/3D giữ khu vực đang xem. Chỉ **Toàn cảnh** đặt lại góc nhìn.
- Đạt 30 test JavaScript, 73 test Python với PostgreSQL kiểm thử và build.
  Edge đã kiểm tra ca Excel 05 hiện cảnh báo và đổi tuyến, ca 08 hiện
  trạng thái giữ rồi bỏ cảnh báo khi mở lại, mở nhật ký đầy đủ và tải
  trang Campus riêng. Thử cuộn bằng sự kiện wheel kiểm tra điểm neo
  lệch dưới 1 px, và thử kéo/xoay kiểm tra giới hạn góc nhìn.

## Ca Excel tải dồn và đóng hành lang P-A1

- Thêm sáu workbook 05–10 trong [bộ ca Excel](../../scenarios/excel/README.md).
  Các ca phủ đóng cạnh khi đang bay, 30 đơn trùng P-A1, giới hạn 50/51,
  khóa trục duy nhất của bãi, đơn thuốc khẩn và đơn hết hạn.
- Backend giữ bảng tra tuyến trong bộ nhớ. Khi đóng trục duy nhất, số
  vô cực trong bảng tra không còn làm ca lỗi lúc lưu JSON hay PostgreSQL.
  Đã kiểm tra lưu khi ca giữ UAV trước bãi, khôi phục, mở đoạn và giao tiếp.
- Đạt 73 test Python với PostgreSQL kiểm thử. Backend local đã khởi động
  với bản sửa và đọc lại ca đang tạm dừng lúc `t=0`.
- Lô 30 và 50 đơn giao đúng hạn toàn bộ, không có bước vi phạm khoảng
  cách. Gửi lại lô 50 giữ nguyên số đơn. File 51 dòng bị từ chối ở bước
  xem trước.
- Đóng cạnh 129 ↔ 130 ở giây 105 của ca 05. Bốn nhiệm vụ tự lập lại
  tuyến, không có lượt bay mới vào cạnh đóng. Cả 12 đơn đúng hạn và
  khoảng cách nhỏ nhất 20 m. Ca 08 giữ khi khóa trục P-A1 và hoàn tất
  10/10 sau khi mở. Cả hai ca có 0 bước vi phạm khoảng cách.

## Tự kết nối backend local

- `scripts/start-local.ps1` chỉ lắng nghe trên loopback. Live Map và System
  tự nối cùng origin, không cần nhập URL hay API token. Khi chưa có ca,
  người vận hành vẫn chọn **Mở ca điều phối**. **Ngắt kết nối** tắt tự kết nối
  trong tab cho đến khi bấm **Kết nối lại**.
- Quyền truy cập trực tiếp chỉ áp dụng cho API điều phối local. Docker,
  backend từ xa và Simulation Lab vẫn dùng xác thực token.
- Đã chạy Edge trên phiên mới để kiểm tra mở ca, tải bản đồ Cesium, chuyển
  sang System, ngắt và kết nối lại. Không có token trong sessionStorage.
  Đạt 72 test Python với PostgreSQL kiểm thử, 29 test JavaScript và build.

## Nhịp cập nhật chuyển động trên Live Map

- Live Map nhận cấu hình Campus và vài mẫu gần nhất khi mở ca. Sau đó
  `/api/operations/map` trả mẫu sau mốc đã nhận cùng trạng thái điều phối,
  và tải lại một cửa sổ ngắn khi mất kết nối lâu. System lấy báo cáo JSON
  của ca từ `/api/operations/{run_id}/export`.
- Đồng hồ Cesium dùng bộ đệm khoảng 0,4 giây và điều chỉnh tốc độ theo
  nhịp dữ liệu. Vị trí giữ ở mẫu cuối nếu hết đệm. Khi ca tạm dừng,
  bản đồ dừng ở mốc đã xác nhận.
- Hàm cập nhật tăng dần và bộ đệm đã qua 71 test Python với PostgreSQL
  kiểm thử và 29 test JavaScript. Build và kiểm tra cú pháp đạt.
- Kiểm thử `02-shared-pad-closure.xlsx` trên PostgreSQL riêng. Đủ 6 biên
  nhận tự động, 6 đơn đúng hạn, 0 bước vi phạm khoảng cách. Trong 371
  phản hồi có mẫu mới, kích thước trung vị 16,3 KB và RTT trung vị 33,6 ms.
  Tại t=533 s, gói map khoảng 17 KB và bản xuất toàn ca khoảng 1,41 MB.
- Đo đồng hồ Cesium với cùng ca qua module frontend. Cả 246 lần kiểm
  tra nằm trong phạm vi mẫu đã nhận và module không gọi `/api/export`.

## Theo dõi chuyến UAV trên Live Map

- Bản đồ mở với tuyến đặt chỗ của UAV đang chọn, có nhãn bãi lấy và bãi giao.
  Mạng hành lang và khối vùng cấm có thể bật ở lớp **Toàn bộ không phận**.
  Đoạn đang đóng có nét riêng. Tuyến không nối tắt qua đoạn đóng hoặc
  qua chỗ đứt trong dữ liệu kế hoạch.
- Có bộ lọc UAV đang bay và có cảnh báo, bảng chặng lấy–giao–về hub,
  ETA mô phỏng, **Bám UAV**, **Xem trọn tuyến** và **Toàn cảnh**.
  KPI Đúng hạn tính theo số đơn đã giao như nhãn hiển thị.
- Kiểm tra bằng lô Excel với backend riêng ở 1440 px và 390 px. Đã thử
  chọn UAV, bám, đổi góc xem, lọc cảnh báo, đổi lớp và thu gọn đội bay.
  Build, kiểm tra cú pháp và 27 test JavaScript đạt.

## Live Map và trang System riêng

- Live Map có thanh sáu cụm chỉ số và hai tab Fleet/Metrics trong bảng
  đội bay. Popup Missions dùng để tạo đơn thủ công, nhập Excel và
  theo dõi danh sách đơn.
- Trang `system.html` có điều khiển ca, 10 KPI, biểu đồ SVG chọn tín hiệu
  theo UAV, sự cố, cảnh báo và nhật ký. Trang đo cả thời gian cập nhật
  đặt chỗ khi đóng hoặc mở hành lang. `system.html?archive=1` vẫn tải
  replay. Live Map và System dùng phiên kết nối trong `sessionStorage`.
- Kiểm tra cổng 8080 với DB riêng. Đơn thuốc được điều phối và giao đúng
  hạn. Đã thử xuất JSON, bảo trì, sự cố thời tiết, đóng/mở hành lang,
  mất kết nối rồi tự kết nối lại và xóa phiên khi ngắt kết nối. Bố cục
  không tràn trang ở viewport 1440 px và 390 px. 56 test Python, 25 test
  JS, kiểm tra cú pháp và build đạt.

## Điều phối tự động và giám sát đội bay

- Ca đang chạy tự kiểm tra, đặt chỗ hành lang và điều phối ngay sau khi nhận
  đơn. Thuật toán xét ưu tiên, hạn và lượt nhận, chọn UAV theo ETA, pin và
  quãng đường. Đơn chưa có phương án được xét lại với lý do chờ lưu trong
  nhật ký. Biên nhận mô phỏng được tạo khi đặt kiện đúng bãi. Ca tự chạy
  tiếp khi đã xử lý hết sự cố gây giữ ca.
- **Đội UAV** hiển thị tọa độ, tốc độ, tải, pin, ETA, hướng di chuyển,
  khoảng cách với UAV gần nhất và lịch sử. **Cảnh báo** phân biệt chờ lượt
  đặt chỗ, tránh xung đột và vi phạm đã đo. **Nhật ký** lọc theo UAV,
  loại sự kiện, mức độ và mã đơn.
- Ba lô hợp lệ chạy qua core tự động cho 14 biên nhận và 1 đơn quá hạn,
  với 0 bước vi phạm khoảng cách. Khi thử trên web với DB riêng, lô 02
  phân công 4 chuyến, xếp hàng 2 đơn và ghi cảnh báo chờ lượt. Dashboard
  và bộ lọc đã thử ở 390 px. 56 test Python, 23 test JS và build đạt.
- Hướng dẫn vận hành và diễn tập ở `HOW_TO_RUN.md` và
  `scenarios/excel/README.md`.

## Điều phối Campus với một hub và điểm hẹn lấy kiện

- Ca mới dùng hub `P-HUB` và bốn ô H1–H4, mỗi ô có trục tiếp cận
  kiểm tra theo hình học Campus. Các điểm hẹn lấy/giao dùng chung danh
  sách bãi, còn bốn ô hub dùng để đỗ và sạc. Không có tab, lệnh API
  hay dữ liệu tồn kho trong ca mới.
- Duyệt xong UAV bay rỗng đến điểm lấy. Kiện lên UAV khi hoàn tất hai
  giây phục vụ tại bãi. Sau giao, UAV quay về hub nếu chưa nhận chuyến
  tiếp, và sạc 0,05 Wh/giây mô phỏng khi đỗ đúng ô. Đề xuất chuyến tiếp
  có thể được duyệt khi UAV đang về hub.
- Web thử trên PostgreSQL riêng: UAV-04 lấy kiện ở Trung tâm y tế
  t=68 s, giao Tòa A t=184 s, về H4 và bắt đầu sạc ở t=256 s, đầy pin
  t=293 s. Xác nhận 1/1, System không tràn ở 390 px. 55 test Python
  và 23 test JS đạt, có kiểm tra khôi phục giữa hành trình, hai UAV bay
  đồng thời, lấy kiện liên tiếp và sạc tại hub.
- Ca vận hành đời cũ có dữ liệu vẫn đọc được từ lịch sử. Ca rỗng có
  thể nâng cấp tại chỗ. Quy trình Git/Docker/local ở `HOW_TO_RUN.md`.
- Cập nhật bốn file trong `scenarios/excel/` cho ca hub chung. Chạy
  preview/import, nhập lại và mô phỏng: ca 01 xác nhận 4 và quá hạn 1,
  ca 02 xác nhận 6 và lập lại 2 tuyến, ca 03 xác nhận 3 và từ chối 1,
  ca 04 báo 7 lỗi và không thêm đơn. Các ca bay có 0 bước vi phạm
  khoảng cách, nạp kiện đúng điểm và chỉ sạc tại hub.

## Kiểm thử ca điều phối phiên bản trước

- Thêm bộ nhập Excel trong `scenarios/excel/`, gồm ba ca hợp lệ và một lô
  lỗi. Chạy qua API preview/import và mô phỏng ca riêng. Ca tranh hàng và
  UAV có 4 xác nhận, 1 quá hạn. Ca cùng bãi và đóng đoạn có 6 xác nhận, lại
  tuyến cho 2 UAV, không đi qua cạnh đã đóng. Ca sự cố đội bay có 3 xác
  nhận và 1 biên nhận từ chối. Cả ba ca có 0 bước vi phạm khoảng cách.
  Lô lỗi báo 6 dòng và không thêm đơn. Xem tồn mẫu và trình tự ở
  `scenarios/excel/README.md`.

- Diễn tập web trên PostgreSQL riêng: hai UAV, một đơn thuốc khẩn và hai
  đơn thường. Đơn thuốc thay đề xuất của hồ sơ cùng kho, hai UAV cùng
  xuất kho, hành lang 289–310 đóng ở t=33 s. System ghi lập lại hai tuyến.
  Cả 3 đơn được xác nhận, UAV cuối về bãi và đóng sự cố ở t=806 s.
  Export kiểm tra 0 bước vi phạm khoảng cách, nhỏ nhất 20 m, không đi
  qua đoạn đã đóng trong thời gian sự cố. Dữ liệu diễn tập ở
  `runs/campus-drill-20261209/run.json`, chỉ lưu local.
- Sửa tải trọng System, đếm UAV đang bay theo telemetry và tính lại ETA
  tuyến dự phòng khi duyệt. Kiểm tra trình duyệt, 54 test Python với DB
  kiểm thử, 23 test JS, syntax, build và diff đạt. Cách chạy và diễn tập
  được ghi trong `HOW_TO_RUN.md`.

- Missions nhận đơn tay/Excel với kho lấy hàng, SKU, số lượng, kích thước,
  hạn và mức ưu tiên. Kho hàng xem tồn, lượng giữ và khả dụng theo bãi.
- Ca Campus có bốn kho, mỗi kho một UAV. Greedy xếp đơn khẩn trước, sau đó
  xét hạn và thứ tự nhận. Từ các UAV khả dụng, chọn theo ETA, pin và
  quãng đường trên hành lang có đặt chỗ. Duyệt tuyến mới xuất kho.
- System hiển thị tình trạng đội bay, bảo trì, sự kiện và KPI. Sự cố
  thời tiết, mất kết nối, pin thấp tại bãi và đóng hành lang tác động
  vào ca. Xử lý sự cố giữ ca xong cần bấm Tiếp tục.
- Đặt kiện tại bãi giao chuyển đơn sang chờ xác nhận. Biên nhận lưu thời
  điểm và tình trạng. Đơn đã xác nhận và giao thất bại được đếm riêng.
- Browser kiểm tra trên PostgreSQL riêng: nhập thuốc ở Trung tâm y tế,
  tạo đơn khẩn tới Tòa A, xem tuyến 3D, duyệt UAV-02, giao ở t=118 s,
  xác nhận nguyên kiện, System lên 1/1. Missions và System không tràn
  ngang ở viewport 390 px, không có lỗi console trong ca thử.
- 54 Python tests với DB riêng và 22 JS tests đạt. Có kiểm thử đơn khẩn
  đổi đề xuất, chặn sự cố, hai UAV giao đồng thời, biên nhận, đóng ca và
  giữ tồn kho sang ca kế tiếp. Kiểm tra syntax, build và diff đạt.
- Quy trình thao tác và giới hạn ở `docs/online/IMPLEMENTATION.md`.
  Vercel phục vụ giao diện, backend và dữ liệu vận hành chạy local.

## Điều phối từ đơn do người vận hành nhập (trước khi bổ sung kho)

- Trang chính bắt đầu từ kết nối backend, bỏ bộ chọn replay và thanh tua.
  Ca Campus mở trống, 4 UAV Greedy, có trạng thái chờ/đang giao/đã giao.
- Missions nhận đơn tay hoặc Excel .xlsx có xem trước, kiểm tra mã bãi/tải/
  hạn, lỗi theo dòng và lưu cùng một giao dịch. Có file mẫu từ backend.
  Giới hạn 50 đơn/ca, 3.600 giây mô phỏng/ca. Retry cùng mã/nội dung không trùng.
- System dùng cùng kết nối xem trạng thái, pin, cao độ, sự kiện và điều
  khiển ca. Khi về bãi đội bay chờ được lô kế tiếp. Restore tạm dừng.
- Browser kiểm tra tạo1 đơn tay và nhập2 đơn Excel vào PostgreSQL riêng,
  giao đủ 3 đơn,0 bước vi phạm khoảng cách, 390 px không tràn. Regression API hai đơn
  giao hoàn tất, không vi phạm, xác thực, phát hiện lỗi Excel, retry và
  restore đạt. Tổng53 Python,22 JS tests, build/syntax/diff đạt.
- Phiên nghiên cứu giữ trong kho run. Vercel chỉ frontend, backend local;
  chưa có hạ tầng công khai hay UAV vật lý. Hướng dẫn ở IMPLEMENTATION.md.

## Đồng bộ 3D Live Map và Campus

- Hai trang dùng chung trục ENU, hiệu chỉnh GLB, góc toàn cảnh, ánh sáng và
  dấu bãi đỗ. Cảnh campus chạy không có globe Cesium. Live Map chừa không
  gian cho bảng UAV để toàn cảnh nằm trong vùng map còn trống.
- Gộp 3.991 đoạn tĩnh thành một primitive Cesium ở cả hai trang. Campus
  vẫn đóng/mở đoạn riêng và tính lại tuyến. Render theo thay đổi; giới hạn
  độ phân giải canvas và giảm cập nhật DOM lặp trong playback.
- Live Map phát các mẫu vị trí đã nhận giữa hai lần đọc backend, giữ vị trí
  nếu thiếu mẫu. Kiểm tra bằng phiên local riêng, đồng hồ tiến và bám dữ
  liệu. Phát lại, tua cuối, 2D/3D, đổi lớp, bật/tắt bảng và đóng đoạn
  hành lang đã kiểm tra trên trình duyệt desktop. Build và 22 test JS đạt.
## Header trung tâm điều phối

- Live Map và System dùng chung header Live Map, Missions, System, bộ chọn
  phiên và menu Công cụ nhỏ. Fleet ở bảng map, đơn giao trong Missions,
  Không phận 3D cạnh bộ chọn lớp. Báo cáo phiên dùng metrics thực tế của
  mô phỏng, đi cùng Simulation Lab và Data schema trong Công cụ.
- Gỡ avatar OP, chuông và thời tiết minh họa, nhãn "All systems operational".
  Bảng UAV chỉ hiện cảnh báo nếu run có warning/error tới mốc đang xem.
- Giữ policy replay khi mở System từ bản đồ và khi quay lại Missions.
  System hiển thị replay; kết nối live bảo lưu credential trong phiên trang.
- Browser kiểm tra ở viewport320/390: header không tràn ngang, mở menu,
  xem Missions và báo cáo, chuyển System với replay v2. Backend thử riêng:
  nhãn Kết nối → Live mô phỏng → Mất kết nối, giữ snapshot khi mất kết nối.
  Build, syntax và22 test JS đạt.

## Sửa bế tắc policy campus v2 (2026-12-09)

- Observation88/action7, edge actor v2; thêm tiến độ cạnh, clearance dự báo,
  committed-plan advice và thứ tự shield. Không gọi teacher ở inference;
  vẫn là hybrid với phân đơn Greedy/ALNS, planner/reservations/shield chung.
- Giữ model v1 và phiên paused cũ. Model mới `models/campus-gnn-mappo-v2.pt`,
  SHA `447a1cf0f92eaa2fc0c1931f29d34074ec2dc3fd93dc6612bd8b1354e4dcf07b`.
  Backend create/restore, worker, trainer và UI chọn policy theo version.
- CPU DAgger2 vòng/12 episodes/25 epochs mỗi vòng:5.836 steps,1.911 frames.
  PPO thêm768 steps, tổng2.944, chọn update16 theo validation8/8 completed;
  wait717 s. Nguồn chạy/config/checksum lưu riêng, không giả định CUDA.
- Test mới khóa trước chạy: static61001–61005/dynamic62001–62005 (4 UAV),
  static63001–63003/dynamic64001–64003 (8 UAV). Cả model và heuristic15/16
  completed,183/184 đơn,0 deadlock,0 separation violation steps.
  Seed62004 có đơn động pending quá deadline, cả hai truncated8/9.
  Model wait1.713 s so với heuristic1.304 s; chưa tốt hơn heuristic.
- Regression40001/50002 đều completed với v2; đây là seed phát triển,
  không dùng để tuyên bố held-out. Tình huống trục A1 cũ có action nhường đường.
- Replay mới `web/data/campus-stable-example.json`, seed61001 cố định,
  audit952 đoạn không cắt geometry. URL `?policy=campus-gnn-mappo-v2`.
  Browser local desktop/mobile390×844: phát/dừng/tua cuối/mở panel đạt,
  không console error. Backend8000 + PostgreSQL local đã khởi động lại,
  phiên v1 trước vẫn paused; không có backend public.
- Báo cáo và giới hạn: `docs/online/CAMPUS_STABILITY.md`, JSON trong
  `docs/online/campus-stability-results/`. Kiểm thử52 Python (có DB riêng),
  21 JS, syntax/build/diff đạt. Code49707bb đã push main; CI48172264756
  cả4 jobs success. Vercel `dpl_2erjSFe2wzmwTXAuMYhpmTFsPs9V` READY;
  public replay checksum khớp, browser đã phát/dừng và hiển thị campus.
  Backend restart revision49707bb, phiên v1 cũ vẫn paused.

## Policy học campus (2026-12-08)

- Đã tích hợp CampusEnv 66 features/7 actions, GAT shared edge actor vào
  trainer, inference, backend create/restore và bộ chọn policy Simulation Lab.
- Checkpoint riêng `models/campus-gnn-mappo.pt`: SHA
  `434bc72b3912ef0f62a914061a051d61203abe97cd343e2196eeecbb09f84058`,
  gắn canonical campus hash `22ca80c09b81653c0266d5d5e968b7646700ed3058b077b7e93d9701a6e3651b`.
- Train thực tế CPU PyTorch 2.15.0+cpu: warmstart 16 episodes/80 epochs,
  7.275 expert steps/3.419 decisions; PPO 2.176 steps, selected update10,
  hai updates cuối teacher coefficient0,2. Không fallback heuristic khi inference.
- Validation 10001–10003: 23/24 đơn, 2/3 phiên completed, 1 deadlock.
  Checkpoint khóa trước test static40001–40003 và dynamic50001–50002.
- Actor chỉ học chuyển động. Phân đơn vẫn Greedy/ALNS; core giữ masks,
  reservations và shield. Không tuyên bố hội tụ/tốt hơn baseline.
- Profiler xác nhận nghẽn CPU ở reservation safe khi policy lệch lịch;
  đã thêm chỉ mục không gian/thời gian, giữ nguyên kiểm tra khoảng cách liên tục.
  Test tương đương 200 trường hợp ngẫu nhiên + boundary/long hold đã qua.
- Browser local đã tạo/chạy phiên campus model thật, đọc checkpoint/actions;
  checkpoint đóng gói đã qua `bind_policy`. Full49 tests trước index đạt.
- Nghiệm thu cuối: 50 Python tests (có DB test), 20 JS tests, syntax/build đạt.
  Test tĩnh model 23/24 đơn, 2/3 completed; động 16/18, 1/2 completed.
  Heuristic tương ứng 24/24 và 18/18, tất cả completed. Không có bước vi phạm
  khoảng cách; model vẫn deadlock và replanning chậm, chưa thay baseline mặc định.
- Replay AI seed40001 giữ nguyên failed 7/8, đã audit 2.084 đoạn hình học.
  Frontend production `/?policy=campus-gnn-mappo` đã kiểm tra browser/hash,
  deployment `dpl_GjYGCUGNHqPDpVLEstfzzvizUSnF` READY.
  Báo cáo: `docs/online/CAMPUS_LEARNING_RESULTS.md`. Backend vẫn local;
  chạy `scripts/start-local.ps1`, chọn Campus Graph-MAPPO ở Simulation Lab.
- Hướng dẫn/config/budget: `docs/online/CAMPUS_LEARNING.md`; script CUDA
  `scripts/train-campus.ps1`. Chưa có GPU thật hoặc backend public.

## Tích hợp Campus vào quản lý và core (2026-12-08)

- Trang chính dùng replay thật `web/data/campus-example.json`; Live Map `?live=1`
  đọc phiên backend cùng campus. Simulation Lab có lựa chọn Campus UTC và mặc định
  horizon 1.200 s. Cả hai dùng mô hình nguồn, extension, stands và hệ trục thống nhất.
- Canonical `network.json`: 2.045 nút / 3.991 cạnh / 23 bãi; khử cạnh dài bằng 0.
  Hash `22ca80c09b81653c0266d5d5e968b7646700ed3058b077b7e93d9701a6e3651b`.
- Core kiểm tra độc lập mọi cạnh với vật cản/vùng cấm, giao tại bãi cố định,
  mask 7 action cho campus; checkpoint grid bị từ chối. Schema v3 mở rộng thêm
  campus/action layout, vẫn giữ hợp đồng grid cũ và telemetry bảy cột.
- Planner campus dùng đường không gian + chờ xuất phát đặt chỗ, dự phòng chiếm
  đầu cạnh khớp shield bảo thủ. Không tìm kiếm theo thời gian không giới hạn trên
  graph lớn; không có đường/giờ phù hợp thì hoãn. Không tuyên bố tối ưu.
- Pilot seed21: 4 UAV/8 đơn, completed 463 s, giao đúng hạn 8/8, không vi phạm,
  quay về đúng home; không phải đánh giá model học. Test 8 UAV cùng một đích đạt.
- Test API campus: tạo phiên, từ chối model grid, export schema, save/restore
  và stream được kiểm chứng. Test hình học mọi đoạn telemetry đạt.
- Blender audit trên 3 GLB: 1.010.532 triangles, 107.343 rays, 0 hits.
- Browser local: main replay hiển thị campus/đơn thật; Live Map kết nối backend
  thử riêng và nhận thời gian mới. Backend chính local 8000 đã restart code mới,
  vẫn giữ PostgreSQL và token hiện hành. Không công khai backend/database.
- Phát hành cuối: code 838f4d3 trên main; Vercel
  `dpl_5DocfL6oEWp7bKDDEga36PFVCiLe` READY, alias production đã xác nhận.
  Browser public thấy đúng bãi đích, đồng hồ nguyên giây, replay chạy và không lỗi console.
- CI integration 48089855596 success. Public graph/replay hash khớp, 23 bãi,
  3.991 cạnh, 8/8 đơn, 0 vi phạm. Public browser phát replay và xem telemetry đạt.
- Chi tiết và giới hạn: `docs/online/CAMPUS_INTEGRATION.md`.
- Nghiệm thu: 45 Python tests đạt (gồm PostgreSQL DB test riêng), 19 JS tests đạt,
  syntax/build/diff check đạt. Code 244a961 đã push main; Vercel
  dpl_Cxk8tqEprVzpuygiKK22f4tXXn5m READY. Bổ sung giảm độ đậm mạng hành lang
  trong Lab và kiểm tra phát hành cuối bên dưới. Desktop 1440 và mobile 390
  không tràn ngang. Lab xác nhận WebSocket live với cùng campus, không console error.

## Mốc code đã kiểm tra

### Bãi đỗ mặt đất v3 (2026-12-08)

- Đã push 380bb9f; 18 JS tests đạt, build đạt sau retry khóa OneDrive.
- CI 48082030918 cả 4 jobs success. Vercel dpl_F47T3JpEuG65RKN5gVZvkHQeFWk7
  READY; public campus.html xác nhận hạ cánh P-A1, không console error.

- Người dùng yêu cầu hạ cánh dưới đất, mỗi tòa có điểm đậu cố định.
- 23 bãi 8 × 8 m, mã P, chữ H, building_id và tọa độ lưu airspace.json.
- stands.glb được dựng từ cao độ raycast geometry nguồn và extension;
  mặt bãi = nền + 0.12 m, tâm UAV đậu cao hơn mặt bãi 0.55 m.
- Trục cất/hạ thẳng đứng; 2047 nút / 3999 cạnh; 506 cặp điểm đều có tuyến.
- Y tế→A1 326 m / 15 chặng / 54 s. Các tòa cao cũng giao tại bãi dưới đất.
- Browser đã xem P-MEDICAL, chọn Xem bãi đỗ, xác nhận UAV dừng giữa H tại
  P-A1 và thông báo đã hạ cánh. Không console error.
- GLB audit 1,010,532 triangles / 107,505 rays / 0 hits; trục đáp chỉ offset
  ngang để không coi tiếp xúc nền là giao cắt. Xem CAMPUS_AIRSPACE.md.
- Chưa có quản lý chiếm chỗ bãi đa UAV; đây là tuyến minh họa đơn UAV.

### Sửa hành lang xuyên công trình (2026-12-08)

- Code 6f88617 đã push main; 18 JS tests, syntax/build đều đạt.
- CI run 48079785897: cả 4 jobs success (hai baseline, online, container).
- Vercel dpl_EDob5Ye7PoW6FSe92zqz244Ymj6r READY, public campus.html đã
  kiểm tra phát chuyến và tới A1 bằng camera Theo UAV, không lỗi console.

- Nguyên nhân chính: Cesium Z-forward mặc định xoay GLB 90° so với planner.
  Explicit axes Y-up/X-forward sửa cả hai model; regression dùng ma trận Cesium thật.
- Giữ 400 mesh bao gồm mái mỏng + khối công trình nguồn; mở rộng bao mái hiên.
- Lưới 20 m, 2031 nút / 3959 cạnh, trục đứng riêng tới từng pad. Medical→A1
  313 m / 18 chặng / 41 s; trục tới Giảng đường lên tầng 105 m.
- UAV 3D có depth test và camera Theo UAV; ống hành lang local thẳng.
- GLB triangle audit: 1,001,310 triangles / 106,893 rays / 0 hits.
  Báo cáo docs/data/campus-geometry-audit.json. Không phải swept-volume proof.
- Browser desktop/mobile: bao vật cản trùng geometry, UAV trên mái A1,
  tiếp cận Giảng đường, tua cuối, không overflow ngang/console error.
- Các số liệu/bản phát hành bên dưới là lịch sử v1.

### Campus mở rộng (2026-12-08, ưu tiên hiện tại)

- Đã push main commit 6760136; CI run 48077386972: cả 4 jobs success.
- Vercel production dpl_24tL6qsYJd8PMQ4gAgYVDPLnqcAy READY:
  https://uav-delivery-utc.vercel.app/campus.html
- Đã mở public URL, xác nhận cả hai model hiển thị, tuyến Y tế → A1 và
  tuyến tới Giảng đường 105 m, phát/tạm dừng; console không lỗi.

- Model nguồn giữ nguyên, thêm extension.glb 1,748,368 bytes và dữ liệu không phận.
- 23 khối chức năng, 78 vật cản mới, 3 vùng cấm giả lập, 15 điểm giao.
- 360 nút / 802 cạnh kiểm tra liên tục với hộp bao và đệm; tầng 35/65/105 m.
- Mặc định Y tế → A1: 332 m / 8 chặng / 54 s; tới Giảng đường dùng tầng 105 m.
- Danh mục ghi chiều cao và cao độ mái; đóng cạnh để tìm lại tuyến, tua/phát,
  xuất JSON, bật/tắt lớp. Đây là minh họa thiết kế chưa tích hợp core/training.
- 16 JS tests đạt, syntax và build đạt. Cả 210 cặp điểm có tuyến và mọi cạnh
  tránh hộp bao. Browser xác nhận tua tới cuối, tìm tòa không dấu, chiều cao,
  đóng cạnh tính lại, tuyến tòa cao; mobile 390×844 không tràn ngang, không lỗi console.
- Xem docs/data/CAMPUS_AIRSPACE.md; chưa có kích thước khảo sát/georeference.

### Training nâng chất lượng (tạm chuyển ưu tiên sang campus)

- Extended PPO dừng sau update 303 vì validation không cải thiện; không còn chạy.
- Candidate history+persistent đạt validation 99.6% đúng hạn nhưng test mới
  100 phiên chỉ completed 43/50 tĩnh, 38/50 động: chưa đạt gate cuối.
- Robust-v2 hoàn tất vòng 7, 46,801 bước; validation 40 phiên đạt 98.97% đúng hạn,
  95% completed. Test độc lập mới 80001–80100 CHƯA chạy; không thay model production.
- Artifacts giữ trong runs/quality-20261208; báo cáo và protocol trong
  docs/online/quality-results, hướng dẫn QUALITY_TRAINING.md.
- History observation 45 features tương thích API/restore đã kiểm tra;
  42 Python tests với PostgreSQL test riêng đều đạt trước thay đổi campus.
- Tiếp tục training/đánh giá sau ưu tiên 3D của người dùng; không gọi validation
  là độ chính xác test, không chạy lại bộ test cũ để chọn model.

### Hoàn thiện local theo DOCX, corridor-4 (2026-12-07)

- Core commit `efec96c`: reservation A* theo node/tick, WAIT trong deadline/pin,
  pad riêng không quá cảnh, kiểm soát nhận chuyến và beam search hành động chung.
  Mask xét cả cargo còn lại và quay về; xem `docs/online/CORE_V4.md`.
- Development regression seeds 20001–20003: cả 12/12 run completed;
  4 UAV giao 13/13, 8 UAV giao 51/51 với cả Greedy/ALNS, không có bước vi phạm.
  Đội 8 UAV dùng tối đa 4 chuyến đồng thời, không phải 8 UAV bay cùng lúc.
  Bằng chứng: `docs/online/acceptance-results/core-regression.json`.
- Đã chạy 40 tests Python với PostgreSQL test riêng, tất cả đạt; 13 JS đạt.
- Training mới: 3 phương pháp × 3 seed, 24 updates × 64 rollout × 2 env,
  12 episode behavior cloning trước PPO, CPU/process workers 2→4 UAV.
  Artifacts: `runs/acceptance-corridor4-final`, source hashes/config đi kèm.
- Seed 20001–20003 đã dùng sửa core nên là development. Validation 10001–10003;
  test mới 40001–40003. Không chọn checkpoint theo test.
- Test động mới: IPPO 62.4%, MAPPO 61.5%, Graph-MAPPO 70.1% giao hàng trung bình;
  Graph-MAPPO completed 2/9 run. Đây vẫn là checkpoint thử nghiệm, không có
  bằng chứng hội tụ hoặc tốt hơn heuristic.
- Snapshot/weights engine cũ chỉ giữ lịch sử; live/resume từ chối sai engine.
  Các mục corridor-3 và nghiệm thu cũ bên dưới là lịch sử, không phải trạng thái mới.
- API local: heuristic 13/13 đơn với ba sự kiện; Graph-MAPPO khôi phục đúng
  trạng thái paused sau restart, tiếp tục hoàn tất 12/12 đơn.
- Backup/restore PostgreSQL sang database rỗng riêng: số dòng cả 7 bảng khớp.
- Replay Graph-MAPPO kiểm tra desktop/mobile 390×844: tua tới 107s, 12 đơn đã giao,
  không overflow ngang hoặc console error.
- Gói bàn giao: `runs/multi-uav-corridor4-local.zip` tạo từ commit phát hành.
  Vercel chỉ frontend/replay; backend/PostgreSQL local, NVIDIA chưa chạy.


### Campus 3D từ Drive (2026-12-07)

- Nguồn thực: `unity_blender_model/utc3_6_7.fbx` từ Drive người dùng, 401 mesh;
  file `utc3.blend` thiếu 13 thư viện liên kết nên không dùng làm bản xuất.
- Trang `/campus.html`, liên kết Campus 3D từ dashboard: tìm 12 địa điểm,
  chọn tòa nhà, toàn cảnh, nhìn từ trên cao, xoay/zoom, nhãn và tải GLB.
- Model web 15,234,060 bytes, 22 primitives/21 materials sau gộp;
  không simplify geometry, Draco có lượng tử hóa và texture tối đa 2048 px.
- Bản chỉnh sửa đầy đủ local: `runs/utc-campus-ready.blend`; nguồn giữ nguyên
  trong `data/raw/utc-campus/`. Pipeline/provenance: `docs/data/CAMPUS_3D.md`.
- Đã xem model trên trình duyệt, thử tìm `hoi truong`, focus Hội trường,
  top view, nhãn; kiểm tra viewport 390×844 không tràn ngang, console không lỗi.
- Chưa georeference/kiểm chứng kích thước khảo sát; chưa đưa geometry thành
  collision/obstacle cho core và chưa gắn đường bay demo lên trường thật.
- Bộ GLB/preview trong `web/assets/campus` là tài sản phát hành có chủ đích;
  không commit FBX/Blender gốc hoặc Blender portable.


### Sửa core sau review (2026-12-07)

- Engine ở mốc cũ `corridor-3`: chung tick-based feasibility cho Greedy/ALNS,
  forecast khớp chuyển động có thời gian lẻ, terminal không còn bị prepare/event sửa.
- Resume giữ incumbent best; CLI/suite train có sự kiện động theo seed.
- Đã chạy 35 tests: 34 đạt, 1 PostgreSQL bỏ qua do chưa cấu hình DB test local.
  Đã chạy training process workers 2→4 UAV, 160 env steps, 16 sự kiện động.
- Mô phỏng động trên seeds 20001–20003: 4 UAV Greedy và ALNS đều 13/13 đơn.
  8 UAV Greedy giao 40/41/46 trên 51 đơn, ALNS 44/49/46; cả sáu run failed,
  không có bước vi phạm khoảng cách. Chưa khắc phục đầy đủ bài toán scale-8.
- Phần scheduler chưa đưa chờ do xung đột vào kiểm tra deadline/pin của lịch;
  model vẫn chọn hướng bay, chưa học phân đơn. Không coi lượt sửa này là đã
  giải quyết mọi hạn chế thuật toán hoặc đã train model đạt chất lượng.
- Snapshot corridor-2 chỉ replay; không restore live vào engine mới.
  Checkpoint đóng gói và báo cáo nghiệm thu bên dưới vẫn là artifacts cũ.
- Các thay đổi đợt này thuộc core/backend/scripts; không thay frontend/Vercel.
- Sửa tiếp năng lượng chờ tại pad: không tính hover khi đã đỗ tại home,
  vẫn tính pickup/delivery và chờ ngoài pad. 18 test engine đạt sau sửa này.
  Chạy lại 8 UAV: Greedy giao 41/41/48, ALNS 45/49/45 trên 51 đơn;
  sáu run vẫn energy_exhausted, không có bước vi phạm khoảng cách.
  Cần giải quyết chờ/xung đột và dự trữ năng lượng khi thực thi, không chỉ
  tăng ngân sách training. Các số trước đó là kết quả trước sửa năng lượng pad.

### Mốc nghiệm thu trước sửa core

- Remote: `ngducmanh21/Multi_UAV_Coordination`, nhánh `main`.
- Mốc triển khai trước lần thêm instructions này: `a0190ae`.
- Engine online, Greedy/ALNS, IPPO/MAPPO/Graph-MAPPO, PostgreSQL,
  history/recovery/backup, Docker/Compose/Caddy/Render và scripts NVIDIA đã có.
- Test ở mốc đó: 29 Python, 12 JavaScript; CI baseline Python 3.10/3.12,
  online PostgreSQL/training-resume và container đều đạt.
- CI bằng chứng: https://github.com/ngducmanh21/Multi_UAV_Coordination/actions/runs/47592396218

## Kết quả và giới hạn

- Nghiệm thu HTTP/WebSocket heuristic + ALNS: 13/13 đơn, 3 sự kiện động,
  không có bước vi phạm khoảng cách trong mô hình; đã thử restart và restore DB.
- Đã chạy CPU pilot 3 phương pháp × 3 seeds. Checkpoint học chưa hội tụ,
  kết quả kém heuristic; không coi việc test code đạt là thuật toán đã tốt.
- Chưa training trên NVIDIA thật; chưa có backend public được triển khai.
- Vercel phục vụ frontend/replay. Local live dùng
  `http://127.0.0.1:8000/app/simulation.html` khi backend đang chạy.
- Không giả định process hoặc PostgreSQL của phiên trước vẫn đang chạy;
  kiểm tra health và làm theo `docs/online/IMPLEMENTATION.md` để khởi động.

## Artifacts và tiếp tục

- `models/manifest.json`: checkpoint đóng gói và hash.
- `docs/online/acceptance-results/`: kết quả đo đã chọn và evidence service.
- `runs/acceptance-training/`: artifacts CPU đầy đủ trên máy local, Git bỏ qua.
- `runs/multi-uav-local-deployment.zip`: gói local từng tạo từ `a0190ae`,
  không tự cập nhật theo Git. Tạo lại nếu cần gói gồm thay đổi mới.
- Không lưu token hoặc connection string trong file này. Cách lấy cấu hình
  local được mô tả trong tài liệu triển khai.

Phiên sau tiếp tục theo yêu cầu mới của người dùng. Nếu mục tiêu là cải thiện
model, kiểm tra learning setup và ngân sách trước; không tuyên bố GPU/public
đã sẵn sàng chỉ vì scripts hoặc cấu hình triển khai đã tồn tại.
