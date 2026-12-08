# Campus policy v2: sửa bế tắc và đánh giá lại

Ngày chạy: 2026-12-09. Mô phỏng CPU; không có GPU hay UAV thật.

## Chẩn đoán và thay đổi

Replay cũ seed40001 dừng ở 521 s: một UAV giữ đầu trên trục hạ cánh A1,
một UAV ở bãi dưới cần cất cánh. Actor v1 đề xuất WAIT cho cả hai,
trong khi một UAV cần lùi để nhường. Seed này và 50002 đã được dùng
chẩn đoán nên chỉ còn là regression phát triển, không còn là test độc lập.

Observation `utc-campus-local-v2` có 88 features/7 actions. Bổ sung tiến độ
đường đi theo cạnh, khoảng cách liên tục dự báo của từng action, gợi ý từ
lịch đặt chỗ đã cam kết và thứ tự ưu tiên của shield. Actor GAT dùng các
features này để chọn action; không gọi heuristic thay action lúc inference.
Gợi ý lịch là đầu vào công khai: đây vẫn là phương pháp lai, phân đơn bằng
Greedy/ALNS và dùng planner/reservations/shield chung với baseline.

Giữ nguyên geometry, physics, mask, shield và checkpoint v1. Migration v1
sang v2 điền 0 trọng số cho features mới, kiểm thử logits không đổi trước
khi học. Backend phân biệt tên policy/checkpoint để phục hồi phiên cũ.

## Training và chọn model

Corrective DAgger thu trạng thái từ rollout pha teacher/model, gán nhãn
heuristic tại các quyết định. Hai vòng, 6 episodes/vòng, 25 epochs/vòng,
5.836 environment steps, 1.911 decision frames. Teacher mixture 0,95 rồi
0,75 chỉ dùng khi thu dữ liệu train. Validation actor độc lập trên
11001–11004, cả static và dynamic, đạt 8/8 completed, 68/68 đơn.

Tiếp tục PPO từ corrective checkpoint với learning rate 1e-5, teacher loss
0,4, 2 environments, rollout64, updates11–16. Optimizer PPO được khởi tạo
lại vì observation đã migration; không nạp moments 66 features vào model88.
Chọn checkpoint theo validation: ưu tiên completed, rồi completion/on-time,
rồi wait. Không chọn theo kết quả test. Checkpoint cũ được giữ riêng.

## Protocol đánh giá

Khóa model trước khi chạy seed mới. Primary: 4 UAV, 8 đơn ban đầu,
horizon1200; static61001–61005, dynamic62001–62005. Stress: 8 UAV,
16 đơn ban đầu, horizon1800; static63001–63003, dynamic64001–64003.
Cùng core/campus/events cho heuristic và model. Giữ mọi failed/truncated.
Replay công khai cố định seed61001, không chọn seed sau khi thấy kết quả.
Các file JSON kết quả và checksum được lưu ở `campus-stability-results/`.

## Kết quả đã khóa

Checkpoint chọn PPO update16, 2.944 PPO environment steps tích lũy (768
steps bổ sung sau corrective), SHA256
`447a1cf0f92eaa2fc0c1931f29d34074ec2dc3fd93dc6612bd8b1354e4dcf07b`.
Validation 8/8 completed, tổng wait717 s so với759 s sau DAgger.
Corrective5.836 steps và warmstart7.275 steps được tính riêng, không gộp
vào bộ đếm PPO để che giấu chi phí teacher.

Regression phát triển: static40001 completed8/8 ở458 s; dynamic50002
completed9/9 ở478 s. Tại đúng snapshot bế tắc cũ, actor đề xuất
[0,2,1,0], cho UAV ở đầu trên lùi và UAV dưới bãi cất cánh. Đây không phải
bằng chứng tổng quát hóa vì các seed này đã được dùng chẩn đoán.

Primary static: cả hai5/5 completed,40/40 đơn. Primary dynamic: cả hai4/5
completed,44/45 đơn. Seed62004 truncated ở1200 s, đơn phát sinh lúc56 s,
deadline427 s còn pending/unassigned; không ghi nhận deadlock hay vi phạm
khoảng cách. Không đổi deadline hay bỏ ca này khỏi báo cáo.

| Nhóm | Heuristic completed | Model v2 completed | Đơn giao (mỗi policy) |
|---|---:|---:|---:|
| 4 UAV static | 5/5 | 5/5 | 40/40 |
| 4 UAV dynamic | 4/5 | 4/5 | 44/45 |
| 8 UAV static | 3/3 | 3/3 | 48/48 |
| 8 UAV dynamic | 3/3 | 3/3 | 51/51 |

Tổng cả hai15/16 phiên,183/184 đơn; không deadlock, không bước vi phạm
khoảng cách trong mô phỏng. Replay61001 audit952 đoạn,0 va chạm hình học.
Tổng wait model1.713 s so với heuristic1.304 s (+31,4%); tổng năng lượng
244,66 Wh so với237,73 Wh (+2,9%). Do đó **chưa đạt mục tiêu ổn định hơn
heuristic**, và chưa nên thay baseline mặc định. Đã sửa hai lỗi bế tắc cũ
và đạt cùng tỷ lệ hoàn thành trên mẫu test này;16 seeds không chứng minh
hội tụ hoặc bảo đảm mọi trường hợp. Replanning8 UAV còn chậm (có lần hơn
7 s); không diễn giải thời gian wall-clock chạy đồng thời thành benchmark latency.


## Tích hợp và giới hạn

`models/campus-gnn-mappo-v2.pt` là checkpoint riêng; model v1 không ghi đè.
Live backend chọn `campus-gnn-mappo-v2`; frontend dùng
`?policy=campus-gnn-mappo-v2` để xem replay seed61001. Replay là dữ liệu
mô phỏng ghi lại, không chạy inference trên Vercel và không phải UAV thật.
Backend/PostgreSQL vẫn local. Phiên v1 cũ được restore paused.

Browser local: cảnh campus, phát/dừng, tua cuối, panel UAV ở390×844 đã
kiểm tra; không có console error. Chưa có kiểm chứng usability với người mới.


## Tái lập

```powershell
.venv/Scripts/python.exe -X utf8 scripts/train-campus-stability.py --output runs/training/campus-stability-new
.venv/Scripts/python.exe -X utf8 -m core.online.learning --model gnn --map-id utc-campus --campus-policy-version v2 --uavs 4 --orders 8 --horizon 1200 --seed 3 --learning-rate 0.00001 --teacher-coef 0.4 --updates 16 --rollout 64 --num-envs 2 --eval-every 3 --validation-seed-base 11001 --validation-seed-count 4 --validation-dynamic --skip-test --resume runs/training/campus-stability-new/best.pt --output runs/training/campus-stability-new-ppo
```

Nguồn chạy thực tế được snapshot trong thư mục run. Sửa sau chạy về RNG
metadata và danh sách test trống khi `--skip-test` không làm đổi weights
đã train. Các báo cáo giữ provenance của source thực sự được dùng.

Nghiệm thu code:52 Python tests (gồm PostgreSQL test DB),21 JavaScript tests,
syntax/build và diff check đạt. V1/v2 create/restore và worker reset đã kiểm thử.
