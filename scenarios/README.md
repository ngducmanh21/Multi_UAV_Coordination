# Scenarios

`examples/small-campus.json` là fixture nhỏ được chia sẻ trong Git: 2 UAV, 4 vật cản, mạng hành lang giao nhau. Không phải bản đồ UTC thật.

Tạo ví dụ mới trong `examples/` với tên riêng, kiểm tra bằng schema ở `../schemas/scenario/` và validator Python. Chạy từ root:

```bash
python3 -m core --scenario scenarios/examples/small-campus.json --run-id scenario-check-001
```

Các nhóm stress/benchmark chỉ tạo khi có kịch bản thực tế cần thử; không tạo thư mục rỗng để giả định đã có tính năng. Không lưu LAS/LAZ/TIFF tại đây.
