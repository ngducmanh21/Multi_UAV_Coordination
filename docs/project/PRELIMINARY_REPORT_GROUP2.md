# BÁO CÁO SƠ BỘ NHÓM 2

## Nghiên cứu và tối ưu hóa thuật toán điều phối đa UAV trên Campus UTC

*Dự án Multi UAV Coordination · Nhóm 2 · Cập nhật 2026-12-30*

> **Trạng thái số liệu:** Toàn bộ **25/25 lượt benchmark công bằng** (5 phương pháp × 5 kịch bản trên **cùng mô hình năng lượng 3D** `3d_payload_vertical` và **cùng mạng 11 trạm đổi pin**) đã được chạy thật và lưu tại [`benchmark_group2_results.json`](benchmark_group2_results.json). Hai thuật toán mới (**Tabu Search** và **Genetic Algorithm**) cùng toàn bộ `test_dpdptw.py` đạt **16/16 unit tests OK**.

---

## 1. Phạm vi và thuật toán đang sử dụng

### 1.1. Kiến trúc thuật toán hiện tại: Bi-Layer Rolling-Horizon D-PDPTW

Hệ thống [`core/online/pdptw.py`](../../core/online/pdptw.py), [`hub_workflow.py`](../../core/online/hub_workflow.py) và [`reservations.py`](../../core/online/reservations.py) giải bài toán **D-PDPTW** (nhận–trả đa điểm động có cửa sổ thời gian) trên đồ thị hành lang 3D `CAMPUS_CORE` (`2.045` nút, `3.991` cạnh, `23` bãi, `4` ô sạc `H1..H4`, `3` tầng độ cao `35/65/105 m`) theo chu kỳ cửa sổ trượt $\Delta T = 10\text{ s}$ (`total_time_budget_s = 1,2 s/chu kỳ`):

- **Tầng trên (Assignment & Sequencing):**
  - Khóa tiền tố đã cam kết (`vehicle_commitment`: cạnh đang bay dở hoặc tác vụ đang phục vụ tại bãi).
  - Xây dựng nghiệm bằng **Regret-2 Insertion** (`upper_time_budget_s = 0,25 s`), giới hạn `max_window_orders = 16` đơn chờ và `max_orders_per_uav = 3` đơn/UAV.
  - Cải tiến cục bộ bằng **Pair-ALNS** (`alns_time_budget_s = 0,15 s`, `12` vòng, 3 toán tử phá hủy: ngẫu nhiên, xấu nhất, Shaw relatedness) trên các cặp `(pickup, delivery)` chưa khóa thuộc mức `normal`.
  - **Priority Tier Gate:** khóa trần thời gian giao theo tầng `Khẩn cấp (urgent)` → `Quan trọng (important)` → `Bình thường (normal)`, ưu tiên phân tán đơn khẩn sang UAV rảnh trước khi ghép tuyến.
- **Tầng dưới (Space–Time Reservation & Energy Feedback):**
  - Đặt chỗ không gian–thời gian theo ưu tiên (`uav_priority`) đảm bảo giãn cách liên tục $\ge 6,0\text{ m}$ và khóa độc chiếm bãi `[t_arrive, t_arrive + t_service]`.
  - Giải xung đột 3 lớp: giảm tốc `[1,8–3,0] m/s` (`[1.0, 0.8, 0.6]`), đổi nhánh tránh phạt mềm, và trì hoãn cất cánh `(30, 60, 90) s`.
  - **Energy Feedback:** nếu pin dự kiến về hub sau khi giảm tốc/chờ thấp hơn ngưỡng dự phòng `15%` (`4,5 Wh`), cặp `(order, uav)` bị đưa vào `forbidden_pairs` và trả ngược lên Tầng trên.
- **Mạng lưới 11 trạm đổi pin tự động** ([`battery_stations.py`](../../core/online/battery_stations.py)): `P-HUB` (`8` pin) + 10 bãi hiện trường (`3–4` pin/trạm, tổng `42` khay), đổi pin nhanh `10 s` khi pin `≤ 65%` tại bãi (`≤ 95%` tại hub) và sạc lại trong khay `0,08 Wh/s`.

### 1.2. Khả năng mở rộng và điều kiện cần thiết để phát triển

| Trục mở rộng | Hiện trạng | Giới hạn / Nút thắt | Điều kiện cần để phát triển |
| --- | --- | --- | --- |
| **Số lượng UAV** | Đã kiểm chứng mượt với `4` UAV; đã chạy thử `8` UAV trong nghiên cứu | Tái lập lịch đặt chỗ ở `8` UAV có lúc vượt `7 s` | Chuyển chỉ mục đặt chỗ sang cập nhật gia tăng (incremental reservation) để giữ `P95 < 1,2 s` |
| **Mật độ đơn hàng** | Giới hạn API `50` đơn/ca, cửa sổ tối ưu `16` đơn/chu kỳ | Cửa sổ cố định có thể bỏ sót tối ưu toàn cục khi tải dồn >50 đơn | Cơ chế cửa sổ thích nghi theo độ khẩn và phân cụm theo vùng lấy/trả |
| **Mạng hành lang & quy mô bản đồ** | `CAMPUS_CORE` cố định (`2.045` nút, `3.991` cạnh, hash SHA-256) | Dùng Dijkstra lặp lại có cache | Chuyển sang A* / contraction hierarchies khi mở rộng liên khu/đô thị |
| **Học tăng cường (MARL)** | `Graph-MAPPO v2` mới chạy CPU pilot, chỉ học bước di chuyển | Chậm hơn heuristic về thời gian chờ (`+31,4%`) | Huấn luyện đa seed trên GPU NVIDIA thật và mở rộng sang học phân đơn/nhường trục |
| **Hạ tầng triển khai** | Backend chạy local (`PostgreSQL` hoặc `-JsonOnly`) | Chưa có backend HTTPS public / UAV thật | Chuẩn hóa dữ liệu đo thực nghiệm công suất pin và triển khai backend HTTPS/PostgreSQL |

### 1.3. Tổng quan nghiên cứu Trung Quốc và quốc tế (Literature Review)

Bối cảnh *kinh tế tầm thấp* (*Low-Altitude Economy / 低空经济*) tại Trung Quốc (Meituan, SF Express, các nhóm Beihang, Tsinghua, GDUT, PolyU) thúc đẩy mạnh các mô hình giao hàng đô thị dùng mạng hành lang an toàn, tủ nhận hàng và trạm đổi pin tự động:

| Công trình | Bài toán & Phương pháp chính | Điểm giao thoa / Bài học cho dự án |
| --- | --- | --- |
| **Mulumba et al. (2024)**, *Computers & OR* | Drone-assisted PDP giải bằng ALNS | Khẳng định ALNS là chuẩn metaheuristic mạnh cho ghép cặp nhận–trả có UAV |
| **Meng et al. (2024)**, *EJOR* | Multi-visit drone-assisted PDPTW | Cơ sở lý thuyết cho `route_stops` đa điểm dừng có cửa sổ thời gian |
| **Chen, Zheng & Zhang (2025)**, *Mathematics* 13(20):3243, `10.3390/math13203243` | Multi-Depot Battery Swapping Cabinet LRP (`BSC-LRP`), Improved Branch-and-Price | Hướng nâng cấp từ 11 trạm cố định sang tối ưu đồng thời vị trí & số khay pin |
| **Yao, Ding & Zhao (2026)**, `arXiv:2608.11477` (case study Thâm Quyến) | Stochastic Corridor Time Network Capacity Planning, Benders decomposition | Trùng khớp bài toán đặt chỗ hành lang theo khung thời gian (Tầng dưới) |
| **Pillac et al. (2013)**, *EJOR* 225(1):1–11 | Tổng quan Dynamic VRP & rolling-horizon | Nền tảng thiết kế cửa sổ trượt `ΔT = 10 s` và điểm cam kết |

---

## 2. Các yếu tố ảnh hưởng đến vận hành UAV

1. **Năng lượng (mô hình vật lý 2 chiều):**
   - Trong mô hình `3d_payload_vertical`:
     $$P(m_{\text{UAV}} + m_e, v_h, v_z) = 2,4\,(m_{\text{UAV}} + m_e)^{3/2} + 0,2\,v_h^2 + P_{\text{vertical}}(m_{\text{UAV}} + m_e, v_z)$$
   - Tải trọng thay đổi sau mỗi điểm dừng (`+m_i` tại `pickup`, `-m_i` tại `delivery`) nên việc **trả kiện nặng sớm** giúp giảm trực tiếp điện năng tiêu thụ.
   - Đổi pin nhanh `10 s` tại hiện trường thay thế sạc chậm `0,05 Wh/s` tại hub: ở ca 50 đơn (`07_shift_50_orders`), `charge_uav_s` giảm từ `2.640 s` xuống `4 s`, tổng chuyến giảm từ `22` xuống `6`, `energy_feedback` giảm từ `109` xuống `3`.
2. **Vận đơn (đặc tính đơn hàng):**
   - Khối lượng tối đa `3,0 kg/UAV`, kích thước khay `40 × 30 × 25 cm`.
   - Mức ưu tiên 3 tầng (`urgent`, `important`, `normal`) ảnh hưởng trực tiếp tới thứ tự phân công, quyền chiếm UAV rảnh và số lần đảo thứ tự (`inversions`).
   - Cấu trúc ghép điểm (`same-pad` vs. `cross-pad`) quyết định hệ số gom đơn/chuyến (`orders_per_trip`).
3. **Thời gian (cửa sổ & độ trễ động):**
   - Hạn giao (`deadline_s`) quyết định độ khẩn (`slack_boost`) và tỷ lệ quá hạn (`expired`).
   - Thời gian phục vụ bãi (`service_time_s = 2 s`), thời gian đổi pin (`10 s`), và giảm tốc xử lý xung đột (`1,8–3,0 m/s`) tác động trực tiếp lên makespan và thời gian chờ bãi.
4. **Hành lang & sự cố:**
   - Đóng đoạn hành lang giữa chuyến làm tăng quãng đường vòng, có thể kích hoạt `Energy Feedback` hoặc giữ ca nếu bãi bị cô lập (`Ca 08`: đóng cạnh `310 ↔ 2042`).

---

## 3. Tổng hợp và so sánh các mô hình/thuật toán (Input → Problem → Output → Comparison)

Nhóm 2 chuẩn hóa **05 mô hình/thuật toán** chạy trên cùng engine `HubWorkflowEnv`, cùng đồ thị `CAMPUS_CORE`, cùng mô hình năng lượng 3D (`force_3d_energy = True`) và cùng mạng 11 trạm đổi pin qua cờ `upper_solver` trong [`core/online/pdptw.py`](../../core/online/pdptw.py) và [`metaheuristics.py`](../../core/online/metaheuristics.py):

### 3.1. Mô tả từng mô hình theo chuẩn Input / Problem / Output

*(Ghi chú chi tiết cơ chế hoạt động từng bước của cả 5 thuật toán — **Greedy 3D**, **Regret-2 Insertion**, **Pair-ALNS**, **Tabu Search**, **Genetic Algorithm** cùng **Tầng dưới dùng chung** — đã được trình bày đầy đủ trong Mục 3.0 của bản Word [`PRELIMINARY_REPORT_GROUP2.docx`](PRELIMINARY_REPORT_GROUP2.docx).)*

**Tóm tắt cơ chế hoạt động chính:**
- **`Greedy 3D`:** duyệt đơn chờ → gán ngay cho UAV rảnh có chi phí cục bộ thấp nhất; độ phức tạp `O(|I|·|K|)`; không chèn động đa điểm và không tái sắp xếp lại.
- **`Regret-2`:** duyệt theo tầng `urgent → important → normal`; tính `Regret(o) = (Δc2 − Δc1) + slack_boost`; chèn đơn có tiếc nuối lớn nhất vào UAV tốt nhất và cập nhật sàn ETA.
- **`Pair-ALNS` (Ropke & Pisinger, 2006):** khởi tạo từ `Regret-2`; lặp *Destroy → Repair* (`12` vòng, `0,15 s`) với 3 toán tử phá hủy thích nghi (*Random*, *Worst-cost*, *Shaw relatedness*), tái chèn bằng `Regret-2`, chấp nhận kiểu Simulated Annealing (`T: 50 → 1`).
- **`Tabu Search` (Glover, 1989/1990):** khởi tạo từ `Regret-2`; mỗi vòng (`max_iter=16`, `0,15 s`) lấy mẫu lân cận *Relocate* (tối đa 5 cặp) và *Inter-UAV Swap* (tối đa 4 cặp chéo), cấm lặp qua danh sách tabu (`tabu_tenure=5`) kèm tiêu chuẩn *aspiration* nếu phá kỷ lục toàn cục.
- **`Genetic Algorithm` (Goldberg, 1989):** quần thể `pop_size=10` (hạt giống 0 từ `Regret-2`), `generations=8` trong `0,15 s`; chọn lọc giải đấu (`size=2`), lai ghép bảo toàn cặp (giữ 50% từ Parent A, chèn phần còn lại ưu tiên UAV của Parent B), đột biến gỡ–chèn lại 1–2 cặp (`p=0,35`), giữ lại cá thể tốt nhất (`elitism=1`).
- **Tầng dưới dùng chung:** `Prioritized Planning` (giãn cách `≥ 6,0 m`, khóa bãi độc chiếm, giải xung đột 3 lớp: giảm tốc `[1,0 / 0,8 / 0,6]` → đổi nhánh → hoãn cất cánh `30/60/90 s`), `Energy Feedback` (`forbidden_pairs` khi pin dự kiến `< 15%`), và đổi pin nhanh `10 s`.

| Mô hình | **Input** | **Problem (Cơ chế giải)** | **Output** |
| --- | --- | --- | --- |
| **1. Greedy (`legacy_greedy` / `greedy_3d`)** | Danh sách đơn chờ, vị trí/pin UAV, đồ thị `CAMPUS_CORE` | Chọn nhanh UAV & đơn theo thứ tự ưu tiên/khoảng cách gần nhất, không chèn động đa điểm và không tối ưu lại chuỗi dừng | Phân công đơn–UAV tức thời, thời gian tính thấp nhưng dễ đảo ưu tiên khi có đơn khẩn đến sau |
| **2. D-PDPTW Regret-2 (`regret2`)** | Cửa sổ `≤16` đơn chờ, tiền tố khóa `commits`, `forbidden_pairs`, sàn ETA tầng ưu tiên cao | Chèn lặp từng cặp `(pickup, delivery)` theo chỉ số tiếc nuối `Regret-2` + `slack_boost`; **không** chạy vòng cải tiến metaheuristic | Chuỗi `route_stops` đa điểm thỏa coupling, precedence, tải, hạn và pin 15%; nhanh và ổn định |
| **3. D-PDPTW Pair-ALNS (`alns`)** | Nghiệm khởi tạo từ `Regret-2`, ngân sách `0,15 s`, `12` vòng, `3` toán tử phá hủy | Phá hủy–sửa chữa thích nghi theo cặp (`random`, `worst`, `Shaw`) với chấp nhận kiểu Simulated Annealing trên cặp `normal` chưa khóa | Nghiệm cải thiện gom tuyến/giảm năng lượng, cân bằng tốt giữa chất lượng và độ trễ |
| **4. D-PDPTW Tabu Search (`tabu`)** *(mới code)* | Nghiệm khởi tạo từ `Regret-2`, ngân sách `0,15 s`, `max_iter=16`, `tabu_tenure=5` | Tìm kiếm lân cận có bộ nhớ (`Relocate` + `Swap` liên UAV) kèm danh sách tabu và tiêu chuẩn aspiration (cho phép nếu phá kỷ lục toàn cục) | Tránh lặp lại nghiệm cục bộ, phù hợp khi nhiều UAV cạnh tranh cùng nhóm đơn `normal` |
| **5. D-PDPTW Genetic Algorithm (`ga`)** *(mới code)* | Quần thể khởi tạo (`pop_size=10`, hạt giống từ `Regret-2`), `generations=8`, `mutation_rate=0,35` | Chọn lọc giải đấu (tournament), lai ghép bảo toàn cặp & kế thừa UAV cha mẹ, đột biến relocate/swap, bảo lưu ưu tú (elitism = 1) | Đa dạng hóa không gian nghiệm rộng hơn, nhưng chi phí đánh giá mỗi thế hệ cao hơn dưới time budget ngắn |

*(Ngoài 5 mô hình tầng trên, nhánh nghiên cứu còn đối chứng **Graph-MAPPO v2 + Joint Shield** ở tầng điều phối chuyển động — xem Mục 3.3.)*

### 3.2. Comparison — Kết quả định lượng đã kiểm chứng

**Bảng A — Đối chứng 3 cấu hình đã chạy từ [`benchmark_results.json`](benchmark_results.json):**

| Kịch bản | Phương pháp | Giao / Tổng | Makespan (s) | Avg giao (s) | Max khẩn (s) | Đảo (khẩn, QT) | Đổi pin | Sạc hub (s) | Wh/đơn | T/g dispatch TB (ms) | Vi phạm |
| --- | --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `01_priority_deadline` | `legacy_greedy`* | 5/5 | 374 | 235,4 | 374 | (4, 3) | 0 | 89 | 2,10 | 671,23 | 0 |
| `01_priority_deadline` | `dpdptw_hub_charge` | 4/5 | 302 | 230,5 | **184** | **(0, 0)** | 0 | 226 | 5,62 | **169,89** | 0 |
| `01_priority_deadline` | `dpdptw_battery_swap` | 4/5 | 302 | 230,5 | **184** | **(0, 0)** | 3 | **0** | 5,62 | 232,72 | 0 |
| `05_mid_12_orders` | `legacy_greedy`* | 12/12 | 620 | 377,3 | 338 | (6, 5) | 0 | 245 | 1,58 | 112,90 | 0 |
| `05_mid_12_orders` | `dpdptw_hub_charge` | 12/12 | 899 | 543,8 | **326** | **(0, 1)** | 0 | 454 | 4,38 | 1468,83 | 0 |
| `05_mid_12_orders` | `dpdptw_battery_swap` | 12/12 | 800 | 497,9 | **326** | (1, 3) | 4 | **27** | 4,11 | 1569,37 | 0 |
| `06_burst_30_a1` | `legacy_greedy`* | 30/30 | 1310 | 593,1 | 404 | (22, 25) | 0 | 412 | 1,48 | 147,04 | 0 |
| `06_burst_30_a1` | `dpdptw_hub_charge` | 30/30 | 1958 | 1005,0 | **351** | **(0, 1)** | 0 | 1360 | 3,76 | 1212,44 | 0 |
| `06_burst_30_a1` | `dpdptw_battery_swap` | 30/30 | 1710 | 935,6 | **351** | **(0, 3)** | 9 | **25** | 3,55 | 2038,24 | 0 |
| `07_shift_50_orders` | `legacy_greedy`* | 50/50 | 1930 | 828,1 | **242** | (13, 47) | 0 | 520 | 1,28 | 199,82 | 0 |
| `07_shift_50_orders` | `dpdptw_hub_charge` | 50/50 | 2620 | 1119,8 | **242** | (1, 0) | 0 | 2640 | 3,44 | 542,96 | 0 |
| `07_shift_50_orders` | `dpdptw_battery_swap` | 50/50 | **1656** | 973,9 | **242** | **(1, 0)** | 12 | **4** | **2,81** | 1482,14 | 0 |
| `dyn_midflight_urgent` | `legacy_greedy`* | 19/19 | 1264 | 612,9 | 578 | (2, 0) | 0 | 484 | 1,89 | 23,90 | 0 |
| `dyn_midflight_urgent` | `dpdptw_hub_charge` | 19/19 | **732** | **408,7** | **183** | **(0, 0)** | 0 | 659 | 2,83 | 734,78 | 0 |
| `dyn_midflight_urgent` | `dpdptw_battery_swap` | 19/19 | **732** | **408,7** | **183** | **(0, 0)** | 4 | **75** | 2,83 | 600,89 | 0 |

*\*Lưu ý quan trọng:* trong file cũ `benchmark_results.json`, `legacy_greedy` dùng mô hình pin `linear_legacy` (nhẹ hơn nhiều so với `3d_payload_vertical`: `1,28` vs. `2,81 Wh/đơn` ở 50 đơn). Khi so sánh công bằng trên **cùng mô hình 3D**, dùng [`scripts/benchmark_group2.py`](../../scripts/benchmark_group2.py) (`force_3d_energy=True`).

**Bảng B — Benchmark công bằng 5 phương pháp × 5 kịch bản (cùng mô hình năng lượng 3D + cùng mạng 11 trạm đổi pin, từ [`benchmark_group2_results.json`](benchmark_group2_results.json)):**

| Kịch bản | Phương pháp | Giao / Tổng | Makespan (s) | Avg giao (s) | Max khẩn (s) | Đảo (khẩn, QT) | Wh/đơn | Đổi pin | Dispatch TB (ms) | Vi phạm |
| --- | --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `01_priority_deadline` | `greedy_3d` | 5/5 | 374 | **235,4** | 374 | (4, 3) | **4,58** | 3 | 1368,45 | 0 |
| `01_priority_deadline` | `regret2` | 4/5 | **343** | 240,5 | **184** | **(0, 0)** | 5,65 | 3 | **599,42** | 0 |
| `01_priority_deadline` | `pair_alns` | 4/5 | **343** | 240,5 | **184** | **(0, 0)** | 5,65 | 3 | 603,29 | 0 |
| `01_priority_deadline` | `tabu_search` | 4/5 | **343** | 240,5 | **184** | **(0, 0)** | 5,65 | 3 | 599,88 | 0 |
| `01_priority_deadline` | `ga` | 4/5 | **343** | 240,5 | **184** | **(0, 0)** | 5,65 | 3 | 602,33 | 0 |
| `05_mid_12_orders` | `greedy_3d` | 12/12 | **620** | **377,3** | 338 | (6, 5) | **3,25** | 3 | **300,79** | 0 |
| `05_mid_12_orders` | `regret2` | 12/12 | 1025 | 599,1 | **326** | (0, 2) | 4,13 | 4 | 2895,91 | 0 |
| `05_mid_12_orders` | `pair_alns` | 12/12 | 950 | 501,8 | **326** | (0, 2) | 4,12 | 4 | 2800,20 | 0 |
| `05_mid_12_orders` | `tabu_search` | 12/12 | 1156 | 610,4 | **326** | **(0, 0)** | 4,21 | 5 | 3056,07 | 0 |
| `05_mid_12_orders` | `ga` | 12/12 | 988 | 587,0 | 328 | **(0, 0)** | 4,28 | 6 | 2765,81 | 0 |
| `06_burst_30_a1` | `greedy_3d` | 30/30 | **1314** | **598,6** | 404 | (22, 25) | **3,00** | 8 | **495,02** | 0 |
| `06_burst_30_a1` | `regret2` | 30/30 | 1573 | 926,3 | **351** | **(0, 0)** | 3,45 | 9 | 2975,65 | 0 |
| `06_burst_30_a1` | `pair_alns` | 30/30 | 1637 | 933,1 | **351** | (0, 1) | 3,37 | 9 | 2937,42 | 0 |
| `06_burst_30_a1` | `tabu_search` | 30/30 | 1575 | 907,0 | **351** | (0, 1) | 3,51 | 10 | 2725,92 | 0 |
| `06_burst_30_a1` | `ga` | 30/30 | 1789 | 958,5 | **351** | (0, 1) | 3,69 | 10 | 2972,27 | 0 |
| `07_shift_50_orders` | `greedy_3d` | 50/50 | 1861 | **842,2** | **242** | (13, 46) | 2,92 | 11 | **356,70** | 0 |
| `07_shift_50_orders` | `regret2` | 50/50 | 1594 | 878,8 | **242** | **(0, 0)** | 2,76 | 11 | 1805,63 | 0 |
| `07_shift_50_orders` | `pair_alns` | 50/50 | 1655 | 851,7 | **242** | **(0, 0)** | **2,66** | 12 | 1195,11 | 0 |
| `07_shift_50_orders` | `tabu_search` | 50/50 | 1863 | 956,5 | **242** | (0, 8) | 2,91 | 12 | 2146,68 | 0 |
| `07_shift_50_orders` | `ga` | 50/50 | **1504** | 907,1 | **242** | (1, 0) | 2,73 | 11 | 1644,85 | 0 |
| `dyn_midflight_urgent` | `greedy_3d` | 19/19 | 1041 | 596,7 | 578 | (2, 0) | 3,58 | 7 | **53,84** | 0 |
| `dyn_midflight_urgent` | `regret2` | 19/19 | 792 | **424,2** | 224 | **(0, 0)** | **2,95** | 5 | 1638,05 | 0 |
| `dyn_midflight_urgent` | `pair_alns` | 19/19 | 925 | 477,2 | 261 | **(0, 0)** | 3,22 | 6 | 1042,87 | 0 |
| `dyn_midflight_urgent` | `tabu_search` | 19/19 | **779** | 431,5 | 202 | **(0, 0)** | 2,97 | 5 | 794,84 | 0 |
| `dyn_midflight_urgent` | `ga` | 19/19 | 819 | 426,9 | **186** | **(0, 0)** | 3,09 | 5 | 1428,32 | 0 |

![So sánh 5 phương pháp điều phối trên cùng mô hình năng lượng 3D](figures/fig9_group2_comparison.svg)
*Hình 1. So sánh Makespan (50 đơn), năng lượng/đơn (50 đơn) và thời gian giao đơn khẩn tối đa (chèn khẩn giữa chuyến) giữa 5 phương pháp trên cùng mô hình năng lượng 3D và mạng 11 trạm đổi pin.*

### 3.3. Nhận định & lựa chọn phương án tối ưu nhất

1. **Tất cả 25/25 lượt đạt `0` bước vi phạm giãn cách** ($\ge 6,0\text{ m}$), xác nhận độ an toàn ổn định của Tầng dưới và mạng 11 trạm đổi pin.
2. **Vì sao không nên chọn `greedy_3d` cho vận hành thực tế?** Dù nhanh và ít tốn năng lượng nhất khi dồn 100% đơn về cùng bãi `P-A1` (`06_burst_30_a1`: `1314 s`, `3,00 Wh/đơn`), `greedy_3d` vi phạm nghiêm trọng thứ tự ưu tiên: `(22, 25)` đảo ở 30 đơn, `(13, 46)` đảo ở 50 đơn, và để đơn thuốc khẩn đến giữa chuyến bị kéo dài tới **`578 s`** (gấp **3,1×** `ga` `186 s` và gấp **2,9×** `tabu_search` `202 s`).
3. **So sánh 4 bộ giải D-PDPTW Bi-Layer (`regret2`, `pair_alns`, `tabu_search`, `ga`):**
   - **`pair_alns` (cân bằng nhất & khuyến nghị mặc định cho hệ thống):** đạt năng lượng thấp nhất ở ca tải lớn `07_shift_50_orders` (**`2,66 Wh/đơn`**, giảm **-8,9%** so với `greedy_3d`), thời gian giao TB thấp nhất trong nhóm D-PDPTW (`851,7 s`), **`0` đảo ưu tiên** `(0, 0)`, và thời gian dispatch TB thấp nhất trong nhóm D-PDPTW ở ca 50 đơn (`1195,11 ms`).
   - **`ga` (tốt nhất về makespan tải lớn & độ trễ khẩn động):** dẫn đầu makespan toàn bảng ở `07_shift_50_orders` (**`1504 s`**, nhanh hơn `greedy_3d` **-19,2%**) và có `max_urgent_s` thấp nhất ở `dyn_midflight_urgent` (**`186 s`**, nhanh hơn `greedy_3d` **-67,8%**).
   - **`tabu_search` (tốt nhất cho ca chèn khẩn giữa chuyến):** đạt makespan thấp nhất ở `dyn_midflight_urgent` (**`779 s`**, nhanh hơn `greedy_3d` **-25,2%**), năng lượng rất thấp (`2,97 Wh/đơn`), dispatch nhanh nhất nhóm D-PDPTW (`794,84 ms`) và `0` đảo ở `05_mid_12_orders` / `dyn_midflight_urgent`. Tuy nhiên kém ổn định hơn khi tải dồn 50 đơn (`1863 s`, `(0, 8)` đảo `important`).
   - **`regret2` (baseline đa điểm nhanh & sạch ưu tiên):** giữ **`0` đảo ưu tiên** trên 4/5 kịch bản, nhưng ở `05_mid_12_orders` makespan cao hơn `pair_alns` (`1025 s` vs. `950 s`) và `Wh/đơn` ở 50 đơn cao hơn `pair_alns` (`2,76` vs. `2,66`).
4. **Đề xuất lựa chọn cuối cùng:** Chọn **`D-PDPTW Bi-Layer (Regret-2 + Pair-ALNS) + Mạng 11 trạm đổi pin`** làm cấu hình vận hành chuẩn (cân bằng nhất về năng lượng, độ trễ và kỷ luật ưu tiên). Có thể kích hoạt **`ga`** hoặc **`tabu_search`** như chế độ tối ưu mở rộng cho các ca tải nặng `≥ 50` đơn hoặc ca chèn đơn khẩn dày đặc.
5. **Đối chứng với nhánh MARL (`Graph-MAPPO v2`):** đạt 15/16 phiên hoàn tất (ngang Heuristic, 0 deadlock), nhưng thời gian chờ cao hơn `+31,4%` và replanning 8 UAV còn chậm — nên hiện tại **Bi-Layer D-PDPTW + Battery Swap** vẫn là lựa chọn tối ưu cho vận hành chính.

### 3.4. Bộ thực nghiệm khoa học bổ sung ([`benchmark_scientific_results.json`](benchmark_scientific_results.json))

![Bộ thực nghiệm khoa học bổ sung](figures/fig11_scientific_suite.png)

1. **Exact Optimality Gap (`4` đơn, `2` UAV tĩnh — duyệt toàn bộ `936` phương án khả thi trong `286,8 ms`):** nghiệm tối ưu toàn cục = **`1.925,18`**. Cả 4 bộ giải (`regret2`, `pair_alns`, `tabu_search`, `ga`) đều đạt **`0,0% gap`**.
2. **Battery Swap Ablation (`07_shift_50_orders`, `pair_alns`, cùng năng lượng 3D):**

| Cấu hình | Makespan (s) | Avg (s) | Wh/đơn | Sạc hub (s) | Đổi pin | Energy FB | Vi phạm |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `hub_charge_only` | 2047 | 820,3 | 2,964 | 2194 | 0 | 109 | 0 |
| `swap_trigger_0.50` | 1696 | 931,2 | 2,753 | 24 | 8 | 17 | 0 |
| `swap_trigger_0.65` | 1644 | 864,1 | 2,754 | 40 | 12 | **0** | 0 |
| `swap_trigger_0.80` | **1591** | 858,3 | **2,600** | **23** | 17 | **0** | 0 |

3. **Budget Sensitivity (`05_mid_12_orders`):** `Pair-ALNS` và `Tabu Search` đều đạt makespan tốt nhất ở mốc `0,30 s` (`847 s` và `843 s`); `GA` cải thiện rõ nhất ở `0,50 s` (`816 s`).
4. **Multi-seed statistical benchmark (`5` seed × `5` phương pháp = `25` lượt, `mean ± std`):**

| Phương pháp | Makespan (s) | Avg giao (s) | Max khẩn (s) | Wh/đơn | Tổng đảo khẩn |
| --- | :---: | :---: | :---: | :---: | :---: |
| `greedy_3d` | 800,4 ± 56,2 | 436,2 ± 32,2 | 389,8 ± 84,0 | **3,720 ± 0,060** | 3 |
| `regret2` | 854,2 ± 167,2 | 456,1 ± 50,8 | 212,2 ± 51,2 | 3,780 ± 0,280 | **0** |
| **`pair_alns`** | **743,0 ± 169,8** | 460,5 ± 55,6 | **197,0 ± 53,2** | 3,790 ± 0,280 | **0** |
| `tabu_search` | 792,6 ± 125,8 | 463,4 ± 68,5 | 201,0 ± 43,8 | 3,750 ± 0,370 | **0** |
| `ga` | 801,6 ± 142,0 | 471,8 ± 71,7 | 205,2 ± 52,3 | 3,790 ± 0,350 | **0** |

*Ghi chú mở rộng quy mô (`4 → 8 → 16 UAV`, [`benchmark_scale_results.json`](benchmark_scale_results.json)):*

![So sánh thuật toán hiện tại vs Scalable Corridor-ALNS](figures/fig12_scalability_4_8_16.png)

Cài đặt thêm [`core/online/scalable_pdptw.py`](../../core/online/scalable_pdptw.py) kết hợp 3 ý tưởng từ các bài báo 2024–2026: **Time-Expanded Corridor Capacity Index** (`Yao et al., 2026`), **Top-4 Spatial Candidate-UAV Pruning** (`Mulumba et al., 2024; Meng et al., 2024`) và **Swap-Station-Aware Bonus** (`Chen et al., 2025`). Trên cùng bài toán **48 đơn `CAMPUS_CORE`** (`3` lần lặp/cấu hình):

| Đội bay | Thuật toán | Đơn gán / chu kỳ | Dispatch TB (ms) | Tầng dưới (ms) | Wh / đơn | Xung đột giải quyết |
| :---: | --- | :---: | :---: | :---: | :---: | :---: |
| **4 UAV** | `current_pair_alns` | 4,0 / 48 | 1.355,0 | — | — | — |
| **4 UAV** | **`scalable_corridor_alns`** | **12,0 / 48 (3,0×)** | **566,8 (−58,2%)** | **5,2** | 3,738 | 2 |
| **8 UAV** | `current_pair_alns` | 1,0 / 48 | 539,5 | — | — | — |
| **8 UAV** | **`scalable_corridor_alns`** | **23,0 / 48 (23×)** | 854,4 | **8,5** | 3,374 | 6 |
| **16 UAV** | `current_pair_alns` | 1,0 / 48 | 682,7 | — | — | — |
| **16 UAV** | **`scalable_corridor_alns`** | **33,0 / 48 (33×)** | 1.130,4 | **12,5** | **3,157 (−15,5%)** | 10 |

- **Phát hiện quan trọng:** Tầng dưới `TimeExpandedCorridorIndex` tăng gần tuyến tính (`5,2 ms → 8,5 ms → 12,5 ms` khi đội bay tăng gấp 4 lần từ `4 → 16 UAV`), trong khi `Wh/đơn` giảm `15,5%` nhờ pruning chọn UAV gần nhất & ưu tiên trạm đổi pin sẵn sàng. *Lưu ý:* `bucket_s = 10 s` là bộ lọc lập lịch nhanh; khâu thực thi vẫn cần lớp kiểm chứng va chạm liên tục `≥ 6 m` của `reservations.py` để giữ an toàn tuyệt đối.

---

## 4. Phương án kết hợp thuật toán (Hybridization)

Hệ thống kết hợp theo **3 lớp bổ trợ nhau**, mỗi lớp giải quyết đúng điểm yếu của lớp kia:

1. **Xây dựng + Cải tiến (Tầng trên):** `Regret-2` tạo nghiệm hợp lệ rất nhanh và giữ chặt ưu tiên; `Pair-ALNS` / `Tabu Search` / `GA` chỉ tinh chỉnh trên tập cặp `normal` chưa khóa trong time budget cứng (`0,15 s`), tránh rủi ro trễ đơn khẩn và tránh vi phạm điểm cam kết.
2. **Tối ưu + Vật lý an toàn (Bi-Layer Feedback):** Tầng trên không tự nhìn thấy xung đột không gian–thời gian chi tiết; Tầng dưới kiểm chứng bằng `Prioritized Planning` + khóa bãi độc chiếm + giảm tốc, rồi đẩy `forbidden_pairs` ngược lại Tầng trên (`Energy Feedback`).
3. **Định hướng lai MARL (Nghiên cứu):** Giữ nguyên phân đơn D-PDPTW ở tầng trên, thay điều phối bước chuyển động cục bộ bằng `Graph-MAPPO` + kiểm tra bắt buộc bởi `Joint Shield` — đảm bảo luôn an toàn giãn cách ngay cả khi policy học đưa hành động chưa tối ưu.

---

## 5. Tối ưu hành lang bay & tuyến phạm vi xa

Trên đồ thị `CAMPUS_CORE` (`3` tầng `35/65/105 m`, `253` cặp bãi giao–nhận; trung vị khoảng cách `325,8 m`), có **`136/253` cặp (`53,8%`)** tiêu tốn trên `20%` dung lượng pin `30 Wh` cho một vòng khứ hồi đầy tải `3 kg`. Bảng dưới đây trích **6 tuyến hành lang xa nhất** tính trực tiếp từ `_leg_profile`:

| Cặp bãi xa nhất | Khoảng cách (m) | Thời gian (s) | E (0 kg) | E (1,5 kg) | E (3 kg) | Hệ số 3 kg / 0 kg |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| `P-TECH ↔ P-ENERGY` | **746,0** | 262 | 2,43 Wh | 3,64 Wh | **4,97 Wh** | **2,04×** |
| `P-LOGISTICS ↔ P-C` | 712,4 | 252 | 2,37 Wh | 3,54 Wh | 4,83 Wh | 2,04× |
| `P-MEDICAL ↔ P-ENERGY` | 669,5 | 235 | 2,28 Wh | 3,39 Wh | 4,62 Wh | 2,03× |
| `P-DORM ↔ P-TECH` | 658,4 | 232 | 2,26 Wh | 3,36 Wh | 4,58 Wh | 2,03× |
| `P-RESEARCH ↔ P-TECH` | 649,1 | 228 | 2,24 Wh | 3,33 Wh | 4,53 Wh | 2,03× |
| `P-B ↔ P-LOGISTICS` | 618,4 | 219 | 2,18 Wh | 3,25 Wh | 4,42 Wh | 2,02× |

*(Tuyến xa nhất `746,0 m` dài gấp `2,29×` trung vị; khi mang tải tối đa `3 kg`, năng lượng tiêu thụ tăng hơn gấp đôi so với bay rỗng.)*

Hướng tối ưu đặc biệt cho **tuyến có phạm vi xa** gồm 4 giải pháp:

1. **Phân tầng chiều bay (`directional_tier_bias`):** tách dòng bay đi/về theo độ cao giúp giảm xung đột đối đầu và giảm chi phí giảm tốc/chờ giữa chặng.
2. **Tối ưu hàm tìm đường có cache:** hiện `_leg_profile` dùng Dijkstra có cache theo `(start, goal, speed, closed)`. Với mạng mở rộng tầm xa, chuyển sang **A\* với heuristic khoảng cách Euclid 3D + ước lượng leo/hạ** để giảm số nút mở rộng.
3. **Cân bằng quãng đường ngang vs. công suất leo/hạ:** chi phí leo (`18 W·s/(kg·m)`) gấp 3 lần chi phí hạ (`6 W·s/(kg·m)`). Với tuyến xa, hàm chi phí hành lang nên tối ưu **năng lượng thực (Wh)** thay vì chỉ tối ưu khoảng cách mét, tránh đổi tầng cao không cần thiết.
4. **Chủ động ghé trạm đổi pin dọc đường (Proactive En-route Swap):** hiện tại `maybe_start_field_swap` chỉ kích hoạt thụ động khi UAV đã đáp tại bãi có trạm và pin `≤ 65%`. Với tuyến xa, cần đưa `expected_swap_node` vào chuỗi `route_stops` ngay ở Tầng trên để mở rộng tầm bay hiệu dụng mà không cần quay về `P-HUB`.

---

## 6. Xuất kết quả sau nhiệm vụ & xử lý vấn đề phát sinh

### 6.1. Xuất kết quả sau khi hoàn thành nhiệm vụ

- **Telemetry chuẩn 7 cột:** `run_id`, `uav_id`, `time_s`, `x`, `y`, `z`, `status` (hệ tọa độ ENU cục bộ).
- **Biên nhận tự động & KPI ca:** mỗi đơn giao xong tự sinh biên nhận; trang **System** và endpoint `GET /api/operations/{run_id}/export` xuất toàn bộ snapshot JSON gồm đơn hàng, chuyến (`trips`), sự kiện (`events`), cảnh báo, chỉ số pin, đổi pin, `min_separation_m` và `separation_violations`.
- **Lưu trữ bền vững:** `PostgresStore` (single-owner advisory lock, kiểm tra checksum migration, chống snapshot cũ ghi đè) hoặc `FileStore` (`-JsonOnly`).

### 6.2. Giải quyết các vấn đề phát sinh trong vận hành

| Sự cố / tình huống phát sinh | Cơ chế xử lý hiện có | Hướng hoàn thiện tiếp |
| --- | --- | --- |
| **Đóng hành lang giữa chuyến** | Tự lập lại tuyến vòng (`Ca 05`: 4 nhiệm vụ đổi tuyến, 0 lượt vào cạnh đóng); nếu bãi bị cô lập thì **giữ ca an toàn** (`Ca 08`) và tự chạy tiếp khi mở lại | Bổ sung cảnh báo sớm ETA trễ khi đường vòng dài hơn ngưỡng |
| **Bảo trì / pin thấp / mất kết nối UAV** | Loại UAV khỏi tập khả dụng, tự chuyển đơn cho UAV khác; giữ ca nếu sự cố nghiêm trọng (`Ca 03`) | Bổ sung kịch bản hạ cánh khẩn tại bãi gần nhất khi mất kết nối kéo dài |
| **Đơn khẩn đến muộn / tranh bãi** | Preempt cặp `normal` chưa khóa, ưu tiên phân tán đơn khẩn, khóa bãi độc chiếm | Đưa dự báo tồn kho pin 10 trạm vào lập lịch chủ động |
| **Mất kết nối backend / restart** | Khôi phục về trạng thái **`paused`** (không tự chạy tiếp nguy hiểm); `_requeue_orphaned_pickups` tự trả đơn treo về hàng đợi | Tự động sao lưu định kỳ và kiểm thử khôi phục trên PostgreSQL riêng |
| **Reset ca nhanh / lỗi nhập Excel** | `POST /api/operations/reset` đưa ca về `t=0`; kiểm tra trước toàn lô Excel (`Ca 04`, `Ca 10`) chặn 100% file lỗi trước khi vào hàng đợi | Xuất file báo cáo lỗi `.xlsx` từng dòng cho người vận hành |

---

## 7. Lệnh tái lập kiểm thử & benchmark

```powershell
cd D:\Multi_UAV_Coordination
.\.venv\Scripts\python.exe -m unittest tests/test_metaheuristics.py tests/test_dpdptw.py -v
.\.venv\Scripts\python.exe -u scripts/benchmark_group2.py
```

Kết quả tái lập: **16/16 unit tests OK** và **25/25 lượt benchmark** đã lưu tại [`docs/project/benchmark_group2_results.json`](benchmark_group2_results.json).
