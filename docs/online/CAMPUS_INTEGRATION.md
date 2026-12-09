# Tích hợp Campus với core

## Graph dùng chung

[Campus 3D](../../web/campus.html), Live Map và Simulation Lab dùng chung hệ trục, bãi mặt đất, ba mô hình GLB và mạng hành lang. [`airspace.json`](../../web/assets/campus/airspace.json) định nghĩa phần mở rộng, vùng cấm và bãi. [`collision-source.json`](../../web/assets/campus/collision-source.json) chứa hộp bao từ mô hình gốc. [`scripts/export-campus-core.mjs`](../../scripts/export-campus-core.mjs) xuất graph từ cùng module tìm tuyến của trang Campus. Build frontend tái tạo graph.

Graph xuất sẵn có 2.045 nút, 3.991 cạnh và 23 bãi mặt đất. [Core Python](../../core/online/campus.py) kiểm tra lại mỗi cạnh với vật cản và vùng cấm. Hash bao gồm bố trí, mạng đường và ba GLB để kiểm tra tính tương thích giữa phiên và assets.

## Hai cách dùng graph trong backend

| | Ca vận hành | Simulation Lab |
| --- | --- | --- |
| Cấu hình | Một hub `P-HUB`, bốn UAV và ô sạc H1–H4 với các trục đứng đã kiểm tra. Tổng cộng 2.049 nút và 3.995 cạnh. | Graph gốc, bãi home riêng và kịch bản sinh đơn để đối chứng. |
| Luồng kiện | Đơn do người vận hành nhập. Lấy ở điểm hẹn, giao ở bãi khác và về sạc khi rảnh. | Đơn lấy từ bãi home. Có thể phát sinh đơn và sự cố để so phương án. |
| Thuật toán | Greedy phân đơn, đặt chỗ và điều khiển mô phỏng. | Heuristic hoặc Graph-MAPPO Campus. Graph có tối đa 6 cạnh kề, policy có 66 đặc trưng và 7 hành động gồm WAIT. Checkpoint grid có layout riêng. |

Trong cả hai chế độ, UAV mô phỏng chỉ đi trên cạnh hợp lệ và hạ theo trục tiếp cận bãi. Tốc độ cấu hình 3 m/s, khoảng cách tối thiểu 6 m và tải tối đa 3 kg. Bộ đặt chỗ kiểm tra tuyến và thời gian sử dụng. Nếu chưa có kế hoạch đạt điều kiện trong ngân sách tìm kiếm, chuyến được hoãn hoặc ca được giữ khi mất tuyến.

Mở [Live Map local](http://127.0.0.1:8000/app/) để chạy ca vận hành hoặc [Simulation Lab](http://127.0.0.1:8000/app/simulation.html) để tạo phiên nghiên cứu. Khi đổi graph hoặc tài sản hình học, tạo phiên mới. Giữ bộ tài sản đúng phiên bản nếu cần mở replay cũ. [Hướng dẫn chạy ca](../../HOW_TO_RUN.md) · [Checkpoint Campus](CAMPUS_LEARNING.md)

## Tạo lại và kiểm tra

```sh
node scripts/export-campus-core.mjs
python scripts/run-campus-core.py
python -m unittest tests.test_campus_core tests.test_online_api
node --test scripts/checks/campus.test.mjs
npm run build
```

Xem [thiết kế không phận và kiểm tra hình học](../data/CAMPUS_AIRSPACE.md) để tái tạo dữ liệu nguồn hoặc các trục bãi đỗ.
