# Dữ liệu cục bộ

`raw/` chứa nguồn khảo sát nguyên gốc: LAS, LAZ, TIFF, IFC. Git chỉ giữ `.gitkeep`, không giữ dữ liệu trong raw. Không chỉnh sửa nguồn trực tiếp.

Khi triển khai importer, mỗi bộ dữ liệu cần metadata về nguồn, quyền sử dụng, checksum, đơn vị, CRS ngang, datum cao độ và các phép biến đổi. Chỉ tạo processed/cache khi pipeline thật cần; chưa có importer trong bộ khung này.

Dữ liệu giả lập nhỏ phục vụ test thuộc scenarios/examples; kết quả mô phỏng thuộc runs. Kiểm tra git status trước khi commit vì dữ liệu đặt ngoài raw không tự được ignore.
