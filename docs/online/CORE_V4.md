# Engine corridor-4: lập lịch theo thời gian

## Phân công và chấp nhận chuyến

Greedy/ALNS đề xuất gói đơn theo tải, deadline và năng lượng. Trước khi lấy hàng,
`reservations.itinerary` kiểm tra lại cả chuyến trên graph theo thời gian: lấy hàng,
bay, WAIT, giao từng nhóm cùng đích, quay về và đỗ. Chờ/đường vòng phát sinh trong
lịch được đưa vào thời điểm giao và năng lượng. Chỉ sau khi kiểm tra này đạt mới
đổi đơn sang onboard. ALNS tối ưu đề xuất; bộ kiểm tra lịch là cửa chấp nhận cuối,
không có cam kết ALNS tốt hơn Greedy trong mọi run.

A* mở rộng trạng thái `(node, tick)` với cạnh WAIT. Thời gian đuôi cạnh lẻ khớp
engine. Kiểm tra swept AABB trước, rồi tính khoảng cách liên tục bằng cùng hàm
separation của core. Mỗi leg tìm tối đa 120 giây phía trước và không vượt horizon;
không tìm thấy lịch trong cửa sổ này không chứng minh bài toán toàn cục vô nghiệm.

Pad là điểm đầu/cuối riêng của UAV, không phải đường quá cảnh của chiếc khác.
Giới hạn nhận chuyến `max_active_uavs` trên map sinh mặc định giữ ít nhất một nửa
số node hành lang không có chuyến hoạt động: với đội 8 chiếc/map hiện tại là tối đa
4 chuyến đồng thời. UAV còn lại xếp lượt tại pad, vẫn hiện diện trong kiểm tra
khoảng cách. Không tăng dung lượng pin để làm đẹp kết quả. Thứ tự xét pad dùng số
chuyến đã nhận và năng lượng còn lại; pad không nhận được đơn không khóa lượt của
pad tiếp theo.

`planning_wait_budget_s=30` dự trữ thêm năng lượng hover khi nhận chuyến, ngoài
WAIT đã có trong lịch và reserve_wh. Đây là biên dự phòng hữu hạn, không phải
bảo đảm chịu được mọi sự kiện đóng đường/chậm bay vô hạn. Đơn không khả thi vẫn
pending và được tính unserved; không tự sạc, teleport hoặc chuyển hàng giữa UAV.

## Thực thi và policy

Reservation là lịch dự kiến. Khi policy đi khác lịch hoặc có sự kiện, lịch phải
được lập lại; không giả định policy chắc chắn làm theo quỹ đạo tương lai.
Heuristic dùng beam search tập hành động chung (64 nhánh), ưu tiên lịch còn hợp
lệ, xét nhường đường và phạt quay lại node gần đây. Đây là heuristic có giới hạn,
không phải bộ giải MAPF tối ưu/đầy đủ. Joint shield vẫn là bước quyết định độc lập
cho cả heuristic và policy học. Mask năng lượng xét các điểm giao còn lại và về
kho, thay vì chỉ xét cạnh kế tiếp cộng đường về.

## Huấn luyện và tương thích

`--warmstart-episodes N` tùy chọn khởi tạo actor bằng behavior cloning từ heuristic
trên seed training riêng 7,000,000 + seed*10,000 + episode. Chỉ học các bước có
nhiều hành động khả dụng; không để WAIT bắt buộc lúc đang bay lấn át dữ liệu.
Sau đó chạy IPPO/MAPPO bằng rollout thật. Inference chỉ gọi model; không thay
kết quả model bằng heuristic. Báo riêng số bước, thời gian, loss khởi tạo trong
config/provenance. Đối chứng ba phương pháp phải dùng cùng ngân sách khởi tạo.

Validation vẫn 10001–10003. Seeds 20001–20003 đã dùng sửa core nên được ghi là
**development**, không còn gọi là test độc lập. Bộ test cuối mới là 40001–40003;
30001–30003 dùng thăm dò map/quy mô/ALNS. Không chọn seed checkpoint theo test.

Snapshot engine cũ giữ để replay, không restore live sang corridor-4. Checkpoint
live/resume phải có training_config.engine_version khớp. Telemetry giữ nguyên
bảy cột; schema v3 thêm hai field cấu hình tùy chọn, vẫn đọc export cũ.
