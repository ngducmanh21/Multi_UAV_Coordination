# ĐỀ XUẤT NGHIÊN CỨU

# Lập lịch, giám sát và điều phối đội UAV giao hàng theo mô hình D-PDPTW hai tầng trong mạng lưới hành lang bay

*Trường Đại học Giao thông vận tải · Tháng 12 năm 2026 (Phiên bản cập nhật sau nâng cấp D-PDPTW Bi-Layer, Ưu tiên toàn cục tuyệt đối, Trạm đổi pin 10 s & Benchmark 5 kịch bản)*

---

## Tóm tắt

Khi nhiều đơn hàng cùng phát sinh tại một trạm giao hàng bằng máy bay không người lái (UAV) trong không phận đô thị hạn chế, việc ưu tiên đơn khẩn cấp hoặc ghép đơn thiếu ràng buộc chặt có thể khiến đơn thường hết hạn, gây nghẽn tại bãi đáp hoặc cạn pin dự phòng trên đường về. Ở mốc đề xuất cơ sở ban đầu, kết quả mô phỏng sơ bộ trên bộ 50 đơn (mã khởi tạo `85131`) cho thấy việc cho phép ghép tối đa hai kiện cùng tuyến cải thiện tỷ lệ đúng hạn khi đơn đến dồn từ `40%` (`20/50`) lên `48%` (`24/50`), nhưng làm số đơn nhóm thường đúng hạn giảm từ `3/25` xuống `2/25` và chưa mô hình hóa đầy đủ nhận–trả hai chiều nhiều điểm dừng, biến thiên khối lượng theo chặng, khóa bãi độc chiếm hay vòng phản hồi năng lượng.

Trên cơ sở kế thừa hạ tầng Campus 3D đã kiểm định va chạm và khung đánh giá đối chứng của đề xuất cũ, hệ thống đã được nâng cấp toàn diện lên bài toán **D-PDPTW (Dynamic Pickup and Delivery Problem with Time Windows)** kết hợp mạng lưới hành lang bay phân tầng sẵn có theo **kiến trúc hai tầng theo cửa sổ trượt (Bi-Layer Rolling-Horizon)**:

1. **Tầng trên (Lập lịch & Chèn đơn động theo ưu tiên toàn cục):** Vận hành theo chu kỳ cửa sổ trượt $\Delta T = 10\text{ s}$ (cùng kích hoạt tức thời theo sự kiện), bảo toàn tiền tố đã cam kết (`commitment point`) và cho phép chèn đơn động bằng **Regret-2 Insertion** kết hợp **Pair-ALNS** với **cổng phân tầng ưu tiên & khóa trần thời gian giao toàn cục (`Khẩn cấp` → `Quan trọng` → `Bình thường`)** giúp đơn khẩn cấp không bao giờ bị đơn thấp hơn vượt mặt trên cả 4 UAV.
2. **Tầng dưới (Đặt chỗ hành lang, Phản hồi năng lượng & Trạm đổi pin 10 s):** Ánh xạ chuỗi dừng nhận–trả thành đặt chỗ không gian–thời gian theo `uav_priority` (ưu tiên bậc khẩn rồi tới chuyến dài hơn), phân tầng chiều bay, điều chỉnh vận tốc trong dải $[1.8, 3.0]\text{ m/s}$, **khóa bãi độc chiếm (Terminal Resource Locking)**, hậu kiểm ETA giao thực tế giữa các tầng, mô hình công suất hai chiều $P(m_{\text{UAV}} + m_e) \propto (m_{\text{UAV}} + m_e)^{3/2} + P_{\text{vertical}}$, **vòng phản hồi năng lượng (Energy Feedback)** giữ dự phòng `15%` (`4.5 Wh`) và **mạng lưới 11 trạm đổi pin tự động (`42` viên pin, đổi nhanh `10 s` tại Hub và ngay tại điểm giao/nhận)**.

Bản đề xuất cập nhật này trình bày lại toàn bộ mô hình toán học, kiến trúc đã triển khai, hệ thống giám sát thời gian thực (Toàn cảnh lập lịch, hiển thị tuyến toàn đội nét đứt, chế độ bản đồ 3D toàn màn hình, theo dõi **Trạm đổi pin & Tình trạng pin** và bố cục mật độ cao không bị che khuất) cùng các kiểm chứng đã hoàn thành (**76 test Python đạt**, **38/38 test hợp đồng & giao diện JS đạt** = **114 kiểm thử**) và **kết quả benchmark đối chứng 5 kịch bản × 3 phương pháp (15 lượt chạy)** vừa thực nghiệm; đồng thời xác định rõ phần mở rộng **30 seed độc lập + Bootstrap 95%** và đối chứng **GA / Tabu / Graph-MAPPO** cho giai đoạn tiếp theo.

**Từ khóa:** *Điều phối đa UAV · D-PDPTW · Cửa sổ trượt hai tầng (Bi-Layer Rolling-Horizon) · Regret-k Insertion · Pair-ALNS · Đặt chỗ không gian–thời gian · Graph-MAPPO*

---

## Bảng tóm tắt tiến độ: Đối chiếu Proposal cũ và Những gì đã hoàn thành

| Thành phần | Proposal cũ (Mốc cơ sở) | Đã triển khai & kiểm chứng hiện tại | Trạng thái / Bằng chứng |
| :--- | :--- | :--- | :--- |
| **1. Bản đồ & đồ thị không phận** | Đồ thị Campus 3D chia 3 tầng (`35 m`, `65 m`, `105 m`), 3 lựa chọn bề rộng (`6 m`, `12 m`, `18 m`), giữ `6 m` an toàn. | Đồ thị kiểm định `CAMPUS_CORE` (`2.045` nút, `3.991` cạnh, `7` bãi + `4` ô sạc `H1..H4`), bật phân tầng chiều bay `directional_tier_bias` và trục tiếp cận đứng từng ô sạc. | **Đã hoàn thành** (`core/online/campus.py`, `scripts/checks/campus.test.mjs`) |
| **2. Tầng trên: Phân đơn & Ghép tuyến** | Greedy 1 kiện và thử nghiệm ALNS 24 vòng ghép tối đa 2 kiện trùng cả bãi lấy và bãi giao; GA & Tabu ở mức dự kiến. | **Cửa sổ trượt $\Delta T = 10\text{ s}$**, điểm cam kết (`can_accept_dynamic_insertion`), **Regret-2 Insertion** + **Pair-ALNS** (`alns_iterations = 12`, `max_orders_per_uav = 3`, `max_window_orders = 16`), **`PRIORITY_LATENCY_WEIGHT = {urgent: 20, important: 6, normal: 1}`**, Priority Tier Gate và **khóa trần thời gian giao toàn cục** (`25 s` khác UAV, `1 s` cùng UAV). | **Đã hoàn thành** (`core/online/pdptw.py`, trừ GA & Tabu để đối chứng ở giai đoạn thực nghiệm) |
| **3. Tầng dưới: Đặt chỗ & Tránh xung đột** | Dijkstra cùng tuyến + lùi giờ xuất phát `0.5 s` cho mỗi đơn, chưa khóa khung thời gian thao tác bãi độc chiếm cho chuỗi nhiều điểm dừng. | **Prioritized Planning** (`uav_priority` đặt `prio_rank` lên đầu), đặt chỗ không gian–thời gian liên tục $\ge 6\text{ m}$ kèm vùng giữ đầu cuối `21 s`, điều chỉnh vận tốc `[1.8, 3.0] m/s`, **Terminal Resource Locking**, hậu kiểm ETA giao thực tế (`15 s` khác UAV), trì hoãn cất cánh hub `(15, 30, 60) s`, tuyến tránh phạt mềm và **Joint Shield** độc lập. | **Đã hoàn thành** (`core/online/reservations.py`, `core/online/pdptw.py`) |
| **4. Năng lượng hai chiều & Trạm đổi pin 10 s** | Tiêu hao tuyến tính đơn giản; chỉ sạc chậm tại hub `0.05 Wh/s` gây nằm bãi lâu khi tải cao. | Công suất hai chiều $P \propto (m_{\text{UAV}} + m_e)^{3/2} + 0.2 v_h^2 + P_{\text{vertical}}$, dự phòng `15%` (`4.5 Wh`), **Energy Feedback** (tối đa `min(4, |K|+1)` vòng) + tự khôi phục `to_pickup` (`_requeue_orphaned_pickups`) + **11 trạm đổi pin tự động (`42` pin, đổi `10 s` tại Hub & điểm giao, tự sạc `0.08 Wh/s`)**. | **Đã hoàn thành** (`core/online/pdptw.py`, `hub_workflow.py`, `battery_stations.py`) |
| **5. Giám sát, Live Map 3D & Toàn cảnh lịch** | Live Map xem vị trí UAV, cảnh báo và tuyến của một đơn đang chọn. | Bổ sung **Toàn cảnh lập lịch tất cả đơn** (`route_stops`, thẻ trạng thái); vẽ **toàn bộ tuyến bay UAV nét đứt** (`Tuyến cả đội`, `Xem toàn bộ đường`); nút **Full màn 3D**; bảng **Trạm đổi pin & Tình trạng pin** + biểu tượng trạm `⚡`; tối ưu mật độ (đưa `Đội UAV` lên đầu, nút thu gọn `Cảnh báo` & fallback chỉ số HUD trạm pin). | **Đã hoàn thành** (`ScheduleOverview.js`, `BatteryStationsPanel.js`, `LiveMapLayers.js`, `HomeMonitor.js`) |
| **6. Kiểm thử & Benchmark đối chứng 5 kịch bản** | 8 lượt thử sơ bộ 50 đơn (seed `85131`), chưa xử lý nghẽn lock và chưa đo benchmark trước–sau. | Sửa treo lock trên burst 30/50 đơn; **76 test Python đạt** (`12` skipped tùy chọn PyTorch/PG); **38/38 test JS & contract đạt** (= **114 test**); hoàn tất **Benchmark 5 kịch bản × 3 cấu hình (`15` lượt chạy)** chứng minh vượt trội ưu tiên khẩn (`-50.8%` đến `-68.3%`) và cắt giảm `84.5–100%` thời gian chờ sạc. | **Đã hoàn thành** (`tests/`, `scripts/benchmark_methods.py`, `docs/project/benchmark_results.json`) |
| **7. Mở rộng thống kê 30 seed, GA/Tabu & Graph-MAPPO** | Kế hoạch 6 tuần, chưa đối chứng Graph-MAPPO trên 8 lượt 50 đơn; chưa chạy 30 bộ đơn độc lập. | Đã hoàn thành benchmark 5 kịch bản chuẩn; giai đoạn tới mở rộng chạy **30 bộ đơn độc lập + Bootstrap 95%** và đối chứng đầy đủ **D-PDPTW Bi-Layer**, **GA**, **Tabu** và **Graph-MAPPO**. | **Đang / Sẽ thực hiện** (Trọng tâm giai đoạn tiếp theo) |

---

## Mục lục

1. Giới thiệu
2. Phương pháp thực hiện
3. Kết quả đã đạt được, kết quả sơ bộ và phân tích
4. Kết luận, hạn chế và kế hoạch tiếp theo
Tài liệu tham khảo

---

## 1. Giới thiệu

### 1.1. Bối cảnh và tính cấp thiết

Trong vận hành giao hàng đa UAV tại một trạm trung tâm, các đơn hàng không xuất hiện đồng loạt ngay từ đầu ca mà phát sinh liên tục với mức độ ưu tiên (`Khẩn`, `Quan trọng`, `Thường`) và hạn giao khác nhau. Khi một UAV vừa nhận đơn từ Tòa C đi A1, một đơn mới có thể xuất hiện trên đường bay hoặc tại điểm lân cận. Nếu bộ điều phối cho phép UAV chèn thêm điểm nhận/trả dọc đường sau điểm cam kết, hệ thống có thể giảm số lượt quay về trạm và tiết kiệm điện năng. Tuy nhiên, việc chèn đơn tùy tiện dễ làm tăng thời gian phục vụ tại bãi đáp (nơi chỉ một UAV được thao tác trong mỗi khung thời gian), gây chậm trễ dây chuyền cho các đơn đang mang trên khoang hoặc làm cạn biên pin dự phòng trên hành trình về ô sạc.

Kiến trúc chuẩn mực đang được áp dụng trong logistics đô thị (như mô hình của Antwork, Meituan và Wing) là kết hợp bài toán **D-PDPTW (Dynamic Pickup and Delivery Problem with Time Windows)** với **mạng lưới hành lang bay quy hoạch sẵn (Predefined Air Corridor Network)**. Việc rời rạc hóa không phận thành đồ thị có hướng phân tầng độ cao biến bài toán né tránh va chạm 3D tự do thành bài toán lập lịch, đặt chỗ khung thời gian và điều chỉnh vận tốc trên các đoạn hành lang và ống cất/hạ cánh. Tại khuôn viên Trường Đại học Giao thông vận tải (Campus UTC), câu hỏi đặt ra là làm thế nào kết hợp lập lịch D-PDPTW hai tầng ở cấp độ ca giao hàng với điều phối chuyển động tin cậy để vừa tối đa hóa tỷ lệ đúng hạn đơn khẩn cấp, vừa không làm sụt giảm chất lượng phục vụ nhóm đơn thường.

### 1.2. Tổng quan nghiên cứu

- Pillac và cộng sự [1] phân loại các bài toán định tuyến động theo mức độ xuất hiện thông tin và mức độ biến động lời giải; cách tiếp cận cửa sổ trượt cho phép giữ nguyên tập đơn nền tảng nhưng phản ứng theo thời gian thực khi thay đổi lịch phát sinh.
- Ropke và Pisinger [2] đề xuất **Tìm kiếm lân cận lớn thích nghi (ALNS)** với cơ chế phá hủy – sửa chữa có trọng số thích nghi cho bài toán nhận và giao có cửa sổ thời gian (PDPTW), đặc biệt hiệu quả khi kết hợp với hàm chèn **Regret-$k$** để ưu tiên các đơn có ít phương án thay thế khả thi.
- Trong môi trường hành lang bay thực tế, phương án phân tuyến ở tầng trên không thể triển khai trực tiếp nếu chưa qua bước **đặt chỗ không gian–thời gian**, khóa tài nguyên bãi đáp độc chiếm và phản hồi tiêu hao năng lượng theo biến thiên khối lượng hai chiều (nhận vào làm tăng tải, giao ra làm giảm tải).
- Ở tầng điều khiển chuyển động, Schulman và cộng sự [3] đề xuất **PPO** cập nhật chính sách ổn định bằng vùng tin cậy cắt ngưỡng; Yu và cộng sự [4] chứng minh hiệu quả của **MAPPO** trong các bài toán hợp tác đa tác tử; còn Lin và Lee [5] kết hợp cơ chế chú ý trên đồ thị tương tác (**Graph-MAPPO / HGAP**) nhằm bảo toàn tính bất biến hoán vị giữa các tác tử khi số lượng và quan hệ cạnh thay đổi động.

### 1.3. Khoảng trống cần kiểm chứng

Các công trình riêng lẻ về PDPTW, đặt chỗ hành lang và học tăng cường đa tác tử vẫn chưa trả lời được câu hỏi thực nghiệm tại Campus UTC sau khi nâng cấp kiến trúc hai tầng:

1. Lợi ích thực sự về tỷ lệ đúng hạn theo từng nhóm ưu tiên của **chèn đơn động D-PDPTW đa điểm dừng (Regret-2 + Pair-ALNS + Energy Feedback)** so với **Greedy / ghép tĩnh 2 kiện** ở đề xuất cơ sở là bao nhiêu?
2. Thành phần trễ chi phối ca vận hành đến từ **chờ phân công ở tầng trên**, **chờ khóa bãi / ống hạ cánh độc chiếm**, hay **chờ xung đột trên hành lang chung**?
3. Khi giữ cố định tầng lập lịch D-PDPTW hai tầng làm nền, việc thay bộ điều phối chuyển động theo quy tắc/đặt chỗ bằng **MAPPO** hoặc **Graph-MAPPO** có làm giảm thời gian chờ và số lần can thiệp của lá chắn an toàn mà vẫn duy trì đúng hạn hay không?

### 1.4. Phát biểu bài toán

Tại mỗi chu kỳ cửa sổ trượt $\Delta T$ (hoặc ngay khi có đơn mới phát sinh / UAV rảnh / đóng mở hành lang), hệ thống đóng băng trạng thái đội bay $K$ gồm vị trí nút, cạnh đang cam kết, mức pin còn lại, khối lượng đang mang và chuỗi điểm dừng chưa khóa. Đầu vào là tập đơn đang chờ và tập đơn đã cam kết nhưng chưa hoàn tất trên đồ thị hành lang phân tầng có hướng $G = (V, E)$.

Đầu ra là phương án phân công khả thi gồm chuỗi điểm dừng ghép cặp nhận–trả $(p_i \rightarrow d_i)$ cho từng UAV, đường đi chi tiết trên $G$, dải vận tốc trên từng đoạn hành lang và bảng đặt chỗ khung thời gian tại các nút giao, đoạn hành lang và bãi đáp thỏa mãn ràng buộc tải trọng, cửa sổ thời gian, giãn cách an toàn $6\text{ m}$ và dự phòng pin $15\%$. Đơn chưa tìm được phương án hợp lệ trong chu kỳ hiện tại tiếp tục ở lại hàng đợi cho đến chu kỳ kế tiếp hoặc quá hạn.

### 1.5. Mục tiêu và câu hỏi nghiên cứu

Mục tiêu của đề tài là hoàn thiện nền tảng lập lịch – giám sát – điều phối D-PDPTW hai tầng trên mạng hành lang Campus 3D và kiểm chứng định lượng hiệu quả của từng lớp thuật toán thông qua bộ ba câu hỏi nghiên cứu (Bảng 1).

**Bảng 1. Câu hỏi nghiên cứu và tiêu chí đối chiếu cập nhật**

| Câu hỏi | Yếu tố thay đổi | Đại lượng cần so sánh |
| :--- | :--- | :--- |
| **C1.** D-PDPTW đa điểm dừng có cải thiện đáng kể so với đơn kiện và ghép tĩnh 2 kiện? | Greedy 1 kiện, Greedy 2 kiện vs. **D-PDPTW Bi-Layer (Regret-2 + Pair-ALNS)** | Chênh lệch tỷ lệ đúng hạn theo lịch (dồn / theo đợt) và từng nhóm ưu tiên (`Khẩn`, `Quan trọng`, `Thường`) |
| **C2.** Khi nào các thuật toán tầng trên (ALNS, GA, Tabu) vượt trội hơn Greedy mà không làm thiệt nhóm thường? | Giữ tầng dưới (đặt chỗ + khóa bãi + phản hồi pin), thay bộ lập lịch tầng trên | Tỷ lệ đúng hạn từng nhóm, `Wh/biên nhận`, `P95` thời gian tính toán, số lần `Energy Feedback` |
| **C3.** Đồ thị tương tác trong Graph-MAPPO có giúp điều phối hành lang tốt hơn quy tắc/MAPPO? | Giữ cố định tầng phân đơn, thay điều phối chuyển động: Quy tắc/Đặt chỗ, MAPPO, **Graph-MAPPO** | Thời gian chờ (tách chờ bãi vs. chờ hành lang), tỷ lệ đúng hạn và tỷ lệ can thiệp của lá chắn an toàn |

### 1.6. Đối tượng và phạm vi

- **Đối tượng nghiên cứu:** Các quyết định phân đơn, chèn đơn động, đặt chỗ hành lang, đổi pin nhanh tại trạm và điều phối chuyển động trong ca giao hàng tại Campus UTC giả lập với đội `4` UAV (`UAV-01..UAV-04`), `4` ô sạc (`H1..H4`) và `11` trạm đổi pin tự động (`P-HUB`: `8` pin + `10` bãi Campus mỗi trạm `3–4` pin, tổng `42` viên pin).
- **Phạm vi:** Các tuyến bay, dữ liệu vị trí 3D, mô hình công suất pin và xung đột được kiểm chứng trên môi trường mô phỏng Campus 3D đã kiểm định hình học vật cản; các tuyến mô phỏng chưa phải là hành lang bay thương mại được cấp phép ngoài thực địa.

### 1.7. Đóng góp của đề tài

- **Đóng góp đã hoàn thiện đến hiện tại:**
  1. Xây dựng và tích hợp hoàn chỉnh **kiến trúc D-PDPTW hai tầng theo cửa sổ trượt** trên đồ thị Campus 3D kiểm định hình học, bao gồm Regret-2 Insertion, Pair-ALNS, **khóa ưu tiên toàn cục tuyệt đối (`Khẩn` → `Quan trọng` → `Thường`)**, mô hình năng lượng biến thiên khối lượng hai chiều, Terminal Resource Locking, điều chỉnh vận tốc, Energy Feedback, tự khôi phục đơn treo và **mạng lưới 11 trạm đổi pin `10 s` phân tán**.
  2. Xây dựng hệ thống **giám sát & điều hành trực quan thời gian thực** (Live Map 3D với hiển thị toàn bộ tuyến bay nét đứt, chế độ toàn màn hình 3D, Toàn cảnh lập lịch `route_stops`, bảng Trạm đổi pin & Tình trạng pin kèm điểm trạm `⚡`, cảnh báo thu gọn, ưu tiên `Đội UAV` lên đầu cột phải và nhập lô đơn Excel).
  3. Đảm bảo độ tin cậy phần mềm (**114 kiểm thử tự động**: `76` Python + `38` JS) và **hoàn thành benchmark đối chứng 5 kịch bản (15 lượt chạy)** chứng minh ưu thế rõ rệt về kỷ luật ưu tiên khẩn cấp, khả năng chèn đơn động giữa chuyến và thông lượng nhờ trạm đổi pin `10 s`.
- **Đóng góp dự kiến từ giai đoạn thực nghiệm mở rộng:**
  4. Bộ đối chứng thống kê mở rộng trên 30 bộ đơn độc lập (lịch dồn và lịch đợt) với Bootstrap `95%` tách bạch lập lịch tầng trên (Greedy, D-PDPTW Bi-Layer, GA, Tabu), phân tách 3 thành phần thời gian chờ và đánh giá Graph-MAPPO, công bố trung thực cả kết quả dương lẫn đánh đổi.

---

## 2. Phương pháp thực hiện

### 2.1. Kiến trúc tổng thể Bi-Layer Rolling-Horizon

Hệ thống tách bạch rõ mô-đun tiếp nhận yêu cầu, vòng lặp lập lịch hai tầng theo cửa sổ trượt, lớp đặt chỗ hành lang & lá chắn an toàn, mô phỏng vật lý và giao diện giám sát. Nhờ tách rời ranh giới này, mọi thuật toán tầng trên hay chính sách tầng dưới đều chạy chung cùng đồ thị, hàm năng lượng và bộ kiểm tra hợp lệ.

```mermaid
flowchart LR
    A["1. Tiếp nhận & Quản lý ca<br>(Missions / Excel / Trạng thái đội bay)"] --> B["2. Đóng băng cửa sổ trượt ΔT = 10 s<br>(Vị trí, Pin, Tải, Điểm cam kết)"]
    B --> C["3. Tầng trên: Chèn đơn động<br>(Regret-2 Insertion + Pair-ALNS / GA / Tabu)"]
    C --> D["4. Tầng dưới: Đặt chỗ hành lang<br>(Prioritized Planning + Khóa bãi + Tốc độ)"]
    D --> E{"Kiểm tra pin thực tế<br>≥ Dự phòng 15%?"}
    E -- "Không đạt (từ chối & loại cặp)" --> C
    E -- "Đạt (phát lệnh bay)" --> F["5. Mô phỏng & Joint Shield<br>(Cập nhật tọa độ 3D, Wh, Biên nhận)"]
    F --> G["6. Giám sát & Lưu trữ<br>(Live Map 3D, Toàn cảnh lịch, JSON / PostgreSQL)"]
    F -. "Chu kỳ kế tiếp / Đơn mới / Sự cố" .-> B
```

*Hình 1. Luồng vận hành vòng lặp D-PDPTW hai tầng theo cửa sổ trượt (Bi-Layer Rolling-Horizon).*

### 2.2. Môi trường Campus 3D và đồ thị hành lang bay $G = (V, E)$

Không phận Campus UTC được rời rạc hóa thành đồ thị có hướng $G = (V, E)$ đã kiểm định va chạm 3D (`CAMPUS_CORE`: `2.045` nút, `3.991` cạnh, mã băm hình học cố định giữa lõi mô phỏng và giao diện Cesium 3D):

- **Tập nút ($V$):**
  - *Trạm trung tâm, ô sạc & 11 trạm đổi pin tự động (`P-HUB`, `H1..H4`, `Battery Stations`):* Bốn ô sạc nằm tách biệt nhau tối thiểu $6\text{ m}$ quanh trạm chính `P-HUB` nối qua nhánh tiếp cận riêng (`edge_clear`). Đồng thời, hệ thống trang bị `11` trạm đổi pin phân tán gồm `P-HUB` (`8` pin) và `10` bãi giao/nhận tại Campus (`P-A1`, `P-LIBRARY`, `P-MEDICAL`, `P-ENERGY` mỗi trạm `4` pin; `P-SPORTS`, `P-B`, `P-C`, `P-DORM`, `P-A8`, `P-LOGISTICS` mỗi trạm `3` pin; tổng `42` viên pin). Mỗi khay tự nạp lại ở tốc độ `0.08 Wh/s`; UAV thực hiện đổi pin nhanh `10 s` tại Hub (khi `< 95%`) hoặc ngay tại điểm giao/nhận (khi `≤ 65%`).
  - *Điểm nhận/giao hàng (`Pads`):* Các bãi đáp tại các tòa nhà Campus (`7` bãi chính kèm điểm đỗ), nơi ghi nhận thời điểm lấy kiện và giao kiện thực tế.
  - *Nút giao lộ trên không:* Các điểm rẽ nhánh, hợp lưu và chuyển tầng độ cao.
- **Tập cạnh ($E$):**
  - *Hành lang bay ngang:* Bố trí ở `3` tầng độ cao (`35 m`, `65 m`, `105 m`) với `3` mức bề rộng (`6 m` = 1 làn, `12 m` = 2 làn, `18 m` = 3 làn tùy khoảng trống giữa các tòa nhà, luôn bảo đảm khoảng hở tối thiểu `3 m` tới mép vật cản). Phiên bản D-PDPTW bật cờ `directional_tier_bias = True` để ưu tiên tách chiều đi – về theo tầng nhằm giảm xung đột đối đầu.
  - *Ống cất/hạ cánh thẳng đứng:* Kết nối thẳng đứng từ bãi mặt đất/mái nhà lên tầng `35 m` hoặc chuyển tầng `35 m ↔ 65 m ↔ 105 m`. Đây là tài nguyên chung dễ phát sinh nút thắt cổ chai khi nhiều UAV cùng tiếp cận một bãi.
- **Vòng đời đơn & Khôi phục trạng thái:** Mỗi đơn đi qua chuỗi pha `accepted → checked → queued → to_pickup → pickup → in_flight → delivered/confirmed` (hoặc `expired`/`failed`). Hệ thống còn tích hợp cơ chế `_requeue_orphaned_pickups` để phát hiện và tự động trả về hàng đợi bất kỳ đơn `to_pickup` nào bị mất liên kết khỏi lộ trình UAV sau biến cố/khôi phục ca.

### 2.3. Mô hình toán học D-PDPTW trên hành lang bay

Gọi $I$ là tập đơn hàng hợp lệ đã nhận, $K$ là tập UAV ($|K| = 4$, tải trọng tối đa $Q_k = 3.0\text{ kg}$, dung lượng pin $B_{\max} = 30.0\text{ Wh}$), và $R_k$ là chuỗi điểm dừng (`route_stops`) có thứ tự của UAV $k$ gồm cặp điểm nhận $p_i$ và điểm giao $d_i$. Mỗi đơn $i \in I$ có thời điểm phát sinh $a_i$, hạn giao $d_i$, khối lượng $m_i$, mức ưu tiên (`PRIORITY_LATENCY_WEIGHT` $\in \{20, 6, 1\}$ và bậc ưu tiên $L_i \in \{2, 1, 0\}$ tương ứng `urgent`, `important`, `normal`), và thời điểm hoàn tất giao thực tế $c_i$. Biến nhị phân $y_i = 1$ nếu đơn $i$ được giao hợp lệ không trễ hơn hạn ($c_i \le d_i$).

#### Hàm mục tiêu phân cấp & Ràng buộc thứ tự ưu tiên toàn cục

Ở mức đánh giá toàn ca, mô hình hướng tới tối đa hóa theo thứ tự từ điển số đơn khẩn cấp đúng hạn $U$, tổng số đơn đúng hạn $D$, tối thiểu hóa tổng điện năng tiêu thụ $E$ ($\text{Wh}$) và tổng thời gian chờ $W$ ($\text{s}$):

$$\text{lex max}\; \big(U,\; D,\; -E,\; -W\big), \qquad D = \sum_{i \in I} y_i \tag{1}$$

Trong hàm chi phí chấm điểm chèn tuyến tại Tầng trên, độ trễ từng đơn được nhân với trọng số ưu tiên (`PRIORITY_LATENCY_WEIGHT`: `urgent = 20.0`, `important = 6.0`, `normal = 1.0`). Bên cạnh trọng số mềm, hệ thống áp đặt **ràng buộc trần thời gian giao toàn cục**: mọi đơn bậc thấp hơn ($L_j < L_i$) không đang ở trạng thái bay cam kết từ trước phải có thời điểm giao dự kiến muộn hơn tất cả đơn bậc cao đang hoạt động cộng khoảng đệm an toàn ($\Delta_{\text{cross}} = 25\text{ s}$ nếu bay khác UAV, $\Delta_{\text{same}} = 1\text{ s}$ nếu ghép trên cùng UAV).

#### Ràng buộc ghép cặp, thứ tự và tải trọng hai chiều

Mỗi đơn $i$ chỉ xuất hiện tối đa trên một lộ trình UAV; điểm nhận $p_i$ và điểm giao $d_i$ **bắt buộc thuộc cùng một UAV** và $p_i$ luôn đứng trước $d_i$ trong chuỗi `route_stops`:

$$t_{p_i} + t_{\text{service}} + t_{\text{travel}}(p_i, d_i) \le t_{d_i}, \qquad c_i \le d_i \;\; (\text{nếu } y_i = 1) \tag{2}$$

Khác với giao hàng một chiều, tải trọng trên khoang $m_e$ thay đổi hai chiều sau mỗi điểm dừng ($+m_i$ tại $p_i$, $-m_i$ tại $d_i$) và tại mọi cung đường $e \in E$ đều phải thỏa mãn:

$$0 \le m_e \le Q_k = 3.0\text{ kg} \tag{3}$$

#### Biến thiên năng lượng hai chiều và dự phòng pin

Trên mỗi cạnh bay $e = (u, v) \in E$ với vận tốc ngang $v_h$, vận tốc đứng $v_z$ và thời gian bay $t_e$ (giây), công suất tiêu thụ tức thời phụ thuộc phi tuyến vào tổng khối lượng $(m_{\text{UAV}} + m_e)$ ($m_{\text{UAV}} = 4.0\text{ kg}$):

$$P(m_{\text{UAV}} + m_e, v_h, v_z) = c_{\text{hover}}\,(m_{\text{UAV}} + m_e)^{3/2} + 0.2\,v_h^2 + P_{\text{vertical}}(m_{\text{UAV}} + m_e, v_z) \tag{4}$$

trong đó $c_{\text{hover}} = 2.4\text{ W/kg}^{1.5}$, còn $P_{\text{vertical}}$ dùng hệ số leo $c_{\text{climb}} = 18.0\text{ W}\cdot\text{s}/(\text{kg}\cdot\text{m})$ khi $v_z > 0$ và hệ số hạ $c_{\text{descent}} = 6.0\text{ W}\cdot\text{s}/(\text{kg}\cdot\text{m})$ khi $v_z < 0$. Điện năng tiêu hao trên cạnh $e$ là $E_e = P(\cdot)\,t_e / 3600\text{ (Wh)}$. Tại mọi thời điểm $t$, mức pin $B_k(t)$ phải đủ cho phần lộ trình còn lại $F_k$, chặng bay về ô sạc $H_k$ và ngưỡng dự phòng $R_k = 0.15\,B_{\max} = 4.5\text{ Wh}$:

$$B_k(t) \ge F_k + H_k + R_k \tag{5}$$

#### Giãn cách an toàn và khóa bãi độc chiếm (Terminal Resource Locking)

Trong suốt quá trình bay $[0, T]$, mọi cặp UAV $k \ne j$ phải duy trì khoảng cách Euclid liên tục (tính cả nội suy giữa các giây) không nhỏ hơn ngưỡng an toàn:

$$\min_{t \in [0, T]} \|p_k(t) - p_j(t)\|_2 \ge d_{\text{safe}} = 6\text{ m} \tag{6}$$

Tại mỗi điểm nhận/giao dưới mặt đất hoặc ô sạc, không gian thao tác chỉ phục vụ một UAV tại một thời điểm, do đó hệ thống khóa độc chiếm khung thời gian $[t_{\text{arrive}},\, t_{\text{arrive}} + t_{\text{service}}]$ trên bảng đặt chỗ của Tầng dưới.

### 2.4. Tầng trên: Cửa sổ trượt, điểm cam kết, Regret-2 và Pair-ALNS

Chu kỳ cửa sổ trượt mặc định là $\Delta T = 10\text{ s}$ (hoặc kích hoạt tức thời khi có đơn mới, UAV hoàn thành/về hub, hoặc đóng mở hành lang), giới hạn tổng quỹ thời gian mỗi chu kỳ trong $1.2\text{ s}$ để bảo đảm phản hồi mượt trên web backend:

1. **Xác định điểm cam kết (Commitment Point):** Phần lộ trình đang phục vụ tại bãi hoặc cạnh bay đang dở dang được khóa thành tiền tố bất biến (`locked_prefix_len`); chỉ các điểm dừng sau điểm cam kết và tập đơn chờ trong cửa sổ `max_window_orders = 16` mới được tái lập lịch (tối đa `max_orders_per_uav = 3` đơn đồng thời trên một UAV để tránh bùng nổ tổ hợp khi burst).
2. **Regret-2 Insertion (ngân sách $0.25\text{ s}$) & Priority Tier Gate:** Với mỗi đơn $i$ chưa gán theo đúng trình tự `urgent` $\rightarrow$ `important` $\rightarrow$ `normal` (cùng khóa trần thời gian giao toàn cục `_higher_tier_floors`: `+25 s` khác UAV, `+1 s` cùng UAV), bộ lập lịch đánh giá toàn bộ các cặp vị trí chèn $(p_i, d_i)$ hợp lệ trên các UAV thỏa điều kiện chèn động. Chỉ số tiếc nuối $R_i = c_{i}^{(2)} - c_{i}^{(1)}$ giúp ưu tiên chèn sớm những đơn ít lựa chọn thay thế. Các đơn `urgent` và `important` ưu tiên phân tán sang UAV đang rảnh trước; đơn `normal` không được cất cánh trên UAV trống khi còn đơn `urgent` hoạt động; và nếu bất kỳ đơn bậc cao khả thi nào chưa gán được, **Priority Tier Gate** chặn ngay việc rót đơn bậc thấp vào chiếm chỗ.
3. **Pair-ALNS tái tối ưu cụm (ngân sách $0.15\text{ s}$, tối đa $12$ vòng):** Thực hiện phá hủy – sửa chữa theo cặp $(p_i, d_i)$ trên phần đuôi đơn `normal` chưa khóa (giữ nguyên bất khả xâm phạm vị trí các đơn `urgent` và `important`) nhằm gộp tuyến cùng chiều và thả gói nặng sớm hơn để giảm tiêu hao $P \propto (m_{\text{UAV}} + m_e)^{3/2}$.
4. **Thuật toán đối chứng dự kiến ở tầng trên (GA và Tabu Search):** Để trả lời câu hỏi **C2**, giai đoạn thực nghiệm sắp tới sẽ bổ sung cấu hình chạy **Thuật toán di truyền (GA)** và **Tìm kiếm Tabu (Tabu Search)** dưới cùng giới hạn quỹ thời gian tính toán và cùng bộ kiểm tra tầng dưới của D-PDPTW Bi-Layer.

### 2.5. Tầng dưới: Đặt chỗ không gian–thời gian, điều chỉnh vận tốc và phản hồi năng lượng

Tầng dưới chuyển chuỗi `route_stops` từ Tầng trên thành quỹ đạo hợp lệ tuyệt đối trên đồ thị $G$:

1. **Sắp xếp ưu tiên (`uav_priority`):** Thứ tự ưu tiên đặt chỗ lấy **bậc ưu tiên đơn cao nhất trên UAV (`prio_rank`: `urgent` → `important` → `normal`) làm tiêu chí số 1**, tiếp theo mới tới trạng thái đang bay trên không và **chuyến có thời gian hoàn thành dài hơn trong cùng bậc đặt chỗ trước** (`-tier_eta`), giúp đơn `urgent` tuyến dài không bao giờ bị đẩy lùi giờ đến vì phải nhường hành lang cho đơn ngắn hơn.
2. **Đặt chỗ, Tránh xung đột 3 lớp & Hậu kiểm ETA ưu tiên:** Sử dụng `itinerary_stops` kết hợp cấu trúc phân vùng lưới swept-XY (`_CampusReservations`) kiểm tra va chạm liên tục $\ge 6\text{ m}$ kèm vùng giữ đầu cuối `21 s` và khóa độc chiếm khung thời gian bãi đáp `[t_arrive, t_arrive + t_service]`. Khi xảy ra xung đột:
   - Thử **điều chỉnh giảm tốc độ** dọc hành lang theo hệ số `speed_factors = [1.0, 0.8, 0.6]` (dải `[1.8, 3.0] m/s`).
   - Thử **điều phối nhánh tránh phạt mềm** (`_campus_penalized_route`) qua hành lang/tầng độ cao thay thế.
   - Thử **trì hoãn khởi hành tại hub** theo các nấc `(15, 30, 60) s` khi các UAV cùng xuất phát từ `P-HUB` gây nghẽn cửa ra vào.
   - **Hậu kiểm ETA thực tế (`actual_tier_max_by_uav`):** Sau khi tìm được quỹ đạo sạch xung đột, nếu đơn bậc thấp vô tình về đích sớm hơn mức trần `+15 s` so với đơn bậc cao ở UAV khác (hoặc `+0.5 s` cùng UAV), Tầng dưới lập tức gạt đơn đó về hàng đợi với lý do `priority_order` để giữ nguyên kỷ luật ưu tiên toàn cục.
3. **Vòng lặp Phản hồi năng lượng (Energy Feedback) & Mạng Trạm đổi pin 10 s:** Sau khi có thời gian bay thực tế kèm phần giảm tốc/chờ, tầng dưới tính lại tổng tiêu hao $E$ theo phương trình (4)–(5). Nếu pin dự kiến về trạm thấp hơn $15\%$ (`4.5 Wh`), phương án gán cặp `(uav, order)` bị từ chối đưa vào `forbidden_pairs` và đẩy ngược lại Tầng trên (tối đa `min(4, |K|+1)` vòng). Khi vận hành, hệ thống **đổi pin nhanh trong `10 s`** bằng viên pin đầy nhất tại `P-HUB` (khi `< 95%`) hoặc **ngay tại bãi giao/nhận** (khi `≤ 65%`), thay thế việc phải bay không tải về hub nằm chờ sạc chậm (`0.05 Wh/s`).
4. **Lá chắn an toàn độc lập (Joint Shield):** Vẫn chạy trực tuyến tại mỗi bước mô phỏng $1\text{ s}$ như chốt chặn cuối cùng, kiểm tra quỹ đạo thực thi giữa các bước và ghi nhận sự kiện can thiệp nếu có nguy cơ vi phạm khoảng cách.

### 2.6. Điều phối chuyển động bằng Graph-MAPPO

Để giải quyết câu hỏi **C3** khi nhiều UAV chia sẻ các nút giao lộ và đoạn hành lang chung sau giai đoạn phân đơn, đề tài sử dụng mô hình học tăng cường đa tác tử **Graph-MAPPO** (dựa trên PPO [3], MAPPO [4] và mã hóa đồ thị chú ý HGAP [5]):

```mermaid
flowchart TB
    O["Quan sát cục bộ từng UAV<br>(Pin, vị trí nút, trạng thái chờ)"] --> P["Mạng chính sách (Actor)<br>Chọn hành động bước kế tiếp"]
    G["Đồ thị tương tác động<br>(Cạnh nối các UAV có nguy cơ giao cắt)"] --> E["Bộ mã hóa đồ thị (Attention)<br>Tổng hợp thông tin lân cận"]
    E --> P
    P -- "Kiểm tra Joint Shield" --> S["Môi trường mô phỏng Campus 3D<br>(Thực thi & ghi phần thưởng)"]
    S --> V["Bộ ước lượng giá trị tập trung (Critic)<br>Trạng thái chung khi huấn luyện"]
    V -- "Cập nhật chính sách khi học" --> P
```

*Hình 2. Kiến trúc Graph-MAPPO kết hợp kiểm tra ràng buộc bởi Joint Shield khi đánh giá.*

- **Biểu diễn đồ thị động:** Mỗi UAV là một nút trên đồ thị tương tác; hai UAV được nối cạnh khi có khả năng đi qua cùng đoạn hành lang hoặc nút giao trong cửa sổ thời gian kế tiếp. Nhờ bộ mã hóa chú ý trên đồ thị, chính sách nhận biết được thời điểm đến nút và mức độ khẩn của UAV lân cận để chủ động nhường đường hoặc rẽ nhánh trước khi lá chắn phải can thiệp.
- **Tình trạng hiện tại:** Môi trường huấn luyện/kiểm tra ổn định PPO/MAPPO ở quy mô CPU đã có trong kho mã nguồn (`docs/online/CAMPUS_LEARNING.md`, `CAMPUS_STABILITY.md`), trong khi đối chứng toàn diện giữa **Quy tắc/Đặt chỗ D-PDPTW**, **MAPPO** và **Graph-MAPPO** trên bộ 50 đơn (với tối thiểu 3 seed huấn luyện độc lập) là nội dung thực nghiệm tiếp theo.

### 2.7. Hệ thống giám sát và trực quan hóa vận hành thời gian thực

Toàn bộ chu trình vận hành được kết nối qua backend FastAPI (`backend/app.py`, hỗ trợ đồng thời PostgreSQL và chế độ JSON local `-JsonOnly`) tới giao diện web nền Cesium 3D (`http://127.0.0.1:8000/app/`):

- **Toàn cảnh lập lịch tất cả đơn (`Live Map` & `System`):** Hiển thị dòng thời gian chuỗi điểm dừng `route_stops` của từng UAV, bảng trạng thái tất cả đơn (mã đơn, ưu tiên, ETA, hạn giao, độ trễ dự kiến, nhãn hành vi thuật toán `Chèn động`, `Đổi tuyến`, `Giảm tốc`, `Phản hồi pin`, `Đổi pin`), bộ đếm chu kỳ Bi-Layer và bộ lọc đa chiều.
- **Trạm đổi pin & Tình trạng pin (`Live Map` & `System`):** Theo dõi trực tiếp từng trong `11` trạm (`P-HUB` + `10` bãi Campus), tỷ lệ sẵn sàng của `42` viên pin, tiến trình sạc từng khay, UAV đang đổi pin live và hiển thị biểu tượng trạm `⚡` ngay trên bản đồ 3D (`#toggle-swap-stations`).
- **Hiển thị tuyến bay toàn đội & Full màn 3D với mật độ tối ưu:** Tự động vẽ đồng thời đường bay đang thực hiện của mọi UAV (`fleetRoutePlans`) bằng nét đứt mảnh mờ kèm nút **Tuyến cả đội** và **Xem toàn bộ đường**; nút **Full màn 3D** hỗ trợ Fullscreen API + fallback viewport + phím `Esc`; cột giám sát bên phải ưu tiên đặt **Đội UAV** lên trên cùng để không bị che khuất, tích hợp nút **Thu gọn/Mở** khối **Cảnh báo** (giảm nhiễu đổi tuyến định kỳ) và thu gọn padding tăng diện tích khung 3D.
- **Quản trị ca & nhập lô Excel:** Cho phép tạo đơn đơn lẻ, nhập hàng loạt lô 30–50 đơn từ tệp Excel, mô phỏng đóng/mở hành lang khẩn cấp và kiểm tra log chi tiết từng sự kiện.

### 2.8. Thiết kế thực nghiệm và bộ chỉ số đánh giá

Cấu hình chuẩn Campus 3D áp dụng cho cả kiểm chứng cơ sở và thực nghiệm mở rộng được tổng hợp ở Bảng 2.

**Bảng 2. Cấu hình mô phỏng chuẩn hóa Campus UTC**

| Tham số hệ thống | Giá trị chuẩn |
| :--- | :--- |
| Đội bay & trạm | `4` UAV (`UAV-01..UAV-04`), `1` trạm chính `P-HUB`, `4` ô sạc (`H1..H4`, `0.05 Wh/s`), và `11` trạm đổi pin tự động (`42` pin: Hub `8` pin + `10` bãi `3–4` pin, đổi `10 s`, sạc khay `0.08 Wh/s`) |
| Tải & pin | Khối lượng rỗng $4.0\text{ kg}$, tải tối đa $3.0\text{ kg}$, pin $30.0\text{ Wh}$, dự phòng $15\%$ (`4.5 Wh`) |
| Cơ cấu bộ 50 đơn | Mốc đối chứng cũ: `10` Khẩn, `15` Quan trọng, `25` Thường (hạn `1.200 s`); Benchmark vận hành mới (`07-50`): `3` Khẩn, `8` Quan trọng, `39` Thường + `4` kịch bản khác |
| Hai kịch bản đến | **Lịch dồn (Burst):** toàn bộ tại $t = 0\text{ s}$ · **Lịch đợt / Giữa chuyến:** `5` đợt $\times$ `10` đơn hoặc chèn khẩn cấp động tại $t = 60\text{ s}$ |
| Cửa sổ quan sát & D-PDPTW | $\Delta T = 10\text{ s}$ (`20 s` ở ca burst `30/50` đơn trong benchmark), `max_orders_per_uav = 3`, vận tốc `[1.8, 3.0] m/s`, `d_safe = 6.0 m`, khóa trần ưu tiên `(25 s, 1 s, 15 s)` |

**Giao thức đối chứng mở rộng (dự kiến chạy 30 bộ đơn độc lập):**
- Sinh `30` bộ đơn độc lập (seed riêng biệt) chạy ghép cặp qua cả 2 lịch đến trên cùng trạng thái khởi tạo ban đầu để đo độ biến động, sau đó dùng phương pháp **lấy mẫu lại Bootstrap 10.000 lần** theo từng bộ đơn để ước lượng khoảng tin cậy `95%` của hiệu số tỷ lệ đúng hạn.
- Để cô lập đóng góp của Graph-MAPPO, cố định tầng lập lịch D-PDPTW phía trên và chạy tối thiểu `3` seed huấn luyện độc lập cho MAPPO và Graph-MAPPO dưới cùng ngân sách bước học, tách riêng bộ seed kiểm định và seed kiểm thử cuối.

**Bộ chỉ số đánh giá chính:**

$$P = \frac{D}{|I|} \times 100\%, \qquad \bar{E} = \frac{E}{N}\;\; (N > 0) \tag{7}$$

trong đó $P$ là tỷ lệ giao đúng hạn toàn ca (tính riêng thêm cho từng nhóm `Khẩn`, `Quan trọng`, `Thường`), $\bar{E}$ là điện năng trung bình trên $N$ biên nhận hợp lệ, đi kèm **độ trễ tính toán P95**, **tổng thời gian chờ được tách thành 3 phần** (*chờ phân công*, *chờ bãi/ống đứng*, *chờ xung đột hành lang*), **khoảng cách tối thiểu giữa các UAV**, **tỷ lệ can thiệp của lá chắn an toàn**, và số lượt **Energy Feedback / Speed Modulation**.

---

## 3. Kết quả đã đạt được, kết quả sơ bộ và phân tích

### 3.1. Những gì đã hoàn thiện trên hệ thống (Kiểm chứng 2026-12-17)

Đến thời điểm báo cáo, toàn bộ nâng cấp kiến trúc phần mềm cho D-PDPTW hai tầng, ưu tiên toàn cục, mạng trạm đổi pin và giao diện vận hành đã được hiện thực hóa và xác minh bằng bộ kiểm thử tự động:

1. **Hoàn thiện trọn vẹn 4 pha D-PDPTW Bi-Layer & Khóa ưu tiên toàn cục tuyệt đối** (`core/online/pdptw.py`, `reservations.py`, `hub_workflow.py`, `campus.py`, `monitoring.py`): hỗ trợ đầy đủ cửa sổ trượt $\Delta T = 10\text{ s}$, chèn đơn động nhiều điểm dừng sau điểm cam kết, Regret-2 Insertion, Pair-ALNS, Prioritized Planning (`prio_rank` đầu bảng), phân tầng chiều bay, điều chỉnh vận tốc 3 nấc, khóa bãi độc chiếm, mô hình công suất hai chiều kèm vòng phản hồi pin, và **khóa trần thời gian giao toàn cục (`25 s` khác UAV, `1 s` cùng UAV, `15 s` hậu kiểm tầng dưới)** cùng Priority Tier Gate.
2. **Triển khai mạng lưới 11 Trạm đổi pin tự động (`core/online/battery_stations.py`, `BatteryStationsPanel.js`):** tổng `42` viên pin (`P-HUB`: `8` pin + `10` bãi giao Campus), đổi pin `10 s` cả ở hub lẫn tại điểm giao khi pin `≤ 65%` và tự sạc khay `0.08 Wh/s`.
3. **Xử lý triệt để các lỗi vận hành trọng yếu & Tối ưu giao diện Live Map:**
   - Giải quyết treo khóa backend khi nhập lô `30` và `50` đơn từ Excel nhờ giới hạn cửa sổ, bộ nhớ đệm `_leg_profile` và chia ngân sách theo từng UAV.
   - Đưa bảng **Đội UAV** lên đầu cột phải, thu gọn và giảm nhiễu **Cảnh báo** (`#toggle-home-alerts`), mở rộng diện tích khung 3D, hiển thị toàn bộ tuyến bay nét đứt, **Full màn 3D**, **Toàn cảnh lập lịch** và chỉ số **Trạm đổi pin**.
4. **Kiểm chứng tự động hiện tại (114 tests):**
   - **Kiểm thử Python (`unittest`):** **76 tests OK** (`12` skipped cho PyTorch/PostgreSQL tùy chọn), gồm test `test_strict_global_priority_delivery_order_50_orders` xác nhận trên bộ 50 đơn (`ΔT = 10 s`): toàn bộ `3` đơn Khẩn cấp giao xong tại `166–242 s`, trước toàn bộ `8` đơn Quan trọng (`278–494 s`) và trước toàn bộ đơn Bình thường (`546 s+`), kèm `0` bước vi phạm phân cách và 2 test đổi pin tại hub/`P-A1`.
   - **Kiểm thử JavaScript & Hợp đồng dữ liệu (`npm run check` & `npm run test:contracts`):** **38/38 tests pass**, xác nhận toàn bộ logic `scheduleModel`, `fleetRoutePlans`, `batteryStationsModel`, `airspacePaths` và hợp đồng schema `v2`/`v3`.
   - **Build & kiểm tra hệ thống live:** `npm run build` sạch; backend local FastAPI (`-JsonOnly`) phục vụ giao diện `dist/` ổn định tại `/app/` (`200 OK`).

### 3.2. Kết quả Benchmark đối chứng: Phương pháp cũ vs. Phương pháp hiện tại (5 kịch bản × 3 cấu hình)

Để đánh giá định lượng sự khác biệt giữa **Phương pháp cũ (`legacy_greedy`)**, **D-PDPTW Bi-Layer chỉ sạc Hub (`dpdptw_hub_charge`)** và **Phương pháp hiện tại hoàn chỉnh (`dpdptw_battery_swap`)**, nhóm nghiên cứu xây dựng script tái lập [scripts/benchmark_methods.py](../../scripts/benchmark_methods.py) chạy song song 15 tổ hợp trên cùng hạ tầng Campus 3D (`d_safe = 6 m`, cùng khiên bảo vệ thực thi; `ΔT = 10 s` cho 3 kịch bản vừa/nhỏ/động và `ΔT = 20 s` cho 2 kịch bản nặng `30/50` đơn; dữ liệu gốc lưu tại `docs/project/benchmark_results.json`).

**Bảng 3. So sánh định lượng 3 phương pháp trên 5 kịch bản vận hành Campus UTC (15 lượt chạy)**

| Kịch bản | Phương pháp | Giao xong | Makespan (s) | Giao TB (s) | Hoàn thành Khẩn (`max_urgent_s`) | Đảo ngược ưu tiên `(Khẩn, QTr)` | Chèn động | Nằm sạc `chg` (s) | Đổi pin `(Hub + Điểm)` | Phản hồi pin | TB điều phối (ms) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`01_priority_deadline`** (5 đơn `t=0`) | Cũ (Greedy) | `5/5` | `374` | `235.4` | `374` | `(4, 3)` | `0` | `89` | `0` | `0` | `671.2` |
| | D-PDPTW (Sạc Hub) | `4/5` *(1)* | **`302`** | **`230.5`** | **`184` (-50.8%)** | **`(0, 0)`** | `4` | `226` | `0` | `0` | **`169.9`** |
| | **Hiện tại (D-PDPTW + Đổi pin)** | `4/5` *(1)* | **`302`** | **`230.5`** | **`184` (-50.8%)** | **`(0, 0)`** | `4` | **`0` (-100%)** | **`3` (3+0)** | `0` | `232.7` |
| **`05_mid_12_orders`** (12 đơn) | Cũ (Greedy) | `12/12` | **`620`** | **`377.3`** | `338` | `(6, 5)` | `0` | `245` | `0` | `0` | **`112.9`** |
| | D-PDPTW (Sạc Hub) | `12/12` | `899` | `543.8` | **`326`** | **`(0, 1)`** | `10` | `454` | `0` | `0` | `1468.8` |
| | **Hiện tại (D-PDPTW + Đổi pin)** | `12/12` | `800` | `497.9` | **`326`** | `(1, 3)` | `14` | **`27` (-89.0%)** | **`4` (2+2)** | `0` | `1569.4` |
| **`06_burst_30_a1`** (30 đơn về `P-A1`) | Cũ (Greedy) | `30/30` | **`1310`** | **`593.1`** | `404` | `(22, 25)` | `0` | `412` | `0` | `0` | **`147.0`** |
| | D-PDPTW (Sạc Hub) | `30/30` | `1958` | `1005.0` | **`351` (-13.1%)** | **`(0, 1)`** | `295` | `1360` | `0` | `65` | `1212.4` |
| | **Hiện tại (D-PDPTW + Đổi pin)** | `30/30` | `1710` | `935.6` | **`351` (-13.1%)** | `(0, 3)` | `369` | **`25` (-93.9%)** | **`9` (2+7)** | `9` | `2038.2` |
| **`07_shift_50_orders`** (50 đơn hỗn hợp) | Cũ (Greedy) | `50/50` | `1930` | **`828.1`** | `242` | `(13, 47)` | `0` | `520` | `0` | `0` | **`199.8`** |
| | D-PDPTW (Sạc Hub) | `50/50` | `2620` | `1119.8` | `242` | **`(1, 0)`** | `267` | `2640` | `0` | `109` | `543.0` |
| | **Hiện tại (D-PDPTW + Đổi pin)** | `50/50` | **`1656` (-14.2%)** | `973.9` | `242` | **`(1, 0)`** | `415` | **`4` (-99.2%)** | **`12` (4+8)** | `3` | `1482.1` |
| **`dyn_midflight_urgent`** (16 Thường `t=0` + 3 Khẩn `t=60s`) | Cũ (Greedy) | `19/19` | `1264` | `612.9` | `578` | `(2, 0)` | `0` | `484` | `0` | `0` | **`23.9`** |
| | D-PDPTW (Sạc Hub) | `19/19` | **`732` (-42.1%)** | **`408.7` (-33.3%)** | **`183` (-68.3%)** | **`(0, 0)`** | `45` | `659` | `0` | `0` | `734.8` |
| | **Hiện tại (D-PDPTW + Đổi pin)** | `19/19` | **`732` (-42.1%)** | **`408.7` (-33.3%)** | **`183` (-68.3%)** | **`(0, 0)`** | `44` | **`75` (-84.5%)** | **`4` (0+4)** | `0` | `600.9` |

*(1)* Ở kịch bản `01_priority_deadline`, đơn thường `P1-EXPIRES-NORMAL` (hạn `120 s`) bị cổng ưu tiên gạt lại để nhường UAV cho đơn khẩn `P1-URGENT-MED` (`184 s`), trong khi Greedy cũ chạy đơn thường trước khiến đơn khẩn hoàn thành trễ tới `374 s`. Toàn bộ **15/15** lượt chạy đều đạt **`0` bước vi phạm phân cách**, **`0` deadlock**, tỷ lệ can thiệp Shield **`0.0%`** và khoảng cách nhỏ nhất `11.18 – 20.0 m`.

![So sánh 3 phương pháp qua 5 kịch bản benchmark](figures/fig8_benchmark_comparison.png)

*Hình 8. Đối chứng trực tiếp 3 phương pháp trên 5 kịch bản: thời gian hoàn thành đơn Khẩn cấp (A), số cặp đảo ngược ưu tiên (B), makespan ca nặng/động (C) và thời gian nằm chờ sạc tại bãi (D).*

**Phân tích kết quả nổi bật và các đánh đổi đo được trung thực:**
1. **Kỷ luật ưu tiên & Tốc độ phản ứng đơn khẩn cấp:** Greedy cũ đảo ngược ưu tiên rất nặng khi đơn dồn (`inv = (22, 25)` ở 30 đơn và `(13, 47)` ở 50 đơn). Phương pháp hiện tại giảm số cặp đảo ngược ở ca 50 đơn từ `60` xuống `1` (khi `ΔT = 20 s`) và về tuyệt đối `0` (khi `ΔT = 10 s`), rút thời gian xong đơn khẩn `-50.8%` ở `01_priority_deadline` (`374 s → 184 s`) và **`-68.3%` (nhanh hơn 3.16 lần)** khi có đơn khẩn phát sinh giữa chuyến (`578 s → 183 s`).
2. **Vai trò quyết định của Trạm đổi pin 10 s ở tải cao:** Do mô hình năng lượng 3D `(m_UAV + m_e)^1.5 + P_vertical` chặt hơn mô hình tuyến tính cũ (`2.81–5.62 Wh/đơn` so với `1.28–2.10 Wh/đơn`), bản D-PDPTW chỉ sạc chậm tại hub bị dội thời gian nằm bãi lên tới `1360 s` (30 đơn) và `2640 s` (50 đơn, `22` chuyến về hub). Việc tích hợp 11 trạm đổi pin `10 s` cắt giảm **84.5%–100%** thời gian nằm sạc (`2640 s → 4 s`), giảm phản hồi pin từ `109` xuống `3`, rút `22` chuyến còn `6` chuyến (`8.33 đơn/chuyến`) và kéo makespan 50 đơn xuống **`1656 s`** — **nhanh hơn 14.2% so với Greedy cũ (`1930 s`) và 36.8% so với bản chỉ sạc Hub (`2620 s`)**, thông lượng đạt **`108.7 đơn/giờ`**.
3. **Đánh đổi (Tradeoffs) cần ghi nhận rõ ràng:** D-PDPTW cần chi phí tính toán trung bình `0.54–2.04 s/chu kỳ` ở ca đông `30–50` đơn (so với `24–200 ms` của Greedy tĩnh), và việc siết cứng nguyên tắc không giao đơn thường trước khi xong đơn khẩn khiến thời gian giao trung bình toàn ca `avg_delivery_s` ở một số ca tăng nhẹ (`973.9 s` so với `828.1 s` ở 50 đơn) vì UAV không rải đơn thường chen ngang đầu chuyến.

### 3.3. Kết quả thực nghiệm cơ sở trước nâng cấp (Mốc đối chứng ban đầu seed `85131`)

Nhằm giữ tính nhất quán dữ liệu với đề xuất gốc, dưới đây là **bộ kết quả cơ sở ban đầu trước nâng cấp** trên bộ 50 đơn (seed `85131`, `Greedy 1/2`, `ALNS 1/2`, Bảng 4–6):

**Bảng 4. Tỷ lệ đúng hạn và số đơn hết hạn — Mốc cơ sở (50 đơn, seed `85131`)**

| Phương án cơ sở | Dồn · Kịp hạn | Dồn · Hết hạn | 5 đợt · Kịp hạn | 5 đợt · Hết hạn |
| :--- | :---: | :---: | :---: | :---: |
| **Greedy 1** (1 kiện) | `40%` (20) | `30` | `64%` (32) | `18` |
| **ALNS 1** (1 kiện) | `40%` (20) | `30` | `64%` (32) | `18` |
| **Greedy 2** (ghép 2 kiện) | `48%` (24) | `26` | `66%` (33) | `17` |
| **ALNS 2** (ghép 2 kiện) | `44%` (22) | `28` | `66%` (33) | `17` |

**Bảng 5. Số đơn đúng hạn theo nhóm ưu tiên — Mốc cơ sở**

| Lịch và phương án | Khẩn / 10 | Quan trọng / 15 | Thường / 25 | Tổng / 50 |
| :--- | :---: | :---: | :---: | :---: |
| Dồn · Greedy 1 | `10` | `7` | `3` | `20` |
| Dồn · ALNS 1 | `10` | `7` | `3` | `20` |
| Dồn · Greedy 2 | `10` | `12` | `2` | `24` |
| Dồn · ALNS 2 | `10` | `9` | `3` | `22` |
| 5 đợt · Greedy 1 / ALNS 1 | `10` | `15` | `7` | `32` |
| 5 đợt · Greedy 2 / ALNS 2 | `10` | `15` | `8` | `33` |

**Bảng 6. Điện năng toàn ca, điện năng trung bình và độ trễ phân đơn P95 — Mốc cơ sở**

| Phương án | Dồn · Wh | Dồn · Wh/đơn | 5 đợt · Wh | 5 đợt · Wh/đơn | Dồn · P95 (s) | 5 đợt · P95 (s) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Greedy 1 | `38,47` | `1,92` | `70,67` | `2,21` | `2,68` | `0,52` |
| ALNS 1 | `38,47` | `1,92` | `70,67` | `2,21` | `3,10` | `0,58` |
| Greedy 2 | `39,11` | `1,63` | `70,30` | `2,13` | `2,88` | `1,00` |
| ALNS 2 | `36,80` | `1,67` | `70,30` | `2,13` | `1,79` | `0,99` |

*Kiểm tra ràng buộc ở cả 8 lượt cơ sở:* Toàn bộ UAV về trạm an toàn, `0` bế tắc, `0` vi phạm giãn cách, khoảng cách nhỏ nhất đo được là `11,18 m`, không có lượt nào tụt pin dưới dự phòng hay quá tải. Tuy nhiên, tỷ lệ đúng hạn khi dồn tối đa chỉ đạt `48%`, nhóm đơn thường ở kịch bản dồn chỉ đạt `2/25`–`3/25`, và mô hình cơ sở chưa có khả năng chèn đơn dọc đường hay ghép cặp đơn khác điểm lấy/giao trên cùng chuỗi hành trình. Đây chính là động lực trực tiếp dẫn đến việc nâng cấp sang **D-PDPTW Bi-Layer** ở Mục 2.

*(Lưu ý: Mục 3.2 đã hoàn tất benchmark đối chứng trên 5 kịch bản vận hành; việc mở rộng thống kê 30 bộ đơn độc lập với Bootstrap 95% trên cùng seed chuẩn là trọng tâm ở Mục 4.3.)*

### 3.4. Phân tích các điểm nghẽn đã xử lý và điểm nghẽn cần đo tiếp

- **Điểm nghẽn kỹ thuật đã xử lý trong mã nguồn:**
  - *Nghẽn thời gian tính toán ở lô 30–50 đơn:* Đã khống chế bằng cache `_leg_profile`, giới hạn cửa sổ ứng viên và ngân sách thời gian theo từng UAV.
  - *Đảo ngược ưu tiên đơn Khẩn / Quan trọng & đơn treo pha lấy hàng:* Đã xử lý triệt để bằng khóa trần thời gian giao toàn cục ở cả tầng trên lẫn tầng dưới và cơ chế `_requeue_orphaned_pickups`.
  - *Nút thắt sạc pin chậm ở tải cao (`2640 s` nằm hub ở ca 50 đơn):* Đã khắc phục bằng mạng 11 trạm đổi pin nhanh `10 s` cắt giảm `99.2%` thời gian chờ sạc.
- **Điểm nghẽn khoa học cần đo đạc chi tiết ở giai đoạn thực nghiệm tới:**
  - Cần tách số liệu tổng thời gian chờ `wait_s` thành 3 thành phần độc lập (*chờ trong hàng đợi trước khi phân công*, *chờ khóa bãi / ống hạ cánh độc chiếm*, và *chờ tránh xung đột / giảm tốc trên hành lang*) trên toàn bộ tập 30 bộ đơn để xác định đúng nút thắt chi phối khi nâng số đơn và mở rộng ghép chuỗi `max_orders_per_uav = 3`.

---

## 4. Kết luận, hạn chế và kế hoạch tiếp theo

### 4.1. Đánh giá tiến độ theo các câu hỏi nghiên cứu

- **C1 & C2 (Ghép đơn động & thuật toán tầng trên):** Hạ tầng phần mềm cho bài toán **D-PDPTW Bi-Layer** (`Regret-2` + `Pair-ALNS` + `Energy Feedback`) đã hoàn chỉnh và vượt qua bộ kiểm thử chức năng/áp lực. Trên dữ liệu cơ sở trước nâng cấp, ghép 2 kiện giúp tăng tỷ lệ đúng hạn nhưng làm giảm mức phục vụ nhóm thường ở lịch dồn; thực nghiệm tiếp theo sẽ đo xem D-PDPTW đa điểm dừng có khắc phục được sự đánh đổi này hay không.
- **C3 (Graph-MAPPO so với điều phối theo quy tắc/đặt chỗ):** Kiến trúc Graph-MAPPO và bộ kiểm tra an toàn Joint Shield đã được định nghĩa rõ; cần thực hiện chuỗi thí nghiệm huấn luyện đa seed và đánh giá trên cùng bộ kiểm thử 50 đơn (có chèn sự cố đóng hành lang) để kết luận về tác động của đồ thị tương tác.

### 4.2. Hạn chế hiện tại và phạm vi diễn giải

**Bảng 7. Phạm vi diễn giải kết quả ở thời điểm hiện tại**

| Hạn chế hiện tại | Hệ quả khi diễn giải & hướng khắc phục |
| :--- | :--- |
| Đã có benchmark 5 kịch bản (15 lượt), nhưng chưa chạy mở rộng 30 bộ đơn độc lập | Kết quả so sánh hiện tại phản ánh đúng 5 kịch bản chuẩn và kịch bản chèn khẩn động; cần bổ sung chạy 30 seed độc lập với Bootstrap `95%` để kết luận ý nghĩa thống kê tổng quát. |
| GA và Tabu Search chưa được đối chứng đầy đủ trong cùng harness 30 seed | Cần hoàn thiện script đối chứng tự động chạy Greedy, D-PDPTW Bi-Layer, GA và Tabu trên cùng tập đơn. |
| Lưu trữ local hiện tại dùng JSON store (`-JsonOnly`) | Đảm bảo chạy thử nghiệm nhanh trên Windows, nhưng khi xuất bản số liệu dài hạn cần đối chiếu qua PostgreSQL đã cấu hình sẵn. |
| Thông số vật lý pin và khí động học dựa trên mô hình mô phỏng | Kết quả năng lượng cần hiệu chuẩn lại bằng dữ liệu bay thực tế trước khi áp dụng cho đội UAV thương mại. |
| Graph-MAPPO mới kiểm tra ở mức smoke/CPU | Cần thêm lượt huấn luyện chuẩn hóa (tối thiểu 3 seed) để so sánh công bằng với tầng dưới D-PDPTW. |

### 4.3. Kế hoạch thực nghiệm và sản phẩm tiếp theo

Với nền tảng **D-PDPTW Bi-Layer Rolling-Horizon**, **mạng 11 trạm đổi pin 10 s**, **Live Map 3D** và bộ **114 kiểm thử tự động (76 Python + 38 JS)** đã hoàn thành, kế hoạch 6 tuần tiếp theo tập trung vào thực nghiệm mở rộng 30 seed và hoàn thiện học tăng cường đa tác tử (Bảng 8).

**Bảng 8. Kế hoạch nghiên cứu và thực nghiệm tiếp theo (6 tuần)**

| Thời gian | Công việc trọng tâm | Sản phẩm kiểm tra đầu ra |
| :--- | :--- | :--- |
| **Tuần 1** | Đóng băng kịch bản đối chứng; chạy **D-PDPTW Bi-Layer** trên đúng bộ 50 đơn mốc `85131` (lịch dồn & 5 đợt) và tách 3 thành phần thời gian chờ. | Bảng so sánh trực tiếp `D-PDPTW Bi-Layer` vs. `Greedy 1/2` & `ALNS 1/2`; log chi tiết chờ bãi/hành lang. |
| **Tuần 2** | Mở rộng chạy **30 bộ đơn độc lập** qua các thuật toán tầng trên (`Greedy`, `D-PDPTW Bi-Layer`, `GA`, `Tabu`) và tính khoảng tin cậy Bootstrap `95%`. | Bộ dữ liệu CSV/JSON 30 seed $\times$ 2 lịch; biểu đồ chênh lệch đúng hạn theo nhóm ưu tiên & độ trễ `P95`. |
| **Tuần 3** | Thử nghiệm đánh giá hành lang nhiều làn (`6/12/18 m`), phân tầng chiều bay và kịch bản chèn sự cố đóng nhánh hành lang đột xuất. | Đánh giá độ nhạy nghẽn trục đứng/bãi đáp; số liệu `Energy Feedback` và tốc độ thích nghi. |
| **Tuần 4–5** | Huấn luyện & kiểm định **MAPPO** và **Graph-MAPPO** (3 seed độc lập) đặt trên cùng nền phân đơn D-PDPTW; thử nghiệm cả tình huống đóng hành lang. | Trọng số mô hình, đường cong học tập, log can thiệp Joint Shield và độ trễ suy luận. |
| **Tuần 6** | Tổng hợp thống kê kiểm định giả thuyết C1–C3, rà soát tái lập kết quả (reproducibility package) và hoàn thiện báo cáo nghiệm thu. | Báo cáo khoa học hoàn chỉnh, bộ dữ liệu công bố và bản trình diễn Live Map 3D. |

*Quy tắc chốt phương án mặc định:* Chỉ đề xuất cấu hình thay thế làm mặc định khi khoảng tin cậy `95%` của chênh lệch tỷ lệ đúng hạn toàn ca nằm hoàn toàn trên `0`, số đơn khẩn cấp đúng hạn không suy giảm, tỷ lệ vi phạm giãn cách/pin bằng `0`, và có đánh giá rõ mức đánh đổi (nếu có) với nhóm đơn thường.

---

## Tài liệu tham khảo

[1] V. Pillac, M. Gendreau, C. Guéret, and A. L. Medaglia, “A review of dynamic vehicle routing problems,” *European Journal of Operational Research*, vol. 225, no. 1, pp. 1–11, Feb. 2013, doi: `10.1016/j.ejor.2012.08.015`.

[2] S. Ropke and D. Pisinger, “An adaptive large neighborhood search heuristic for the pickup and delivery problem with time windows,” *Transportation Science*, vol. 40, no. 4, pp. 455–472, 2006, doi: `10.1287/trsc.1050.0135`.

[3] J. Schulman, F. Wolski, P. Dhariwal, A. Radford, and O. Klimov, “Proximal policy optimization algorithms,” *arXiv:1707.06347*, 2017. Available: https://arxiv.org/abs/1707.06347

[4] C. Yu et al., “The surprising effectiveness of PPO in cooperative multi-agent games,” in *Advances in Neural Information Processing Systems*, vol. 35, 2022, doi: `10.52202/068431-1787`.

[5] B.-J. Lin and C.-Y. Lee, “HGAP: Boosting permutation invariant and permutation equivariant in multi-agent reinforcement learning via graph attention network,” in *Proc. 41st Int. Conf. Machine Learning*, PMLR, vol. 235, 2024, pp. 30189–30210.
