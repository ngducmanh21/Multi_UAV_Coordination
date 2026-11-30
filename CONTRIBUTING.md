# Quy ước phát triển

- Python snake_case, JS camelCase; tên trường telemetry dùng snake_case nhất quán.
- Giá trị vật lý có đơn vị trong tên (`_m`, `_s`, `_mps`); trục ENU ở ranh giới module.
- Core không import viewer hoặc SDK thiết bị. Thay đổi schema cần tăng phiên bản và ghi migration.
- Không commit point cloud, TIFF, BIM lớn, node_modules, token hay kết quả thí nghiệm; dùng `data/raw/` và `runs/`.
- Không sửa dữ liệu khảo sát gốc. Giữ metadata nguồn, CRS, datum, đơn vị, phép biến đổi và checksum khi bổ sung importer.
- Test thuật toán phải có tình huống thất bại và xung đột giữa các mẫu; tránh chỉ test happy path.
- Trước PR: `python3 -m unittest discover -s tests`, chạy scenario ID mới, mở viewer và kiểm tra phát/dừng, console, tọa độ.
- Tách commit theo tính năng; không ghi là “an toàn bay thật” từ kiểm thử mô phỏng.
