# Quy tắc project

## Dữ liệu và mô phỏng

- Giữ telemetry chuẩn bảy cột: `run_id`, `uav_id`, `time_s`, `x`, `y`, `z`,
  `status`; dùng đúng tên và đơn vị trong schema hiện hành.
- Thống nhất ID và thời gian giữa telemetry, orders, assignments, trips,
  plan versions, state frames và policy decisions.
- Thay đổi không tương thích cần version/schema migration và kiểm tra
  replay cũ. Không đổi ý nghĩa field cũ một cách âm thầm.
- Ca điều phối chỉ lấy kiện tại điểm hẹn và sạc khi UAV đỗ đúng ô tại hub.
  Kiện và UAV giữ vị trí liên tục, mỗi kiện chỉ thuộc một UAV tại một thời điểm.
  Kiểm tra tải, pin, deadline, quay về và sự hiện diện của UAV đã đỗ.
- Giữ cùng engine và cơ chế mask/shield khi train và inference. Lưu cả
  proposed action, executed action và lý do can thiệp.
- Đánh giá khoảng cách giữa các mẫu, không chỉ ở timestamp được xuất.
  Không diễn giải kết quả mô phỏng thành chứng nhận an toàn bay thật.
- Giữ rõ completed, failed, truncated, interrupted và số đơn chưa phục vụ.
  Không loại phiên thất bại khỏi báo cáo để làm đẹp kết quả.

## Thuật toán và thực nghiệm

- Heuristic/Greedy là baseline; ALNS là lựa chọn nâng cao. MAPPO và
  Graph-MAPPO phải nạp checkpoint thật khi được chọn.
- Không gắn nhãn heuristic hoặc dữ liệu dựng sẵn thành kết quả model học.
- Tách seed train/validation/test; so sánh trên cùng engine và điều kiện.
- Lưu config, seed, phiên bản observation, source/checkpoint hash, ngân sách
  training và metrics. Báo riêng kết quả CPU pilot và training GPU thật.
- Chưa có bằng chứng thì không khẳng định hội tụ hoặc tốt hơn baseline.
- Thay observation/model phải kiểm tra tương thích checkpoint; không âm thầm
  nạp model sai kiến trúc hoặc ghi đè checkpoint đã công bố.

## Backend và lưu trữ

- Giữ auth và kiểm tra origin cho API/WebSocket; không đưa token vào frontend,
  URL, log công khai, Git hoặc tài liệu bàn giao.
- Một backend chủ động quản lý phiên theo cơ chế single-owner hiện hành.
  Persist nhất quán, chống snapshot cũ ghi đè trạng thái mới.
- Khôi phục về trạng thái tạm dừng; không tự chạy tiếp sau restart.
- Migration đã áp dụng không sửa nội dung; thay đổi tiếp bằng migration mới.
- Test PostgreSQL dùng DB test riêng. Backup/restore thử trên DB rỗng riêng;
  không dùng database đang phục vụ để làm dữ liệu thử có tính phá hủy.
- Không commit `.env`, token, mật khẩu, database cluster, `.venv`,
  `node_modules` hoặc artifacts lớn. Checkpoint nhỏ trong `models/` và kết quả
  nghiệm thu đã chọn trong `docs/online/` là ngoại lệ có chủ đích hiện hành.
  Model GLB/preview phục vụ trang Campus trong `web/assets/campus/` cũng là
  tài sản phát hành có chủ đích; FBX/Blender nguồn vẫn chỉ lưu local.

## Frontend và UX

- Ghi rõ nguồn: demo, replay hay live simulation. Vercel tĩnh không được
  báo backend live nếu chưa kết nối được backend thật.
- Replay chỉ hiển thị trạng thái/sự kiện tới thời điểm đang tua. KPI tổng kết
  toàn run phải có nhãn riêng, tránh lẫn với KPI tại thời điểm hiện tại.
- Luồng System ưu tiên: chọn UAV → tua thời gian → kiểm tra sự kiện.
  Dùng tiết lộ chi tiết khi cần; tránh panel phải quá lớn và trang quá dài.
- Kiểm tra desktop và mobile, overflow, bảng, loading/empty/error,
  reconnect, console và thao tác thực tế. Responsive đạt không có nghĩa
  là đã kiểm chứng usability với người dùng mới.
- Nội dung từ replay/API phải được validate và escape khi đưa vào HTML.

## Kiểm thử và phát hành

Chọn kiểm tra phù hợp với phần thay đổi, theo `.github/workflows/ci.yml`:

```text
python -m unittest discover -s tests
node scripts/checks/javascript.mjs
node --test scripts/checks/system.test.mjs scripts/checks/contracts.test.mjs
node scripts/build.mjs
git diff --check
```

- Dùng môi trường Python có dependencies online để không bỏ sót các test
  optional. Test DB cần `UAV_TEST_DATABASE_URL` trỏ DB test, không in secret.
- Sửa engine/training phải kiểm tra failure cases và tương thích dữ liệu;
  sửa UI phải kiểm tra luồng có liên quan; sửa Docker phải kiểm tra build/run.
- Thay tài liệu thuần túy chỉ cần kiểm tra nội dung, link và diff; không
  chạy training hoặc redeploy website không liên quan.
- Repo đích: `https://github.com/ngducmanh21/Multi_UAV_Coordination`.
  Người dùng đã chọn push trực tiếp `main` cho project này. Khi yêu cầu
  cập nhật repo cho phép, commit rõ nội dung và push bình thường; không force
  push, bỏ branch protection hoặc ghi đè lịch sử để thực hiện lựa chọn đó.
- Production frontend: `https://uav-delivery-utc.vercel.app`.
  Không tự tạo dịch vụ trả phí hay public backend/database. Phạm vi hiện tại
  là local + gói triển khai cho đến khi người dùng đổi yêu cầu.
