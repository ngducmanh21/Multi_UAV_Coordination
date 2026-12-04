#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="${UAV_PYTHON:-.venv/bin/python}"
UPDATES="${1:-1000}"
ROLLOUT="${2:-256}"
"$PYTHON" -c "import torch; assert torch.cuda.is_available(), 'Install a CUDA-compatible PyTorch wheel first'; print(torch.cuda.get_device_name())"
for seed in 1 2 3; do
  for setup in ippo:mlp mappo:mlp mappo:gnn; do
    algorithm="${setup%:*}"
    model="${setup#*:}"
    "$PYTHON" -m core.online.learning --device cuda --algorithm "$algorithm" --model "$model" --seed "$seed" --updates "$UPDATES" --rollout "$ROLLOUT" --eval-every 50 --output "runs/training/$algorithm-$model-seed$seed"
  done
done
