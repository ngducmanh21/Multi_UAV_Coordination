param(
  [ValidateSet('cpu','cuda')][string]$Device='cuda',
  [int]$Updates=500,
  [int]$Workers=4,
  [string]$Output='runs/training/campus-gnn-v2-nvidia',
  [string]$Resume=''
)
$ErrorActionPreference='Stop'
Set-Location (Join-Path $PSScriptRoot '..')
& .venv/Scripts/python.exe -c "import torch,sys;sys.exit(0 if '$Device'=='cpu' or torch.cuda.is_available() else 'CUDA unavailable: install the CUDA build of PyTorch before training')"
if ($LASTEXITCODE -ne 0) { throw 'Requested device unavailable' }
node scripts/export-campus-core.mjs
if ($LASTEXITCODE -ne 0) { throw 'Campus export failed' }
$trainingArgs=@('-X','utf8','-m','core.online.learning','--model','gnn','--map-id','utc-campus','--campus-policy-version','v2','--validation-seed-base','11001','--uavs','4','--orders','8','--horizon','1200','--device',$Device,'--updates',$Updates,'--rollout','256','--num-envs',$Workers,'--processes','--warmstart-episodes','24','--warmstart-epochs','80','--learning-rate','0.00003','--teacher-coef','0.2','--eval-every','25','--validation-seed-count','10','--validation-dynamic','--output',$Output,'--skip-test')
if ($Resume) { $trainingArgs+=@('--resume',$Resume) }
& .venv/Scripts/python.exe @trainingArgs
if ($LASTEXITCODE -ne 0) { throw 'Training failed; inspect run logs' }
