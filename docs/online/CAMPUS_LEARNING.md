> Bản mới ngày 2026-12-09: [policy v2 và sửa bế tắc](CAMPUS_STABILITY.md).
> Nội dung v1 dưới đây giữ làm lịch sử. Script NVIDIA hiện mặc định train v2.

# Graph-MAPPO trên campus UTC

## Phạm vi policy

Policy học chọn WAIT hoặc một trong 6 cạnh kề của graph campus thật. Phân đơn vẫn dùng Greedy/ALNS; graph không xuyên công trình, mask tải/pin/đường đóng và shield khoảng cách liên tục vẫn thuộc core. Đây là điều khiển chuyển động bằng mạng học trong hệ thống kết hợp, không phải học toàn bộ phân đơn và hình học từ đầu.

Inference gọi mạng neural và lấy hành động từ phân phối masked. Không gọi heuristic để thay hành động model. `proposed_action`, `executed_action`, lý do shield và hash checkpoint được lưu trong replay. Khởi tạo supervised từ heuristic được ghi riêng trong metadata, sau đó PPO học trên rollout do chính policy sinh. Có tùy chọn `--teacher-coef 0.2` bổ sung loss bắt chước trên trạng thái train mà policy tự đi tới, để sửa lỗi chờ/lặp. Teacher chỉ chạy trong training; hệ số và provenance được ghi trong checkpoint.

## Hợp đồng campus

- Observation `utc-campus-local-v1`: 66 đặc trưng, gồm đầy đủ 6 cạnh kề, chênh cao, đích, pin, hàng, lịch sử quay lại cạnh và thời gian chờ.
- 7 action: 0 WAIT, 1–6 theo thứ tự ID cạnh kề. Mask che slot không tồn tại/không khả thi.
- Actor `campus-edge-v1` dùng chung bộ chấm điểm 8 đặc trưng cạnh và ngữ cảnh UAV; attention trao đổi giữa UAV trong phạm vi 80 m. Critic tập trung chỉ sử dụng trong training.
- Checkpoint gắn hash graph/bố trí/GLB. Không nạp checkpoint grid 5 action vào campus hoặc ngược lại; resume kiểm tra kiến trúc, observation và hash.
- `models/campus-gnn-mappo.pt` tách khỏi model grid. Lựa chọn backend: `campus-gnn-mappo`.

## Chạy huấn luyện

Checkpoint CPU được khóa ngày 2026-12-08: SHA-256
`434bc72b3912ef0f62a914061a051d61203abe97cd343e2196eeecbb09f84058`.
Model có 2.176 bước PPO: 8 updates × 128 × 2 env, sau đó 2 updates × 32 × 2 env.
Warm start riêng: 16 episodes, 7.275 bước expert, 3.419 quyết định, 80 epochs.
Hai updates cuối dùng teacher coefficient 0,2; inference không gọi teacher.
Validation cố định 10001–10003: giao 23/24 đơn, 2/3 phiên completed,
1/3 deadlock. Không được diễn giải 95,8% đơn thành 95,8% phiên thành công.

Lượt đầu dự kiến 12 updates nhưng dừng sau checkpoint update 8 do chi phí
replanning CPU cao. Lượt correction rollout 128 cũng bị ngắt trước update mới;
không tính bước chưa lưu vào ngân sách checkpoint. Lượt correction ngắn đã
chạy hết update 10 và được chọn theo validation. Pilot flat actor 25% bị loại
bằng validation, không đóng gói. File `config.json` giữ nguyên cấu hình dự kiến;
`learning.csv` ghi số updates thực sự hoàn tất.

Xem [kết quả test và giới hạn](CAMPUS_LEARNING_RESULTS.md), cùng các file gốc
trong [campus-learning-results](campus-learning-results/).

CPU smoke/pilot:

```powershell
.venv/Scripts/python.exe -X utf8 -m core.online.learning --model gnn --map-id utc-campus --uavs 4 --orders 8 --horizon 1200 --warmstart-episodes 16 --warmstart-epochs 80 --learning-rate 0.00003 --updates 12 --rollout 128 --num-envs 2 --eval-every 6 --validation-seed-count 3 --no-dynamic-training --skip-test --output runs/training/campus-gnn-edge-v1
```

Lệnh correction thực tế từ `last.pt` update 8:

```powershell
.venv/Scripts/python.exe -X utf8 -m core.online.learning --model gnn --map-id utc-campus --uavs 4 --orders 8 --horizon 1200 --seed 2 --learning-rate 0.00003 --teacher-coef 0.2 --updates 10 --rollout 32 --num-envs 2 --eval-every 2 --validation-seed-count 3 --no-dynamic-training --skip-test --resume runs/training/campus-gnn-edge-v1/last.pt --output runs/training/campus-gnn-edge-short-corrections
```

Máy NVIDIA đã cài PyTorch CUDA:

```powershell
./scripts/train-campus.ps1 -Device cuda -Updates 500 -Workers 4
```

Script kiểm tra CUDA trước khi chạy. Không tự cài driver, không giả định máy local có GPU. Môi trường hiện được kiểm tra là CPU. Chạy dài có thêm đơn/đóng-mở cạnh/giảm tốc; giữ seed validation riêng, không dùng test để chọn checkpoint.

Đánh giá sau khi khóa checkpoint:

```powershell
.venv/Scripts/python.exe -X utf8 scripts/evaluate-campus-policy.py --checkpoint models/campus-gnn-mappo.pt --output runs/campus-test.json --replay web/data/campus-learned-example.json
```

Seed train bắt đầu từ 1.100.000 và 2.100.000 cho correction seed 2; khởi tạo expert từ 7.010.000; validation 10.001–10.003; test 40.001–40.003, test động 50.001–50.002. Replay dùng seed test đầu tiên cố định, không chọn lần đẹp nhất. Mọi failed/truncated được giữ trong báo cáo. Checkpoint đã khóa trước test; không điều chỉnh lại theo kết quả test.

## UI và triển khai

Simulation Lab có policy Campus Graph-MAPPO sau khi backend xác nhận checkpoint khả dụng. Model grid chỉ chọn được trên grid. Campus AI replay trên Vercel phát dữ liệu đã ghi từ model; live vẫn cần backend local/HTTPS.

CPU pilot không chứng minh hội tụ, không thay thế đánh giá nhiều seed hoặc thực nghiệm bay thật. Báo cáo kết quả công bố kèm checkpoint phải được đọc trước khi kết luận chất lượng model.
