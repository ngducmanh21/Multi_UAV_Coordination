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
