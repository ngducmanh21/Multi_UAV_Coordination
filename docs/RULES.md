# Quy tắc điều phối v0.1

1. Tọa độ ENU mét: x Đông, y Bắc, z lên; không trộn kinh/vĩ độ với mét.
2. UAV bay theo cạnh graph; Dijkstra tối thiểu tổng chiều dài. Cạnh chạm hộp vật cản đã nới `obstacle_clearance_m` bị loại. Đây là đệm hộp bảo thủ theo từng trục.
3. Khoảng cách Euclid 3D giữa tâm hai UAV phải >= `separation_m`, bao gồm khi chờ/lấy/giao hàng. Người cấu hình phải tính kích thước UAV và dự phòng vào khoảng cách này.
4. Xét ưu tiên giảm dần, hòa thì `uav_id` tăng dần. Thử trì hoãn từng giây từ 0 đến `max_delay_s`. Đây là heuristic, không tối ưu lịch toàn cục, không tự đổi đường khi điều phối thất bại.
5. Mỗi cặp đoạn chuyển động tuyến tính được kiểm tra cực tiểu khoảng cách trên phần thời gian giao nhau. Không dùng riêng mẫu telemetry để kết luận không va chạm.
6. Không tìm được đường/lịch thì báo lỗi, không xuất một run thành công giả.
7. UAV hiện diện từ t=0 ở điểm bắt đầu (độ cao hành lang), rời miền mô phỏng sau trạng thái completed. Không mô hình hóa cất/hạ cánh hoặc UAV đỗ sau nhiệm vụ; không suy diễn an toàn bãi đỗ từ kết quả này.
8. Vận tốc đổi tức thời ở nút; bản đầu là mô phỏng chuyển động hình học, chưa phải động lực học PX4.
