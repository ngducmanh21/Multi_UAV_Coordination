# Scripts phát triển

`checks/javascript.mjs`: quét đệ quy web/, kiểm tra cú pháp từng file JavaScript bằng Node; trả exit code khác 0 nếu gặp lỗi. Gọi qua `npm run check` tại repo root.

Scripts không chứa nghiệp vụ mô phỏng. Đặt thuật toán tại core, không tạo pipeline riêng trong shell làm lệch cách chạy chính. CI gọi cùng lệnh với developer.
