# Training nâng chất lượng — 2026-12-08

Mục tiêu yêu cầu: nâng chất lượng policy học thật. Không đổi heuristic thành model,
không tăng pin/deadline để làm đẹp số liệu và không loại run thất bại.

## Giao thức

- Máy hiện có: CPU 8 luồng, CUDA không khả dụng.
- Graph-MAPPO seed 1 tiếp tục từ last.pt của lượt corridor-4 trước.
- 600 updates tổng, resume từ update 24; rollout 128, 4 environment process.
- Ngân sách bổ sung tối đa 294912 bước môi trường; checkpoint mỗi update.
- Validation: seeds 10001–10010, cả tĩnh và động; mỗi 25 updates.
- Xếp hạng checkpoint: tỷ lệ giao trung bình + 0.1 × tỷ lệ run completed.
- Đích chất lượng: >=98% đơn đúng hạn, >=95% run completed, không bước vi phạm
  khoảng cách trên bộ đánh giá. Đây là mục tiêu, chưa phải kết quả đạt được.
- Test cuối mới: seeds 60001–60050, tĩnh và động, chỉ chạy sau khi chốt checkpoint.
  Không chọn checkpoint/hyperparameter từ test. Nếu dùng kết quả test để sửa tiếp,
  phải công bố bộ đó thành development và đăng ký bộ test khác.
- Giai đoạn này training 4 UAV trên grid; đánh giá 8 UAV/map khác phải tách riêng,
  không suy ra khả năng tổng quát hóa từ kết quả 4 UAV.
- Không tự thay model production nếu chưa có bằng chứng tốt hơn bản đã phát hành.

## Artifacts đang chạy

`runs/quality-20261208/gnn-seed1/`: config/source hash, best.pt, last.pt,
learning.csv và best-validation.json. Log: `runs/quality-20261208-training.log`.

```powershell
.venv/Scripts/python.exe -m core.online.learning --model gnn --algorithm mappo --seed 1 --updates 600 --rollout 128 --num-envs 4 --processes --eval-every 25 --validation-seed-count 10 --validation-dynamic --skip-test --resume runs/acceptance-corridor4-final/mappo-gnn-seed1/last.pt --output runs/quality-20261208/gnn-seed1
```

Lượt cũ trên validation mở rộng: tĩnh giao 82.5%, động 66.9%; tổng 4/20 run completed.
Không diễn giải tỷ lệ giao thành classification accuracy hoặc chứng nhận bay thật.

## Các thử nghiệm bổ sung (chọn bằng validation)

- PPO dừng sớm sau update 303, 145920 env steps tổng: các mốc 100–300 không vượt
  best update 75. Checkpoint best và last giữ nguyên; không thay bằng model cuối.
- DAgger-style corrective imitation: expert cung cấp nhãn ở trạng thái model
  tự đi tới; khi đánh giá chỉ dùng neural actor + safety shield như trước.
  Lượt 1 dùng seeds bắt đầu 9000000, 8 vòng ×16 episode; best vòng 6 hoàn tất
  10/10 tĩnh và 5/10 động. Lượt mở rộng dùng 9100000, 8×32 episode.
- Ablation lịch sử: 5 feature cục bộ (hold_ticks và số lần ghé 4 node kề),
  observation `corridor-local-history-v1`, 45 chiều. Khởi tạo từ model 40 chiều
  bằng cột trọng số bằng 0; test xác nhận logits/value trước học không đổi.
  Không đổi vật lý, pin, deadline hoặc dispatcher. Backend hiện hành từ chối
  version thử nghiệm này; chưa tự đưa lên production.
- Lượt history dùng training seeds 9200000; history+persistent dùng 9300000,
  50% episode không mở lại cạnh đã đóng. Đây là sửa lệch phân phối: sự kiện
  validation/test đóng cạnh suốt phiên, trong khi generator cũ mở lại sau 10s.
  Các seed đánh giá không đưa vào dữ liệu training.
- Các kết quả trên chỉ là validation, chưa phải bằng chứng đạt mục tiêu test.

## Kiểm chứng vòng 1 và vòng robust tiếp theo

Checkpoint history+persistent vòng 8 đạt validation 99.6% đúng hạn, 19/20 completed.
Đã đóng băng SHA `f08d79b22fb492240ea1e3dc21a32cbefeb4e0206a3d351248d658c6518f95eb`
trước test 60001–60050. Kết quả chưa đạt gate:

| Test độc lập | Đúng hạn | Completed | Vi phạm khoảng cách |
|---|---:|---:|---:|
| Tĩnh | 98.0% | 43/50 | 0 |
| Động | 94.77% | 38/50 | 0 |

Không dùng kết quả này làm bằng chứng đạt 98%/95% trên mọi điều kiện.
Vòng robust-v2 tiếp tục từ checkpoint đã chốt, seeds training 9500000,
40% episode tĩnh, 75% episode có sự kiện giữ đóng cạnh tới hết phiên,
ít nhất 20% joint action training từ expert để giữ dữ liệu phục hồi khả thi.
Learning rate 5e-5, tối đa 8 vòng ×64 episode, validation tăng lên 20 seeds mỗi
điều kiện. Xếp hạng ưu tiên đạt gate từng điều kiện, sau đó đúng hạn + 0.5×completed.
Test kiểm chứng tiếp theo đăng ký trước: 80001–80100, tĩnh và động; không dùng lại
bộ 60001–60050 để công bố đạt gate. Giữ đầy đủ báo cáo vòng 1.

Robust-v2 đã hoàn tất vòng 7 (46,801 bước): validation 40 phiên đạt 98.97%
đúng hạn, 95% completed. Test mới chưa chạy; người dùng chuyển ưu tiên sang
mở rộng campus 3D. Chưa thay checkpoint production.
