#!/bin/sh
set -eu
cd "$(dirname "$0")"
uname -a
df -h .
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
docker version
docker compose version
docker compose config -q
docker compose ps
docker compose exec -T visual python -c 'import torch;assert torch.cuda.is_available();print(torch.rand(1,device="cuda"))'
docker compose exec -T backend python -c 'from backend.app import status; x=status();print(x);assert all(i["ready"] for i in x["services"])'
