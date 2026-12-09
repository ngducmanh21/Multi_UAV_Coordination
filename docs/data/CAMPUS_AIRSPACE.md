# Campus mở rộng và hành lang giao hàng

Trang `/campus.html` giữ model trường từ Drive, bổ sung một lớp thiết kế mô phỏng riêng.
Không gán các công trình mới hoặc vùng cấm bay thành dữ liệu thực địa.

## Không gian và công trình

- Phạm vi thiết kế: 600 × 530 m mô phỏng, cao độ 0–135 m.
- 23 khối chức năng: 12 nhóm geometry nguồn và 11 khu mở rộng.
- Khu mới gồm trung tâm điều phối, trung tâm y tế, các tòa B/C, khu nghiên cứu,
  kho vận, ký túc xá, thư viện, nhà thi đấu, xưởng và trạm năng lượng.
- 78 vật cản bổ sung: 72 cây, 2 cột, 2 cần cẩu, 2 bồn kỹ thuật.
- 400 hộp bao geometry nguồn được trích từ Blender; 3 vùng cấm bay giả lập.
- 23 bãi đỗ cố định dưới đất, gồm một trung tâm điều phối.

Chiều cao H là `max.z - min.z`; cao độ mái Z là `max.z` so với gốc model.
Ví dụ A1 H=18.7 m, A8 H=42.0 m, Giảng đường H=81.1 m / mái Z=83.6 m.
Các khối mới từ 10 đến 72 m. Nhãn và danh mục cho biết nguồn, H và Z.
Một đơn vị model được dùng như một mét mô phỏng, chưa đối chiếu khảo sát.

## Mạng hành lang và bãi

- Graph Campus dùng chung có 2.045 nút, 3.991 cạnh hai chiều và ba tầng
  35/65/105 m. Ca vận hành bổ sung bốn ô sạc H1–H4 và bốn cạnh đứng.
  [Tích hợp Campus với core](../online/CAMPUS_INTEGRATION.md)
- Hành lang rộng 6 m. Đường tâm được kiểm tra liên tục với hộp bao mở
  rộng 6 m, gồm nửa bề rộng 3 m và đệm 3 m. Hộp khu mở rộng bao cả thiết bị
  trên mái. Lưới ngang cách 20 m. Điểm đổi tầng và trục tiếp cận bãi đi
  theo phương đứng.
- Bãi giao ở mặt đất, kể cả điểm của tòa cao. Mỗi bãi 8 × 8 m có mã P
  và `building_id`. Mặt bãi được đặt cao hơn nền tối đa 0,12 m sau khi
  raycast ở tâm và tám điểm quanh chân bãi. Tâm UAV khi đậu nằm cao hơn
  mặt bãi 0,55 m. Ngoại lệ tiếp xúc nền chỉ áp dụng đúng trục bãi, giữ
  đầy đủ ràng buộc với công trình, vật cản và vùng cấm.

## Xem tuyến minh họa

Trên trang **Không phận 3D**, chọn điểm lấy/giao rồi dùng **Theo tuyến**.
Ví dụ Trung tâm y tế → Tòa A/A1. Trang này định tuyến minh họa bằng Dijkstra
theo thời gian, với tốc độ quy ước 8 m/s theo phương ngang và 3 m/s theo
phương đứng. Mở **Các chặng & cao độ** để kiểm tra đường đi và thử đóng đoạn.
Trong **Khu vực**, chọn tòa rồi nhấn **Xem bãi đỗ** để xem vị trí hạ cánh.
Dùng **Không phận** để đổi lớp hiển thị hoặc xuất mạng và tuyến đã chọn.
Việc ẩn lớp vùng cấm chỉ đổi hiển thị.

Để xem đặt chỗ giữa nhiều UAV, tải, pin và đổi tuyến của một ca, dùng
[Live Map và System](../../HOW_TO_RUN.md).

## Dữ liệu và tái tạo

- `web/assets/campus/utc-campus.glb`: model nguồn không đổi.
- `extension.glb`: geometry khu mở rộng, cửa sổ, thiết bị mái, đường và cây.
- `collision-source.json`: hash model nguồn, nhóm công trình và hộp bao.
- `airspace.json`: công trình, vật cản, vùng cấm, điểm giao, tầng và lưới.
- `web/app/campus-network.js`: sinh cạnh khả dụng, tìm đường, nội suy thời gian.

Chạy từ thư mục repo, cần model Blender đã chuẩn bị theo [hướng dẫn nguồn GLB](CAMPUS_3D.md).

```powershell
blender --background --disable-autoexec --python-exit-code 1 --python scripts/extract-campus-collision.py
python scripts/build-campus-airspace.py
blender --background --disable-autoexec --python-exit-code 1 --python scripts/build-campus-extension.py
blender --background --disable-autoexec --python-exit-code 1 --python scripts/build-campus-stands.py
node scripts/check-campus-network.mjs
node --test scripts/checks/campus.test.mjs
node scripts/build.mjs
```

Blender mở rộng lưu riêng tại `runs/utc-campus-extension.blend`.
Kiểm tra tự động gồm tránh hộp bao/vùng cấm, cả 506 cặp điểm có hướng
đều có tuyến, tuyến tới tòa cao đổi tầng, đóng đoạn tính lại hoặc mất kết nối,
nội suy đến đúng điểm cuối. Kiểm tra trình duyệt 390×844 không tràn ngang.

## Kiểm tra hình học theo phiên bản

### v2 — Đồng nhất hình học và tọa độ

Bản đầu để Cesium dùng Z-forward mặc định: ngoài đổi Y-up sang Z-up còn
xoay model 90° so với tọa độ Blender dùng cho planner. Đã đặt explicit
`upAxis=Y, forwardAxis=X` cho cả hai model. Test dùng chính ma trận correction
của Cesium để đối chiếu mọi góc hộp và pad, tái hiện sai lệch của bản cũ.

Bộ trích vật cản giữ cả mái/tấm mỏng trên cao (trước đây bỏ mesh dày dưới 2 m),
bao nguyên khối công trình nguồn, thêm mái hiên vào bao khu mở rộng.
Lưới ngang 20 m; đổi tầng theo trục đứng, mỗi pad có một trục tiếp cận riêng.
Không nối chéo từ tầng hành lang xuống mái. Ống hành lang là cylinder thẳng
trong hệ local, không dùng extrusion theo mặt cầu. UAV là GLB kích thước thật
khoảng 2.9 m, có depth test, không dùng icon luôn nổi xuyên công trình.
Nút Theo UAV đưa camera lên góc quan sát gần phía trên hành trình.

Kiểm tra độc lập import chính hai GLB phát hành, dựng BVH 1.001.310 tam giác:
3.959 cạnh × 27 tia ở tâm và offset ±3 m = 106.893 tia, không giao cắt.
Đây là kiểm tra lấy mẫu bổ sung, không thay thế kiểm tra thể tích hộp bao
hoặc chứng nhận an toàn. Xem [báo cáo kiểm tra hình học](campus-geometry-audit.json).
Tái tạo: `node scripts/check-campus-network.mjs --export`, sau đó Blender
`--background --disable-autoexec --python-exit-code 1 --python scripts/audit-campus-geometry.py`.

### v3 — Bãi đỗ dưới đất

Chạy `build-campus-airspace.py` rồi Blender `--python scripts/build-campus-stands.py`
để đo nền và xuất `stands.glb`. Luôn chạy bước đo nền sau khi sinh layout.
Tab Khu vực → chọn tòa → Xem bãi đỗ; tên điểm lấy/giao gồm mã P.
Bản v3 có 23 bãi, toàn bộ 506 cặp giao nhận có tuyến; kiểm tra chặng cuối
thẳng đứng, đúng XY bãi và đúng cao độ thân khi đậu. BVH của cả ba GLB:
1.010.532 tam giác, 107.505 tia, 0 giao cắt. Với trục hạ cánh dùng chín tia
lệch ngang, không dùng offset âm theo Z xuyên nền có chủ đích. Các đoạn
bay còn lại kiểm tra 27 tia như v2. Báo cáo JSON đã cập nhật cho v3.
Số liệu v2 ở mục lịch sử phía trên không phải báo cáo v3.
