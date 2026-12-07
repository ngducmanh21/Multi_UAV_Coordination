# Trạng thái bàn giao

Cập nhật: 2026-12-07. Đây là ghi nhận có thời điểm, không phải health check live.

## Mốc code đã kiểm tra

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

- Engine hiện hành `corridor-3`: chung tick-based feasibility cho Greedy/ALNS,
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
