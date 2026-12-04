param([int]$Updates = 1000, [int]$Rollout = 256)
$ErrorActionPreference = 'Stop'
# Run from repository root after installing a CUDA-compatible PyTorch wheel.
& .venv/Scripts/python.exe -c "import torch; assert torch.cuda.is_available(), 'CUDA unavailable'; print(torch.cuda.get_device_name())"
if ($LASTEXITCODE -ne 0) { throw 'Install the PyTorch CUDA wheel matching your driver first.' }
foreach ($seed in @(1,2,3)) {
    foreach ($setup in @(@('ippo','mlp'),@('mappo','mlp'),@('mappo','gnn'))) {
        $algorithm=$setup[0]
        $model=$setup[1]
        & .venv/Scripts/python.exe -m core.online.learning --device cuda --algorithm $algorithm --model $model --seed $seed --updates $Updates --rollout $Rollout --eval-every 50 --output "runs/training/$algorithm-$model-seed$seed"
        if ($LASTEXITCODE -ne 0) { throw "Training failed: $algorithm / $model / $seed" }
    }
}
