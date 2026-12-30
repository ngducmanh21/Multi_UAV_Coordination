# Trạng thái bàn giao

Cập nhật 2026-12-30. Kiểm tra nhánh, thay đổi local và health trước khi
tiếp tục một phiên.

## Cập nhật Nhóm 2 (2026-12-30)

- **Bổ sung thuật toán tầng trên D-PDPTW** (`core/online/metaheuristics.py`,
  cờ `upper_solver` trong `core/online/pdptw.py`: `"regret2"`, `"alns"` mặc
  định, `"tabu"`, `"ga"`), cùng cờ tùy chọn `force_3d_energy` trong
  `core/online/hub_workflow.py` để benchmark công bằng trên cùng mô hình năng
  lượng 3D và mạng 11 trạm đổi pin.
- **Kiểm chứng:** `.\.venv\Scripts\python.exe -m unittest tests/test_metaheuristics.py tests/test_dpdptw.py -v`
  đạt **16/16 tests OK**. Benchmark công bằng **5 phương pháp × 5 kịch bản =
  25/25 lượt** (`scripts/benchmark_group2.py`) lưu tại
  `docs/project/benchmark_group2_results.json`, toàn bộ `0` bước vi phạm giãn
  cách `≥ 6 m`.
- **Báo cáo sơ bộ Nhóm 2:** `docs/project/PRELIMINARY_REPORT_GROUP2.md` kèm
  biểu đồ `docs/project/figures/fig9_group2_comparison.svg` và phân tích 6
  tuyến hành lang xa nhất trên `CAMPUS_CORE`.

## Trạng thái hiện tại

- **Vận hành.** Ca Campus dùng mô hình **D-PDPTW trên mạng hành lang phân tầng
  theo kiến trúc Bi-Layer Rolling-Horizon** (`core/online/pdptw.py`,
  `hub_workflow.py`, `reservations.py`): tầng trên dùng Regret-2 Insertion +
  Pair-ALNS (giới hạn thời gian, giữ chặt ràng buộc ghép cặp & thứ tự, cho
  phép chèn đơn động sau điểm cam kết và tái sử dụng chuỗi `route_stops` đa
  điểm nhận–trả); tầng dưới dùng đặt chỗ không gian–thời gian có phân tầng
  chiều bay, điều chỉnh tốc độ `[1.8, 3.0] m/s`, khóa bãi độc chiếm
  (`Terminal Resource Locking`) và vòng phản hồi năng lượng (`Energy Feedback`)
  với mô hình công suất hai chiều `(m_uav + m_e)^1.5 + E_vertical` cùng
  ngưỡng pin dự phòng 15% (`4.5 Wh`). Bổ sung mạng lưới **Trạm đổi pin tự
  động** (`core/online/battery_stations.py`, `campus.py`): `P-HUB` (8 pin)
  cùng 10 điểm giao/nhận tại Campus (`P-A1`, `P-LIBRARY`, `P-MEDICAL`,
  `P-ENERGY`, `P-SPORTS`, `P-B`, `P-C`, `P-DORM`, `P-A8`, `P-LOGISTICS`,
  mỗi trạm 3–4 cục pin) cho phép đổi pin nhanh `10 s` tại hub và ngay tại
  điểm giao/nhận khi pin `≤ 65%`, tự động sạc lại pin cạn trong khay. Tạo
  đơn hoặc nhập Excel từ Missions. [Hướng dẫn chạy](../../HOW_TO_RUN.md)
- **Kiểm chứng gần nhất (2026-12-17).** Trên nhánh `main` (từ `69198ff` +
  D-PDPTW 4 pha + Toàn cảnh lập lịch + khóa trần thời gian giao toàn cục
  theo tầng ưu tiên (`Khẩn cấp` → `Quan trọng` → `Bình thường`) ở cả tầng trên
  lẫn tầng dưới `core/online/pdptw.py` + hiển thị toàn bộ đường bay UAV & Full
  màn 3D + mạng lưới trạm đổi pin tự động + tối ưu mật độ giao diện Live Map,
  đưa `Đội UAV` lên đầu rail, `#toggle-home-alerts` & fallback trạm pin):
  `.\.venv\Scripts\python.exe -m unittest discover -s tests` đạt **81 tests OK**
  (12 skipped cho phần tùy chọn PyTorch/PostgreSQL, gồm test mới
  `test_reset_operations_replaces_active_midflight_shift_with_clean_state` cho
  endpoint `POST /api/operations/reset` & nút **Reset backend** trên Live
  Map / System, 4 test mới trong `tests/continuous_intake/` cho kịch bản chèn
  đơn khẩn giữa chuyến và luồng nhận đơn ngẫu nhiên liên tục, cùng test
  `test_strict_global_priority_delivery_order_50_orders` xác nhận trên bộ 50
  đơn `07-50-shift-capacity.xlsx`: toàn bộ 3 đơn `Khẩn cấp` giao xong tại
  `166–242s`, trước toàn bộ 8 đơn `Quan trọng` `278–494s`, và trước toàn bộ
  đơn `Bình thường` `546s+`, `0` bước vi phạm phân cách); `npm.cmd run check`
  và `npm.cmd run test:contracts` đạt **38/38 pass**; `npm.cmd run build` và
  `git diff --check` sạch; đã khởi động lại backend local và xác nhận `/health`
  cùng `/app/` trả HTTP 200. Đã bổ sung nút **Reset backend** kèm hộp thoại
  xác nhận trên Live Map (`#reset-backend`, `#menu-reset-backend`) và System
  (`#reset-backend`) nối tới `POST /api/operations/reset` (khởi tạo lại ca mới
  sạch từ `t=0 s`, xóa đơn/sự cố hiện tại và nạp đầy pin UAV & 11 trạm đổi
  pin). Đã bổ sung báo cáo kỹ thuật tổng hợp
  ([`REPORT.md`](REPORT.md) & `REPORT_Multi_UAV_Coordination.docx`) và thư mục
  kiểm thử nhận đơn liên tục (`tests/continuous_intake/`). Đã bổ sung script
  benchmark đối chứng 3 phương pháp qua 5 kịch bản
  (`scripts/benchmark_methods.py`, `docs/project/benchmark_results.json`) và cập
  nhật đầy đủ tài liệu Đề xuất ([`PROPOSAL.md`](PROPOSAL.md),
  `docs/project/PROPOSAL_Multi_UAV_DPDPTW.docx`, `fig8_benchmark_comparison.png`). Backend local chạy
  JSON store (`-JsonOnly`) vì máy chưa cài PostgreSQL.
- **Giám sát.** Live Map và System có bảng **Trạm đổi pin & Tình trạng pin**
  (`web/data/batteryStationsModel.js`,
  `web/controls/BatteryStationsPanel.js`,
  `web/styles/battery-stations.css`) theo dõi số cục pin sẵn sàng/đang sạc
  trong từng trạm, trạng thái từng cục pin, số lượt đổi, UAV đang đổi live
  và nút định vị 3D; trên bản đồ 3D Live Map có điểm trạm `⚡` (`#toggle-swap-stations` trong `web/controls/LiveMapLayers.js`) hiển thị số pin sẵn sàng và UAV đang đổi pin trực tiếp. Live Map hiển thị đồng thời đường bay đang hoạt động của mọi
  UAV (`fleetRoutePlans` trong `web/data/liveTracking.js`, vẽ nét đứt mảnh
  và mờ trong `web/controls/LiveMapLayers.js`) kèm nút **Tuyến cả đội**
  (`#toggle-all-routes`), **Xem toàn bộ đường** (`#fit-all-routes`) và nút
  **Full màn 3D** (`#fullscreen` trong `web/app/bootstrap.js`, mở rộng
  `.map-stage` toàn màn hình bằng Fullscreen API kèm fallback viewport
  `.is-fullscreen` và phím `Esc`). Live Map và System có phần **Toàn cảnh
  lập lịch tất cả đơn**
  (`web/data/scheduleModel.js`, `web/controls/ScheduleOverview.js`,
  `web/styles/schedule.css`): hiển thị dòng lịch `route_stops` theo từng UAV,
  bảng tất cả đơn kèm tiến độ/ETA/hạn giao/độ trễ dự kiến, nhãn
  `Chèn động` / `Đổi tuyến` / `Giảm tốc` / `Phản hồi pin`, bộ đếm chu kỳ
  Bi-Layer và bộ lọc theo trạng thái/UAV/ưu tiên/tìm kiếm. Live Map giữ
  nhật ký gần nhất và cảnh báo khoảng cách, giữ ca, đổi tuyến. System có bộ
  lọc nhật ký, telemetry từng UAV và điều khiển sự cố. Camera dùng cùng
  giới hạn Campus và zoom theo vị trí con trỏ.
- **Phạm vi chạy.** Backend PostgreSQL được chuẩn bị cho local. Bản native
  Windows tự kết nối Live Map/System qua loopback. Docker, backend từ xa
  và Simulation Lab dùng token. Vercel phục vụ frontend. Chưa chạy backend
  public hoặc huấn luyện NVIDIA trên hạ tầng thật.
- **Mốc nghiệm thu Live Map.** Đã đạt 30 test JavaScript, 73 test Python
  với PostgreSQL kiểm thử và build tại mốc bổ sung cảnh báo trên Home.
  Bộ Excel đã thử các lô 30/50 đơn, tự đổi tuyến và giữ ca khi khóa lối
  duy nhất. [Các ca và kết quả](../../scenarios/excel/README.md)

README là điểm vào. [Mục lục](../README.md) dẫn tới tài liệu vận hành,
kỹ thuật và nghiên cứu. [Lịch sử kỹ thuật](HISTORY.md) giữ bằng chứng
trước khi rút gọn bàn giao. Lần chỉnh tài liệu này kiểm tra lại nội dung,
liên kết tương đối và Git diff.
