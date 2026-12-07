param([int]$Updates = 1000, [int]$Rollout = 256, [int]$NumEnvs = 16, [int]$WarmstartEpisodes = 12)
$ErrorActionPreference = 'Stop'
# Run from repository root after installing a CUDA-compatible PyTorch wheel.
& .venv/Scripts/python.exe -c "import torch; assert torch.cuda.is_available(), 'CUDA unavailable'; print(torch.cuda.get_device_name())"
if ($LASTEXITCODE -ne 0) { throw 'Install the PyTorch CUDA wheel matching your driver first.' }
& .venv/Scripts/python.exe scripts/experiment-suite.py --device cuda --updates $Updates --rollout $Rollout --num-envs $NumEnvs --processes --warmstart-episodes $WarmstartEpisodes --output runs/nvidia-training
if ($LASTEXITCODE -ne 0) { throw 'Training suite failed. Completed checkpoints remain on disk.' }
