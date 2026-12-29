# BÁO CÁO KỸ THUẬT TỔNG HỢP

# Điều phối, lập lịch động và giám sát đội UAV giao hàng đa điểm theo mô hình D-PDPTW hai tầng trên mạng hành lang Campus 3D

*Dự án Multi UAV Coordination · Trường Đại học Giao thông vận tải (Campus UTC) · Cập nhật kiểm chứng 2026-12-17*

> **Tài liệu đính kèm:** Phiên bản trình bày định dạng Word chuẩn in ấn A4 được xuất tại [REPORT_Multi_UAV_Coordination.docx](REPORT_Multi_UAV_Coordination.docx) thông qua script [build_report_docx.py](../../scripts/build_report_docx.py).

---

## Tóm tắt điều hành

Báo cáo tổng hợp bài toán nghiên cứu, kiến trúc phương pháp theo sơ đồ khối, các kết quả kiểm chứng định lượng và hướng phát triển tiếp theo của hệ thống mô phỏng phần mềm **Multi UAV Coordination** tại Campus UTC.

Hệ thống giải bài toán điều phối giao hàng đa UAV nhận–trả nhiều điểm có cửa sổ thời gian (**D-PDPTW**) trên mạng lưới hành lang bay phân tầng 3D `CAMPUS_CORE` (`2.045` nút, `3.991` cạnh, `23` bãi, `4` ô sạc `H1..H4`) theo kiến trúc **Bi-Layer Rolling-Horizon**, tích hợp mạng **11 trạm đổi pin tự động**, bộ điều phối học tăng cường **Graph-MAPPO v2** (tùy chọn thử nghiệm), lá chắn an toàn **Joint Shield** và hệ thống giám sát **Live Map 3D / System**.

Tính đến ngày `2026-12-17`, hệ thống đạt **75 tests Python OK** (`12` skipped cho tùy chọn PyTorch/PostgreSQL), **38/38 tests JavaScript & hợp đồng dữ liệu đạt**, vượt qua bộ **10 kịch bản diễn tập Excel** (lên đến `50` đơn dồn, đóng cạnh giữa chuyến, khóa trục bãi `P-A1`) với **0 bước vi phạm giãn cách** ($\ge 6\text{ m}$), đồng thời ghi nhận trung thực các giới hạn về benchmark thống kê 30 seed và huấn luyện GPU NVIDIA.

---

## 1. Giới thiệu (Tên vấn đề giải quyết)

### 1.1. Tên vấn đề giải quyết

**Tên vấn đề:** *Điều phối, lập lịch động và giám sát đội UAV giao hàng đa điểm có cửa sổ thời gian (D-PDPTW — Dynamic Pickup and Delivery Problem with Time Windows) trên mạng lưới hành lang bay phân tầng 3D tại Campus UTC.*

Trong khuôn viên trường đại học hoặc đô thị có mật độ công trình cao, đội UAV xuất phát từ một trạm trung tâm (`P-HUB`) phải tiếp nhận liên tục các đơn hàng phát sinh theo thời gian với mức độ ưu tiên khác nhau (`urgent` — Khẩn, `important` — Quan trọng, `normal` — Thường), tải trọng khác nhau (tối đa `3,0 kg/UAV`) và hạn giao chặt chẽ. Không phận bay bị giới hạn bởi công trình, vùng cấm bay và các bãi đáp mặt đất/mái nhà có không gian thao tác đơn lẻ (tại một thời điểm chỉ một UAV được phép phục vụ).

### 1.2. Thách thức cốt lõi và bối cảnh thực tế

- **Đơn đến động và xung đột ưu tiên:** Khi đơn khẩn cấp (như thuốc y tế) phát sinh muộn sau hàng loạt đơn thường có hạn ngắn, việc lập lịch thuần theo hạn giao hoặc ghép tuyến thiếu kiểm soát dễ làm đơn khẩn chậm trễ hoặc đẩy nhóm đơn thường tới quá hạn.
- **Tải trọng biến thiên hai chiều và tiêu hao năng lượng phi tuyến:** Khác với giao hàng một chiều từ kho, lộ trình nhận–trả đa điểm dừng làm khối lượng mang trên khoang thay đổi sau mỗi điểm dừng ($+m_i$ tại điểm lấy $p_i$, $-m_i$ tại điểm trả $d_i$), kéo theo công suất tiêu thụ biến thiên phi tuyến theo $(m_{\text{UAV}} + m_e)^{3/2}$ kèm công suất leo/hạ độ cao.
- **Nghẽn tại bãi đáp, ống cất/hạ cánh và rủi ro bế tắc (deadlock):** Khi nhiều UAV cùng tiếp cận một bãi có mật độ cao (như `P-A1`) hoặc đóng hành lang đột xuất, UAV có thể đối đầu trên trục thẳng đứng, cạn biên pin dự phòng trên đường quay về hub hoặc dừng chờ kéo dài dẫn đến bế tắc.
- **Giới hạn phạm vi mô phỏng phần mềm:** Đây là nền tảng mô phỏng phần mềm thuần túy (không có UAV vật lý gửi telemetry ngoài thực địa). Mọi vị trí 3D hệ ENU, mức pin, biên nhận và sự cố đều do engine phần mềm sinh ra; kết quả mô phỏng không được diễn giải thành chứng nhận an toàn bay thật.

### 1.3. Phát biểu toán học tóm tắt

Tại mỗi chu kỳ cửa sổ trượt $\Delta T = 10\text{ s}$ (hoặc ngay khi có sự kiện đơn mới / UAV rảnh / đóng mở hành lang), bộ điều phối lập lịch cho đội bay $K = \{\text{UAV-01}..\text{UAV-04}\}$ trên đồ thị hành lang phân tầng $G = (V, E)$. Mỗi đơn $i \in I$ gồm cặp điểm nhận–trả $(p_i \rightarrow d_i)$, khối lượng $m_i$, hạn giao $d_i$ và trọng số ưu tiên (`PRIORITY_LATENCY_WEIGHT`: `urgent = 20,0`, `important = 6,0`, `normal = 1,0` cùng bậc ưu tiên cứng `PRIORITY_LEVEL`).

1. **Hàm mục tiêu phân cấp theo thứ tự từ điển:**

$$\text{lex max}\; \big(U,\; D,\; -E,\; -W\big), \qquad D = \sum_{i \in I} y_i \tag{1}$$

trong đó $U$ là số đơn khẩn đúng hạn, $D$ là tổng số đơn đúng hạn, $E$ ($\text{Wh}$) là tổng điện năng tiêu thụ và $W$ ($\text{s}$) là tổng thời gian chờ.

2. **Ràng buộc tải trọng hai chiều và công suất phi tuyến:**

$$0 \le m_e \le Q_k = 3{,}0\text{ kg} \tag{2}$$

$$P(m_{\text{UAV}} + m_e, v_h, v_z) = 2{,}4\,(m_{\text{UAV}} + m_e)^{3/2} + 0{,}2\,v_h^2 + P_{\text{vertical}}(m_{\text{UAV}} + m_e, v_z) \tag{3}$$

với $m_{\text{UAV}} = 4{,}0\text{ kg}$, hệ số leo $18{,}0\text{ W}\cdot\text{s}/(\text{kg}\cdot\text{m})$ khi $v_z > 0$ và hệ số hạ $6{,}0\text{ W}\cdot\text{s}/(\text{kg}\cdot\text{m})$ khi $v_z < 0$. Mức pin luôn thỏa $B_k(t) \ge F_k + H_k + R_k$ với ngưỡng dự phòng $R_k = 15\% \cdot 30\text{ Wh} = 4{,}5\text{ Wh}$.

3. **Giãn cách an toàn liên tục và khóa bãi độc chiếm:**

$$\min_{t \in [0, T]} \|p_k(t) - p_j(t)\|_2 \ge d_{\text{safe}} = 6{,}0\text{ m} \quad (\forall k \ne j) \tag{4}$$

Tại mỗi bãi đáp hoặc ô sạc, không gian thao tác khóa độc chiếm theo khung thời gian $[t_{\text{arrive}},\, t_{\text{arrive}} + t_{\text{service}}]$.

### 1.4. Ba câu hỏi nghiên cứu định hướng

| Câu hỏi | Yếu tố đối chứng | Chỉ số đánh giá chính |
| :--- | :--- | :--- |
| **C1 · Hiệu quả D-PDPTW đa điểm dừng** | Greedy 1 kiện / ghép tĩnh 2 kiện vs. D-PDPTW Bi-Layer (`Regret-2` + `Pair-ALNS` + đổi pin) | Tỷ lệ đúng hạn theo kịch bản đến (dồn / theo đợt) và từng nhóm ưu tiên (`Khẩn`, `Quan trọng`, `Thường`) |
| **C2 · Đánh đổi thuật toán tầng trên** | Giữ cố định Tầng dưới (đặt chỗ + khóa bãi + phản hồi pin), thay bộ lập lịch Tầng trên (`Greedy`, `D-PDPTW Bi-Layer`, `GA`, `Tabu`) | Tỷ lệ đúng hạn từng nhóm, `Wh/biên nhận`, độ trễ `P95`, số lần `Energy Feedback` |
| **C3 · Vai trò đồ thị trong Graph-MAPPO** | Giữ cố định phân đơn, thay điều phối chuyển động (`Quy tắc/Đặt chỗ`, `MAPPO-MLP`, `Graph-MAPPO`) | Thời gian chờ (tách chờ bãi vs. chờ hành lang), hoàn tất phiên, tỷ lệ can thiệp của `Joint Shield` |

---

## 2. Phương pháp thực hiện (Sơ đồ khối)

### 2.1. Sơ đồ khối tổng thể hệ thống

Hệ thống **Multi UAV Coordination** được tổ chức thành 5 khối chức năng liên kết khép kín như minh họa ở sơ đồ Mermaid và Hình 1:

```mermaid
flowchart TB
    K1["Khối 1: Tiếp nhận & Quản trị ca<br>(Missions thủ công / Excel 1–50 đơn · Kiểm tra tải, khổ, bãi, hạn)"]
    subgraph K2["Khối 2: Lõi lập lịch D-PDPTW Bi-Layer Rolling-Horizon (ΔT = 10 s, ≤ 1,2 s/chu kỳ)"]
        direction TB
        U["Tầng trên: Commitment Point · Regret-2 Insertion · Pair-ALNS (12 vòng) · Priority Tier Gate"]
        L["Tầng dưới: Prioritized Planning · Khóa bãi độc chiếm · Giảm tốc [1,8–3,0 m/s] · Energy Feedback (≥ 15%)"]
        U <-->|"Chuỗi route_stops / Từ chối cặp vi phạm pin"| L
    end
    K3["Khối 3: Mạng 11 Trạm đổi pin tự động<br>(P-HUB 8 pin + 10 bãi 3–4 pin · Đổi nhanh 10 s khi ≤ 65% · Sạc khay 0,08 Wh/s)"]
    K4["Khối 4: Mô phỏng Campus 3D & Joint Shield<br>(CAMPUS_CORE 2.045 nút / 3.991 cạnh · Heuristic hoặc Graph-MAPPO v2 · Giãn cách ≥ 6 m)"]
    K5["Khối 5: Backend FastAPI & Giám sát thời gian thực<br>(PostgreSQL / -JsonOnly · Live Map 3D tuyến cả đội, trạm ⚡, Full màn 3D · Toàn cảnh lập lịch · System)"]

    K1 -->|"Đơn hợp lệ"| K2
    K2 <-->|"Yêu cầu / Pin sẵn sàng"| K3
    K2 -->|"Lệnh bay & quỹ đạo đặt chỗ"| K4
    K4 -->|"Cập nhật Wh & đổi pin 10 s"| K3
    K4 -->|"Telemetry 7 cột & Sự kiện"| K5
    K5 -.->|"Đóng hành lang / Tạm dừng / Trạng thái mới"| K1
```

![Sơ đồ khối tổng thể hệ thống Multi UAV Coordination](figures/fig_report_system_blocks.png)
*Hình 1. Sơ đồ khối tổng thể 5 phân hệ của hệ thống Multi UAV Coordination.*

### 2.2. Hạ tầng hành lang bay Campus 3D (`CAMPUS_CORE`)

Không phận Campus UTC được xây dựng từ mô hình 3D nguồn (`unity_blender_model/utc3_6_7.fbx` cùng `extension.glb` và `stands.glb`) thành đồ thị có hướng `CAMPUS_CORE` ([`core/online/campus.py`](../../core/online/campus.py)):

- **Quy mô kiểm định:** `2.045` nút, `3.991` cạnh, `23` bãi đỗ mặt đất/mái nhà cùng `4` ô sạc riêng `H1..H4` tại `P-HUB` có nhánh tiếp cận thẳng đứng độc lập. Mã băm hình học SHA-256 cố định (`22ca80c09b81653c0266d5d5e968b7646700ed3058b077b7e93d9701a6e3651b`) được kiểm định qua Blender (`1.010.532` tam giác, `107.343` tia, `0` va chạm vật cản).
- **Phân tầng độ cao và làn bay:** `3` tầng độ cao (`35 m`, `65 m`, `105 m`) với `3` mức bề rộng (`6 m`, `12 m`, `18 m`, giữ khoảng hở $\ge 3\text{ m}$ tới công trình) và bật cờ `directional_tier_bias = True` để tách chiều đi – về theo tầng.
- **Vòng đời đơn hàng & khôi phục đơn treo:** Mỗi đơn đi qua chuỗi pha `accepted → checked → queued → to_pickup → pickup → in_flight → delivered/confirmed` (hoặc `expired`/`failed`), kèm cơ chế `_requeue_orphaned_pickups` tự trả về hàng đợi nếu đơn `to_pickup` bị mất liên kết khỏi lộ trình UAV sau sự cố/khôi phục.

![Cấu trúc phân tầng hành lang bay Campus 3D và khóa bãi độc chiếm](figures/fig2_corridor_architecture.png)
*Hình 2. Cấu trúc phân tầng hành lang bay Campus 3D, cụm 4 ô sạc `H1–H4` tại `P-HUB` và cơ chế khóa bãi độc chiếm.*

### 2.3. Kiến trúc lập lịch hai tầng D-PDPTW Bi-Layer Rolling-Horizon

Hệ thống vận hành theo chu kỳ cửa sổ trượt $\Delta T = 10\text{ s}$ (ngân sách tổng `total_time_budget_s = 1,2 s/chu kỳ`) gồm hai tầng phối hợp chặt chẽ ([`core/online/pdptw.py`](../../core/online/pdptw.py), [`reservations.py`](../../core/online/reservations.py), [`hub_workflow.py`](../../core/online/hub_workflow.py)):

```mermaid
flowchart LR
    A["1. Tiếp nhận & Quản lý ca<br>(Missions / Excel / Hàng đợi)"] --> B["2. Đóng băng cửa sổ trượt ΔT = 10 s<br>(Commitment Point · Tối đa 16 đơn chờ)"]
    B --> C["3. Tầng trên (≤ 0,40 s)<br>(Regret-2 Insertion · Pair-ALNS 12 vòng · Tier Gate)"]
    C --> D["4. Tầng dưới (Đặt chỗ)<br>(Prioritized Planning · Giảm tốc [1,8–3,0 m/s] · Khóa bãi)"]
    D --> E{"Pin thực tế<br>≥ Dự phòng 15%?"}
    E -- "Không đạt (Energy Feedback)" --> C
    E -- "Đạt (Phát lệnh bay)" --> F["5. Mô phỏng & Joint Shield<br>(Giãn cách ≥ 6 m từng giây · Cập nhật Wh)"]
    F --> G["6. Giám sát & Lưu trữ<br>(Live Map 3D · Toàn cảnh lịch · JSON / PostgreSQL)"]
    F -. "Chu kỳ ΔT kế tiếp" .-> B
```

![Sơ đồ khối luồng xử lý vòng lặp D-PDPTW hai tầng theo cửa sổ trượt](figures/fig1_bilayer_flow.png)
*Hình 3. Sơ đồ khối luồng xử lý vòng lặp D-PDPTW hai tầng theo cửa sổ trượt (Bi-Layer Rolling-Horizon).*

- **Tầng trên (Lập lịch & Chèn đơn động):**
  1. *Điểm cam kết (`vehicle_commitment`):* Khóa tiền tố cạnh đang bay dở hoặc tác vụ đang phục vụ tại bãi thành phần bất biến; chỉ tối ưu phần đuôi chưa khóa với tối đa `max_window_orders = 16` đơn chờ và giới hạn `max_orders_per_uav = 3` đơn đồng thời trên một UAV.
  2. *Regret-2 Insertion (ngân sách `0,25 s`) & Pair-ALNS (`0,15 s`, tối đa `12` vòng):* Đánh giá cặp vị trí $(p_i, d_i)$ trên các UAV khả dụng, ưu tiên đơn có chỉ số tiếc nuối cao; thực hiện phá hủy – sửa chữa theo cặp để gộp tuyến cùng chiều và ưu tiên trả kiện nặng sớm nhằm giảm công suất tiêu hao.
  3. *Phân tầng ưu tiên chặt (`PRIORITY_LEVEL` & Tier Gate):* Áp dụng trọng số `PRIORITY_LATENCY_WEIGHT = {urgent: 20,0, important: 6,0, normal: 1,0}`, ưu tiên phân tán đơn `urgent` sang các UAV đang rảnh trước khi ghép, và khóa không cho phép chèn đơn thường làm trễ ETA đơn khẩn đã cam kết.
- **Tầng dưới (Đặt chỗ không gian–thời gian & Phản hồi năng lượng):**
  1. *Đặt chỗ theo ưu tiên (`uav_priority`):* UAV đang bay trên không, UAV chở đơn `urgent`, UAV có biên pin thấp và hạn giao gần được ưu tiên đặt chỗ trước qua chỉ mục lưới swept-XY (`_CampusReservations`) với giãn cách $\ge 6\text{ m}$, vùng giữ đầu cuối `21 s` và khóa độc chiếm bãi `[t_arrive, t_arrive + t_service]`.
  2. *Giải quyết xung đột 3 lớp:* (i) Giảm tốc dọc hành lang theo hệ số `speed_factors = [1,0; 0,8; 0,6]` (dải `[1,8–3,0] m/s`), (ii) chuyển nhánh tránh phạt mềm (`_campus_penalized_route`), (iii) trì hoãn cất cánh tại hub theo các nấc `(30, 60, 90) s`.
  3. *Vòng phản hồi năng lượng (`Energy Feedback`):* Tính lại tổng tiêu hao thực tế sau khi giảm tốc/chờ; nếu pin dự kiến về hub nhỏ hơn `15%` (`4,5 Wh`), cặp `(uav, order)` bị từ chối vào `forbidden_pairs` và đẩy ngược về Tầng trên (tối đa `min(4, |K|+1)` vòng trong chu kỳ).

### 2.4. Mạng lưới 11 Trạm đổi pin tự động phân tán

Để khắc phục hạn chế phải quay về `P-HUB` sạc chậm (`0,05 Wh/s`) trong các ca tải cao, hệ thống tích hợp mạng lưới **11 trạm đổi pin tự động** ([`core/online/battery_stations.py`](../../core/online/battery_stations.py), [`campus.py`](../../core/online/campus.py)):

- **Phân bố trạm (tổng 42 khay pin):** `P-HUB` (`8` pin), 4 trạm chính `P-A1`, `P-LIBRARY`, `P-MEDICAL`, `P-ENERGY` (mỗi trạm `4` pin), và 6 trạm `P-SPORTS`, `P-B`, `P-C`, `P-DORM`, `P-A8`, `P-LOGISTICS` (mỗi trạm `3` pin).
- **Quy tắc đổi & sạc:** Khi UAV đỗ tại trạm có pin $\le 65\%$ (tại bãi hiện trường) hoặc $\le 95\%$ (tại hub) và có cục pin sẵn sàng ($\ge 85\%$ dung lượng, lớn hơn mức hiện tại tối thiểu `2,5 Wh`), UAV đổi pin nhanh trong `10 s`. Các cục pin cạn tự động nạp lại trong khay với tốc độ `0,08 Wh/s`.

### 2.5. Bộ điều phối học tăng cường Graph-MAPPO + Joint Shield

Ở hướng nghiên cứu điều phối chuyển động đa tác tử (câu hỏi **C3**), hệ thống sử dụng kiến trúc lai giữ nguyên phân đơn Greedy/ALNS và thay bước di chuyển theo quy tắc bằng mạng chính sách đồ thị chú ý **GAT shared edge actor** ([`core/online/campus_learning.py`](../../core/online/campus_learning.py)):

```mermaid
flowchart TB
    O["Quan sát cục bộ từng UAV (88 features ở v2)<br>(Pin, tiến độ cạnh, clearance dự báo, gợi ý lịch đặt chỗ)"] --> P["Mạng chính sách Actor (GAT)<br>Chọn 1 trong 7 hành động bước kế tiếp"]
    G["Đồ thị tương tác động<br>(Cạnh nối các UAV có nguy cơ giao cắt)"] --> E["Bộ mã hóa đồ thị (Attention)<br>Tổng hợp thông tin UAV lân cận"]
    E --> P
    P -->|"Kiểm tra bắt buộc Joint Shield"| S["Môi trường Campus 3D<br>(Thực thi an toàn & ghi reward)"]
    S --> V["Critic tập trung (khi huấn luyện)<br>Corrective DAgger + PPO"]
    V -.->|"Cập nhật trọng số Actor"| P
```

![Sơ đồ khối bộ điều phối Graph-MAPPO kết hợp Joint Shield](figures/fig5_graph_mappo.png)
*Hình 4. Sơ đồ khối bộ điều phối Graph-MAPPO kết hợp kiểm tra bắt buộc bởi Joint Shield.*

Phiên bản `campus-gnn-mappo-v2` nâng không gian quan sát từ `66` lên `88` đặc trưng (thêm tiến độ cạnh, khoảng cách liên tục dự báo cho từng hành động, gợi ý từ lịch đặt chỗ đã cam kết và thứ tự ưu tiên shield), huấn luyện kết hợp Corrective DAgger và PPO, luôn đi qua `Joint Shield` từng giây khi suy luận.

### 2.6. Kiến trúc phần mềm Backend & Giám sát trực quan thời gian thực

- **Backend & Lưu trữ:** `FastAPI` ([`backend/app.py`](../../backend/app.py), [`operations.py`](../../backend/operations.py), [`storage.py`](../../backend/storage.py)) quản lý phiên theo cơ chế một chủ sở hữu (`single-owner`), hỗ trợ cả `PostgreSQL` và `JSON store` (`-JsonOnly`), chống ghi đè snapshot cũ và luôn khôi phục về trạng thái tạm dừng sau khi khởi động lại.
- **Giám sát trực quan Live Map 3D & System:** Nền tảng Cesium 3D (`web/`) gộp `3.991` đoạn tĩnh thành một primitive duy nhất, dùng đồng hồ đệm `0,4 s` qua `/api/operations/map`, tích hợp **Toàn cảnh lập lịch tất cả đơn** ([`ScheduleOverview.js`](../../web/controls/ScheduleOverview.js)), lớp vẽ **Tuyến cả đội** nét đứt ([`LiveMapLayers.js`](../../web/controls/LiveMapLayers.js)), bảng **Trạm đổi pin & Tình trạng pin** kèm ký hiệu `⚡` ([`BatteryStationsPanel.js`](../../web/controls/BatteryStationsPanel.js)), chế độ **Full màn 3D** và trang điều khiển sự cố `System`.

---

## 3. Kết quả và phân tích

### 3.1. Kết quả kiểm chứng phần mềm và vận hành hệ thống (mốc 2026-12-17)

| Hạng mục kiểm chứng | Kết quả đo được | Phạm vi và ghi chú kỹ thuật |
| :--- | :--- | :--- |
| **Kiểm thử Python (`unittest`)** | **75 tests OK** (`12` skipped) | `12` test bỏ qua thuộc phần tùy chọn PyTorch/PostgreSQL; bao phủ đổi pin tại `P-HUB` và `P-A1`, burst `30/50` đơn, `PRIORITY_LEVEL` & Tier Gate. |
| **Kiểm thử JS & Hợp đồng** | **38 / 38 tests pass** | Bao gồm `scheduleModel`, `batteryStationsModel`, `fleetRoutePlans`, tách đoạn hành lang đóng và schema `v2`/`v3`. |
| **Build & Tĩnh hệ thống** | **Đạt sạch (0 lỗi)** | `npm run build` và `git diff --check` sạch; `/health`, `/app/`, `HomeMonitor.js`, `live-map.css`, `BatteryStationsPanel.js` trả HTTP 200. |
| **Hiệu năng đồng bộ Live Map** | **Trung vị 16,3 KB · RTT 33,6 ms** | Đo trên `371` phản hồi `/api/operations/map` với ca `02` trên PostgreSQL riêng; bản xuất toàn ca tại `t=533 s` là `1,41 MB`. |

### 3.2. Kết quả kiểm chứng trên bộ 10 kịch bản diễn tập Excel (`01`–`10`)

Mười kịch bản chuẩn trong [`scenarios/excel/README.md`](../../scenarios/excel/README.md) được chạy qua API xem trước/nhập đơn và lõi mô phỏng đội 4 UAV với ngưỡng vi phạm giãn cách `6,0 m` (đối chiếu cả nội suy liên tục giữa các mẫu telemetry):

| Ca Excel | Tình huống kiểm tra | Kết quả đạt được | $d_{\min}$ (m) | Bước vi phạm |
| :--- | :--- | :--- | :---: | :---: |
| **Ca 01** | Tranh lượt & hết hạn (`t=120 s`) | `4` biên nhận tự động, `1` đơn thường quá hạn đúng dự kiến | — | `0` |
| **Ca 02** | 4 đơn cùng tới `P-A1` + đổi tuyến | `6` biên nhận tự động, `5` lượt cảnh báo chờ đặt chỗ | — | `0` |
| **Ca 03** | Bảo trì `UAV-01`, pin thấp `UAV-03`, sự cố kép | `4` biên nhận tự động, tự chuyển UAV khả dụng & sạc đúng ô | — | `0` |
| **Ca 04** | Lô nhập có `7` lỗi dữ liệu (dòng 3–9) | Chặn ở bước xem trước với `7` lỗi theo dòng, `0` đơn vào ca | — | — |
| **Ca 05** | 12 đơn tới `P-A1`, đóng cạnh `129 ↔ 130` lúc `t=105 s` | `12/12` đúng hạn, `4` nhiệm vụ tự đổi tuyến vòng, `0` lượt vào cạnh đóng | `20,00` | `0` |
| **Ca 06** | Burst `30` đơn cùng lúc về `P-A1` (`t=0`) | `30/30` đúng hạn, `26` đơn xếp hàng điều phối tuần tự | `20,00` | `0` |
| **Ca 07** | Chạm giới hạn `50` đơn (tải `3 kg`, gửi lặp) | `50/50` đúng hạn; gửi lại nhận `0` đơn mới; đơn thứ `51` bị từ chối | `10,00` | `0` |
| **Ca 08** | Khóa trục duy nhất `P-A1` (`310 ↔ 2042`) lúc `t=31 s` | Giữ ca an toàn khi bãi cô lập; mở lại giao đúng hạn `10/10` | `11,18` | `0` |
| **Ca 09** | `3` đơn thuốc khẩn đến cuối + đơn hạn 4 phút | `5/10` đúng hạn gồm đủ `3/3` đơn khẩn; `5` đơn thường hết hạn | `11,18` | `0` |
| **Ca 10** | File `51` dòng vượt giới hạn `50` đơn/ca | Từ chối toàn bộ file ở bước xem trước, nhận `0` đơn | — | — |

**Phân tích:** Hệ thống xử lý ổn định tải dồn 30/50 đơn mà không treo khóa backend, duy trì giãn cách an toàn tuyệt đối (`0` bước vi phạm), bảo vệ triệt để đơn thuốc khẩn cấp đến sau (`3/3` ở Ca 09) và phản ứng đúng nghiệp vụ khi mất đoạn đường bay hoặc cô lập bãi đáp.

### 3.3. Kết quả định lượng mốc cơ sở 50 đơn (seed `85131`) và động lực nâng cấp

Trước khi tích hợp D-PDPTW Bi-Layer, kết quả đối chứng trên kịch bản 50 đơn (`10` Khẩn, `15` Quan trọng, `25` Thường; seed `85131`) cho thấy giới hạn của phương pháp đơn kiện và ghép tĩnh 2 kiện trùng bãi:

| Phương án cơ sở | Dồn · Đúng hạn | Dồn · Nhóm Thường | Dồn · Wh/đơn | 5 đợt · Đúng hạn | 5 đợt · Wh/đơn | Dồn · P95 (s) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Greedy 1** (1 kiện) | `40%` (`20/50`) | `3/25` | `1,92` | `64%` (`32/50`) | `2,21` | `2,68` |
| **ALNS 1** (1 kiện) | `40%` (`20/50`) | `3/25` | `1,92` | `64%` (`32/50`) | `2,21` | `3,10` |
| **Greedy 2** (ghép 2 kiện) | `48%` (`24/50`) | `2/25` | `1,63` | `66%` (`33/50`) | `2,13` | `2,88` |
| **ALNS 2** (ghép 2 kiện) | `44%` (`22/50`) | `3/25` | `1,67` | `66%` (`33/50`) | `2,13` | `1,79` |

![Tỷ lệ giao đúng hạn toàn ca và phân rã nhóm ưu tiên mốc cơ sở](figures/fig6_baseline_ontime.png)
*Hình 5. Tỷ lệ giao đúng hạn toàn ca và phân rã theo nhóm ưu tiên ở mốc cơ sở (seed `85131`).*

![Tiêu hao điện năng và độ trễ P95 mốc cơ sở](figures/fig7_baseline_energy.png)
*Hình 6. Tiêu hao điện năng trung bình (`Wh/đơn`) và độ trễ phân đơn `P95` ở mốc cơ sở.*

**Phân tích đánh đổi:** Dù ghép 2 kiện ở kịch bản dồn giúp nâng tỷ lệ đúng hạn từ `40%` lên `48%` và giảm tiêu hao từ `1,92` xuống `1,63 Wh/đơn`, số đơn nhóm `Thường` lại giảm từ `3/25` xuống `2/25` vì cơ chế cũ chưa cho phép chèn đơn linh hoạt dọc đường khác bãi và chưa có trạm đổi pin hiện trường.

### 3.4. Kết quả thực nghiệm học tăng cường đa tác tử (CPU pilot)

Mọi phiên thất bại và truncated đều được giữ nguyên trong báo cáo ([`ACCEPTANCE_RESULTS.md`](../online/ACCEPTANCE_RESULTS.md), [`CAMPUS_LEARNING_RESULTS.md`](../online/CAMPUS_LEARNING_RESULTS.md), [`CAMPUS_STABILITY.md`](../online/CAMPUS_STABILITY.md)):

1. **Thử nghiệm `corridor-4` (3 seed train × 3 seed test `40001–40003` cho `primary`):**

| Nhóm kịch bản | Policy | Giao được (%) | Hoàn tất / tổng | Bế tắc | Vi phạm | Can thiệp Shield (%) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Primary tĩnh** | `heuristic` / `mappo-gnn` | `100,0` / `83,3 ± 8,3` | `3/3` vs. `3/9` | `0` vs. `6` | `0 / 0` | `0,0%` vs. `30,1%` |
| **Primary động** | `heuristic` / `mappo-gnn` | `100,0` / `70,1 ± 10,4` | `3/3` vs. `2/9` | `0` vs. `6` | `0 / 0` | `0,0%` vs. `32,4%` |
| **ALNS động** | `heuristic` / `mappo-gnn` | `100,0` / `100,0 ± 0,0` | `3/3` vs. `3/3` | `0` vs. `0` | `0 / 0` | `0,0%` vs. `3,8%` |
| **Unseen-map động** | `heuristic` / `mappo-gnn` | `100,0` / `84,6 ± 26,6` | `3/3` vs. `2/3` | `0` vs. `1` | `0 / 0` | `0,0%` vs. `19,4%` |
| **Scale-8 động** | `heuristic` / `mappo-gnn` | `100,0` / `22,9 ± 10,8` | `3/3` vs. `0/3` | `0` vs. `3` | `0 / 0` | `0,0%` vs. `1,2%` |

*(Trong cùng đợt `primary`, `ippo-mlp` và `mappo-mlp` đều đạt `0/9` phiên hoàn tất và `9` phiên bế tắc.)*

2. **Đối chứng trên đồ thị Campus 3D (`Campus Graph-MAPPO v1` vs. `v2` vs. `Heuristic`):**

- **Bản v1 (`66` đặc trưng):** Giao `23/24` đơn tĩnh (`2/3` hoàn tất, bế tắc tại `40001` lúc `521 s` ở đầu trục hạ cánh `P-A1`) và `16/18` đơn động (`1/2` hoàn tất, bế tắc `50002`); `Heuristic` hoàn tất `5/5` (`42/42` đơn).
- **Bản v2 (`88` đặc trưng, Corrective DAgger `5.836` bước + PPO `2.944` bước trên CPU):** Đánh giá khóa trước trên `16` seed mới (`61001–61005`, `62001–62005` cho `4` UAV; `63001–63003`, `64001–64003` cho `8` UAV). Cả `Heuristic` và `Graph-MAPPO v2` cùng đạt **15/16 phiên hoàn tất**, giao **183/184 đơn**, **0 bế tắc** và **0 bước vi phạm giãn cách** (cả hai cùng bị `truncated 8/9` ở seed `62004` do đơn phát sinh tại `t=56 s` với hạn `427 s` còn `pending`). Tuy nhiên, tổng thời gian chờ của `Graph-MAPPO v2` là `1.713 s` so với `1.304 s` của `Heuristic` (**+31,4%**), tổng năng lượng `244,66 Wh` so với `237,73 Wh` (**+2,9%**), và replanning 8 UAV còn chậm (có lúc vượt `7 s`).

![Tổng hợp kết quả Excel 05-09 và đối chứng Campus Graph-MAPPO](figures/fig_report_results_comparison.png)
*Hình 7. Tổng hợp kết quả kịch bản Excel `05–09` (trái) và đối chứng `Heuristic` vs. `Campus Graph-MAPPO v1/v2` (phải).*

---

## 4. Kết luận, hạn chế và hướng phát triển (Future Work)

### 4.1. Kết luận

1. **Hoàn thiện kiến trúc D-PDPTW Bi-Layer Rolling-Horizon trên Campus 3D:** Tích hợp trọn vẹn 4 pha lập lịch hai tầng (`Regret-2`, `Pair-ALNS`, `Prioritized Planning`, `Terminal Resource Locking`, điều chỉnh vận tốc `[1,8–3,0] m/s`, công suất hai chiều và `Energy Feedback`), kết hợp mạng `11` trạm đổi pin tự động tại hub và các bãi giao nhận chính.
2. **Đạt độ tin cậy cao trong kiểm thử phần mềm và ca tải dồn:** `75` test Python và `38` test JS/hợp đồng đều đạt; các tình huống `30/50` đơn dồn, đóng hành lang giữa chuyến, khóa trục độc đạo, bảo trì và tự khôi phục đơn treo vận hành đúng quy tắc với `0` bước vi phạm khoảng cách $\ge 6\text{ m}$.
3. **Hoàn thiện nền tảng giám sát trực quan & sửa lỗi deadlock MARL:** `Live Map 3D` (hiển thị tuyến cả đội, trạm pin `⚡`, `Full màn 3D`) cùng `Toàn cảnh lập lịch` phản ánh trực tiếp quyết định của hai tầng điều phối; `Campus Graph-MAPPO v2` đã xử lý thành công lỗi deadlock của bản v1 trên tập kiểm thử `16` seed.

### 4.2. Hạn chế hiện tại và phạm vi diễn giải

| Hạn chế đã ghi nhận | Tác động tới diễn giải kết quả |
| :--- | :--- |
| **Chưa hoàn tất benchmark 30 seed cho D-PDPTW Bi-Layer & đổi pin** | Chưa công bố tỷ lệ `%` cải thiện thống kê mới so với mốc cơ sở `48% / 66%` (seed `85131`) hoặc so sánh trực tiếp với `GA` / `Tabu Search`. |
| **MARL mới dừng ở CPU pilot, chưa chạy GPU NVIDIA thật** | `Graph-MAPPO v2` chưa vượt baseline `Heuristic` (thời gian chờ cao hơn `31,4%`, mới chỉ học bước chuyển động chứ chưa học phân đơn) và chưa đủ cơ sở tuyên bố hội tụ. |
| **Độ trễ replanning đội hình 8 UAV còn cao (`> 7 s`)** | Chưa đáp ứng mượt cho điều phối thời gian thực quy mô lớn khi nhiều UAV tái lập lịch đồng thời. |
| **Mô phỏng phần mềm thuần túy, chưa có UAV vật lý** | Thông số khí động học/pin là mô hình ước lượng; kết quả `0` vi phạm trong mô phỏng không phải chứng nhận an toàn bay thật. |
| **Backend local (`-JsonOnly` / PostgreSQL local), chưa public** | Frontend trên Vercel chạy bản tĩnh và replay; vận hành live hiện chạy trên hạ tầng local. |
| **Chưa kiểm chứng usability rộng rãi với người dùng mới** | Mới kiểm tra kỹ thuật trên desktop/mobile không tràn bố cục và không lỗi console. |

### 4.3. Hướng phát triển (Future Work)

1. **Benchmark thống kê 30 seed độc lập & đối chứng GA/Tabu:** Chạy ghép cặp cấu hình `D-PDPTW Bi-Layer` (kèm mạng trạm đổi pin) với `Greedy 1/2`, `ALNS 1/2`, `GA` và `Tabu Search` trên `30` bộ đơn độc lập (cả lịch dồn và lịch 5 đợt), dùng Bootstrap `10.000` lần tính khoảng tin cậy `95%` và tách rõ `3` thành phần `wait_s` (*chờ phân công*, *chờ khóa bãi/ống đứng*, *chờ xung đột hành lang*).
2. **Lập lịch chủ động qua mạng trạm đổi pin:** Tích hợp dự báo tồn kho pin sẵn sàng tại `10` trạm hiện trường vào hàm chi phí `Regret-2` và Tầng dưới để UAV chủ động ghé đổi pin trên hành trình dài thay vì kích hoạt thụ động theo ngưỡng tại bãi.
3. **Huấn luyện Graph-MAPPO trên GPU NVIDIA & mở rộng phạm vi học:** Thực hiện huấn luyện đa seed ($\ge 3$ seed độc lập) bằng [`scripts/train-campus.ps1`](../../scripts/train-campus.ps1) trên GPU NVIDIA, mở rộng chính sách học sang hỗ trợ quyết định gán đơn/nhường trục và đối chứng công bằng trên bộ `50` đơn.
4. **Tăng tốc tái lập lịch đặt chỗ cho quy mô $\ge 8$ UAV:** Thiết kế cơ chế cập nhật chỉ mục đặt chỗ gia tăng (incremental reservation) nhằm đưa thời gian replanning `P95` ở đội hình `8` UAV xuống dưới ngưỡng thời gian thực (`< 1,2 s`).
5. **Hiệu chuẩn mô hình vật lý & triển khai backend HTTPS/PostgreSQL:** Thu thập dữ liệu tiêu hao năng lượng thực nghiệm để hiệu chuẩn mô hình công suất (3) và triển khai dịch vụ backend HTTPS/PostgreSQL công khai kết nối với giao diện trên Vercel.

---

## Tài liệu tham khảo

[1] V. Pillac, M. Gendreau, C. Guéret, and A. L. Medaglia, “A review of dynamic vehicle routing problems,” *European Journal of Operational Research*, vol. 225, no. 1, pp. 1–11, Feb. 2013, doi: `10.1016/j.ejor.2012.08.015`.

[2] S. Ropke and D. Pisinger, “An adaptive large neighborhood search heuristic for the pickup and delivery problem with time windows,” *Transportation Science*, vol. 40, no. 4, pp. 455–472, 2006, doi: `10.1287/trsc.1050.0135`.

[3] J. Schulman, F. Wolski, P. Dhariwal, A. Radford, and O. Klimov, “Proximal policy optimization algorithms,” *arXiv:1707.06347*, 2017. Available: https://arxiv.org/abs/1707.06347

[4] C. Yu et al., “The surprising effectiveness of PPO in cooperative multi-agent games,” in *Advances in Neural Information Processing Systems*, vol. 35, 2022, doi: `10.52202/068431-1787`.

[5] B.-J. Lin and C.-Y. Lee, “HGAP: Boosting permutation invariant and permutation equivariant in multi-agent reinforcement learning via graph attention network,” in *Proc. 41st Int. Conf. Machine Learning*, PMLR, vol. 235, 2024, pp. 30189–30210.
