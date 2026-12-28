#!/bin/sh
# 仅在隔离演练栈中明确选择执行。原卷不删除。先部署本版、完成一条检测并人工复核，再构建另一个待验标签。
set -eu
cd "$(dirname "$0")"
test "$#" -eq 4 && test "$1" = --isolated || { echo "sh rehearse.sh --isolated IQ-编号 稳定标签 待验标签"; exit 2; }
uid="$2"
stable="$3"
next="$4"
test "$stable" != "$next"
for tag in "$stable" "$next"; do
  for img in iq-web iq-model iq-api; do docker image inspect "$img:$tag" --format '{{.Id}}'; done
done
umask 077
out="../runtime/drill-$(date -u '+%Y%m%dT%H%M%SZ')"
mkdir -p ../runtime
mkdir "$out"
export RELEASE="$stable"
check_images() {
  for pair in backend:iq-api frontend:iq-web visual:iq-model audio:iq-model fusion:iq-model agent:iq-model; do
    svc=$(echo "$pair" | cut -d: -f1)
    img=$(echo "$pair" | cut -d: -f2)
    actual=$(docker inspect "$(docker compose ps -q "$svc")" --format '{{.Image}}')
    expected=$(docker image inspect "$img:$RELEASE" --format '{{.Id}}')
    test "$actual" = "$expected"
    echo "$svc $actual"
  done
}
snap() {
  sh verify-release.sh > "$out/$1-check.txt"
  check_images > "$out/$1-images.txt"
  docker compose exec -T backend python -m backend.verify_stack --task "$uid" > "$out/$1.json"
}
snap before
docker compose exec -T backend python -c 'from backend.store import query; assert not query("select id from tasks where state not in (:a,:b)",a="已完成",b="失败")'
docker compose exec -T postgres pg_dump -U inspection -Fc inspection > "$out/inspection.dump"
docker compose exec -T postgres pg_restore -l < "$out/inspection.dump" > "$out/pg-index.txt"
docker compose exec -T backend python -c '
from backend.store import s3,bucket
import io,tarfile,sys
with tarfile.open(fileobj=sys.stdout.buffer,mode="w|") as tar:
    for x in s3.list_objects(bucket,recursive=True):
        obj=s3.get_object(bucket,x.object_name)
        try:
            i=tarfile.TarInfo(x.object_name)
            i.size=x.size
            tar.addfile(i,obj)
        finally:
            obj.close()
            obj.release_conn()' > "$out/objects.tar"
tar -tf "$out/objects.tar" > "$out/object-index.txt"
grep -F "$uid/report-" "$out/object-index.txt" >/dev/null
(cd "$out" && sha256sum inspection.dump objects.tar > SHA256SUMS)
docker compose restart postgres backend
docker compose up -d --no-build --wait --wait-timeout 360
snap restart
cmp "$out/before.json" "$out/restart.json"
echo "DEP-07 PASS"
restore() {
  export RELEASE="$stable"
  docker compose up -d --no-build --wait --wait-timeout 360
}
trap restore EXIT
export RELEASE="$next"
docker compose up -d --no-build --wait --wait-timeout 360
snap candidate
cmp "$out/before.json" "$out/candidate.json"
if cmp -s "$out/before-images.txt" "$out/candidate-images.txt"; then echo "待验镜像与原版相同，无法证明回滚"; exit 1; fi
restore
trap - EXIT
snap rollback
cmp "$out/before.json" "$out/rollback.json"
cmp "$out/before-images.txt" "$out/rollback-images.txt"
echo "DEP-10 PASS $out"

