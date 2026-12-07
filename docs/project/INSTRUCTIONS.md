# Hướng dẫn tiếp tục project

## Mục tiêu và phạm vi

Project nghiên cứu điều phối giao hàng đa UAV bằng mô phỏng phần mềm.
Không có UAV thật gửi telemetry. Engine sinh vị trí theo thời gian;
frontend hiển thị demo, replay hoặc phiên mô phỏng live từ backend.

Phạm vi đã chốt: frontend trên Vercel, backend và PostgreSQL chạy local,
chuẩn bị gói triển khai cùng bộ training NVIDIA. Chưa có quyền truy cập
máy NVIDIA hoặc dịch vụ backend public được cung cấp. Không tự suy ra
việc đã có máy GPU, đã deploy backend public hay cần mua dịch vụ.

Phương án tham chiếu: `Phuong_an_Multi_UAV_Graph_MAPPO_7_ngay.docx` và
`Proposal_Multi_UAV_Dinh_dang_lai (1).docx`, từng được cung cấp ở Downloads.
Các file gốc không nằm trong repo. Nếu cần đối chiếu nguyên văn mà file
không còn truy cập được, nêu rõ giới hạn; không bịa lại nội dung.

Tài liệu triển khai có trong repo:

- `docs/online/ACCEPTANCE.md`: đối chiếu yêu cầu phương án.
- `docs/online/IMPLEMENTATION.md`: cài đặt, local, database, train và deploy.
- `docs/online/ACCEPTANCE_RESULTS.md`: kết quả thực nghiệm và giới hạn.
- `docs/data/SCHEMA_V2.md`, `schemas/v2/`, `schemas/v3/`: hợp đồng dữ liệu.

README chứa cả mô tả baseline lịch sử. Khi làm phần online v3, đọc tài liệu
`docs/online/` và code hiện hành, không coi bảng trạng thái baseline là
mô tả đầy đủ của toàn hệ thống.

## Bắt đầu một phiên

1. Xác định gốc repo, đọc `git status --short`, nhánh, remote và commit gần nhất.
2. Đọc `SESSION_STATE.md`; phân biệt ghi nhận quá khứ với trạng thái vừa kiểm tra.
3. Bảo toàn thay đổi đang có của người dùng. Không reset/clean hoặc ghi đè
   file ngoài phạm vi để đạt trạng thái sạch.
4. Xác định yêu cầu hiện tại, đọc code và tài liệu liên quan rồi thực hiện.
   Không bắt người dùng kể lại những quyết định đã được lưu ở đây.
5. Kiểm tra runtime thực tế. Không hardcode đường dẫn Python/Node trong
   WindowsApps, PID, session tool, token hoặc URL deployment tạm từ phiên cũ.

## Cách làm việc và giao tiếp

- Trao đổi bằng tiếng Việt, ngắn gọn, rõ việc đã làm và phần còn thiếu.
- Ưu tiên thực hiện công việc đã được yêu cầu; hỏi khi thiếu thông tin thật sự
  chặn công việc hoặc hành động cần quyền mới.
- Người dùng ưu tiên UI đẹp, mượt và dễ hiểu; kiểm tra cả luồng thao tác,
  không chỉ kích thước responsive.
- Schema đề xuất xuất Markdown; không tự thêm trang schema mới chỉ vì đang
  viết đề xuất. Giữ trang tham chiếu hiện có trừ khi có yêu cầu thay đổi.
- Không tự mở thêm agent/session. Chỉ dùng subagent khi người dùng yêu cầu
  hoặc chỉ dẫn có thẩm quyền cho phép.

## Bàn giao

Ghi rõ thay đổi, kiểm thử đã chạy, commit/đường dẫn và giới hạn còn lại.
Với phát hành, kiểm tra Git remote, CI và URL thực tế trước khi báo đã lên.
Với thay đổi đáng kể, cập nhật `SESSION_STATE.md`: bằng chứng, việc chưa xong,
lệnh hoặc tài liệu để tiếp tục. Không đưa toàn bộ lịch sử chat vào file.
