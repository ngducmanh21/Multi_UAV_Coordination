# Mô hình campus UTC từ Drive

Trang xem: `/campus.html`, liên kết **Không phận 3D** từ Live Map.
Mô hình này độc lập với campus dựng bằng khối hộp và đường bay demo cũ.
Lớp mở rộng và hành lang giả lập được bổ sung theo yêu cầu người dùng; xem
[CAMPUS_AIRSPACE.md](CAMPUS_AIRSPACE.md). Model nguồn được giữ nguyên.

## Nguồn và lựa chọn

- Thư mục người dùng cung cấp: https://drive.google.com/drive/folders/1xJph2xHDUJO5Qc9vcLNDp8UHSo_8nrJv
- Nguồn chuyển đổi: `unity_blender_model/utc3_6_7.fbx` (28,653,452 bytes),
  https://drive.google.com/file/d/1qj6i76pP8vpnU3hamC1jUIHLgkKir3W_/view
- Đã kiểm tra `utc/utc3.blend`: file tham chiếu 13 thư viện `.blend` bên ngoài
  và texture theo đường dẫn tương đối không có sẵn khi mở độc lập. Không dùng
  bản thiếu thư viện này để xuất campus.
- FBX đã chứa hình học các khối liên kết và texture nhúng. Tên địa điểm được
  lấy từ tên thư viện trong mesh nguồn (`a1`, `a4`, `gate`, `hoi_truong`...),
  không đoán tên cho những mesh chỉ có tên chung như Cube/Plane.

## Pipeline tái tạo

Bản gốc được giữ nguyên trong `data/raw/utc-campus/` (Git bỏ qua).
Script đọc FBX, giữ transform world của các mesh, dịch toàn khu về tâm XY và
đáy Z=0, gộp ảnh giống hệt theo SHA-256 + color space, xuất GLB nén Draco.
Không decimate, di chuyển riêng từng tòa nhà hoặc dựng thêm khối giả.

```powershell
blender --background --disable-autoexec --python-exit-code 1 --python scripts/build-campus.py -- data/raw/utc-campus/utc3_6_7.fbx
Copy-Item web/assets/campus/utc-campus.glb runs/utc-campus-unoptimized.glb
pnpm dlx @gltf-transform/cli@4.5.1 optimize runs/utc-campus-unoptimized.glb web/assets/campus/utc-campus.glb --compress draco --simplify false --instance false --texture-compress auto --texture-size 2048
node scripts/finalize-campus.mjs
node scripts/build.mjs
node scripts/serve.mjs
```

Mở `/dist/campus.html` khi dùng server repo. Với Vercel, dùng `/campus.html`.
Đã dùng Blender 4.5.3 LTS bản chính thức, kiểm tra checksum của bản tải trước
khi chạy. `--disable-autoexec` ngăn tự chạy script nhúng trong file nguồn.

Outputs:

- `web/assets/campus/utc-campus.glb`: model web tự chứa geometry và texture.
- `web/assets/campus/metadata.json`: hash nguồn/output, bounds, offset dịch,
  số mesh/texture, tâm địa điểm và provenance.
- `web/assets/campus/preview.png`: ảnh render từ cùng model.
- `runs/utc-campus-ready.blend`: bản Blender độc lập, chỉnh sửa tiếp được,
  không ghi đè file gốc và không commit binary nguồn lớn vào Git.

## Giới hạn

Giữ hệ tọa độ local của model, chưa có CRS, datum, mốc khống chế hoặc phép
đối chiếu kích thước khảo sát. Anchor của Cesium chỉ phục vụ render, không
phải tọa độ địa lý của trường. Góc nhìn từ trên cao cũng không khẳng định
hướng Bắc thực địa. Core dùng hộp bao trích từ mô hình để kiểm tra tuyến.
Xem [tích hợp Campus](../online/CAMPUS_INTEGRATION.md) để biết cách xuất graph.

GLB thể hiện vật liệu PBR được chuyển từ FBX; không cam kết shader phức tạp
của Blender giống từng pixel. Model/texture là dữ liệu được người dùng cung
cấp; không gán thêm giấy phép tài sản cho chúng.

Bản web gộp material/mesh tương đương và giới hạn texture 2048 px bằng glTF Transform 4.5.1. Không simplify geometry; nén Draco có lượng tử hóa tọa độ, không phải bản lưu trữ chính xác tuyệt đối. Bản Blender giữ các đối tượng để chỉnh sửa riêng. `finalize-campus.mjs` kiểm tra GLB tự chứa và ghi lại hash/thống kê sau tối ưu.
