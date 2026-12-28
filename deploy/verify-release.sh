#!/bin/sh
# 只读核验。由部署目录的 Compose 项目执行。
set -eu
cd "$(dirname "$0")"
sh check.sh
test "$(docker compose ps --services --status running | sort -u | wc -l)" -eq 13
docker compose exec -T backend python -m backend.verify_stack --stack
if [ "$#" -eq 1 ]; then
  docker compose exec -T backend python -m backend.verify_stack --task "$1"
fi

