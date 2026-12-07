#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="${UAV_PYTHON:-.venv/bin/python}"
UPDATES="${1:-1000}"
ROLLOUT="${2:-256}"
"$PYTHON" -c "import torch; assert torch.cuda.is_available(), 'Install a CUDA-compatible PyTorch wheel first'; print(torch.cuda.get_device_name())"
"$PYTHON" scripts/experiment-suite.py --device cuda --updates "$UPDATES" --rollout "$ROLLOUT" --num-envs "${3:-16}" --processes --warmstart-episodes "${4:-12}" --output runs/nvidia-training
