"""工单 04 隔离复测。新建独立数据库和业务进程，仅在 8400–8404 空闲时启动。"""
import os, sys, json, shutil, time, socket, subprocess, hashlib, tempfile, argparse
from pathlib import Path
from datetime import datetime, timezone
import httpx

root=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('--browser-python',default=shutil.which('python') or sys.executable,help='安装 Playwright 的 Python')
ap.add_argument('--out',type=Path,default=root/'runtime'/'verification'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
args=ap.parse_args()
out=args.out.resolve()
out.mkdir(exist_ok=False,parents=True)
env={k:v for k,v in os.environ.items() if k not in
     ['BASE','DATABASE_URL','MINIO','REDIS','QC_PASSWORD','ADMIN_PASSWORD','REVIEWER_PASSWORD','HTTPS',
      'VISUAL_URL','AUDIO_URL','FUSION_URL','DIAGNOSIS_URL','QDRANT','OLLAMA','PYTHONHOME','PYTHONPATH','PYTHONOPTIMIZE']}
env.update(PYTHONUTF8='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',YOLO_OFFLINE='true')
services=['backend','visual-service','audio-service','fusion-service','diagnosis-agent']
def run(script,log,python=sys.executable):
    with (out/log).open('wb') as fh:
        code=subprocess.call([python,'-X','utf8',script],env=env,cwd=tmp,stdout=fh,stderr=subprocess.STDOUT)
    if code:
        raise RuntimeError((out/log).read_text('utf8',errors='replace')[-1500:])
    print('PASS',script,flush=True)

for port in range(8400,8405):
    with socket.socket() as s:
        try: s.bind(('127.0.0.1',port))
        except OSError: raise SystemExit(f'{port} 端口已占用，未启动复测。请先退出原工作台。')
for line in (root/'models/SHA256SUMS').read_text().splitlines():
    digest,name=line.split('  ')
    assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest, name
with tempfile.TemporaryDirectory() as tmp, httpx.Client(trust_env=False,timeout=5) as client:
    tmp=Path(tmp)
    for n in ['backend','frontend','database','services','tests','samples','models']:
        shutil.copytree(root/n,tmp/n,ignore=shutil.ignore_patterns('__pycache__','*.log'))
    (tmp/'docs').mkdir()
    env['YOLO_CONFIG_DIR']=str(tmp/'runtime')
    jobs=[]
    try:
        for port,role in enumerate(services,8400):
            with (out/(role+'.log')).open('wb') as stream:
                jobs.append(subprocess.Popen([sys.executable,'-X','utf8','-m','uvicorn',
                    'backend.app:app' if role=='backend' else 'services.server:app',
                    '--host','127.0.0.1','--port',str(port)],cwd=tmp,env=dict(env,ROLE=role),
                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdout=stream,stderr=subprocess.STDOUT))
        for i in range(90):
            if any(p.poll() is not None for p in jobs):
                raise RuntimeError('服务启动失败，检查 '+str(out))
            try:
                health=[client.get(f'http://127.0.0.1:{p}/health').json() for p in range(8400,8405)]
                if all(h['ready'] for h in health): break
            except httpx.HTTPError: pass
            time.sleep(1)
        else: raise TimeoutError('请确认 Ollama 两项本地模型就绪')
        (out/'health.json').write_text(json.dumps(health,ensure_ascii=False,indent=2),'utf8')
        (out/'openapi.json').write_text(json.dumps(client.get('http://127.0.0.1:8400/openapi.json').json(),ensure_ascii=False,indent=2),'utf8')
        print('PASS',health,flush=True)
        run('tests/api-tests/contract.py','contract.txt')
        run('tests/integration-tests/demo.py','demo.txt')
        run('tests/integration-tests/browser.py','browser.txt',args.browser_python)
        run('tests/performance-tests/load.py','perf.txt')
        record=json.loads((tmp/'docs/load.json').read_text('utf8'))
        assert len(record['results'])==10 and all(r['state']=='已完成' for r in record['results'])
        for name in ('visual','audio','submit'):
            assert record[name]['errors']==0
            if name!='submit': assert record[name]['p95_ms']<=8000
        gpu=[s[1] for s in record['samples'] if s[1]]
        agent=[s['trace'][-1]['ms'] for s in record['results']]
        result=dict(utc=datetime.now(timezone.utc).isoformat(),n=10,completed=10,errors=0,
                    p95_ms={k:record[k]['p95_ms'] for k in ('visual','audio','submit')},
                    agent_p95_ms=max(agent),wall_s=round(record['wall'],3),
                    gpu_peak_mib=max(x['used'] for x in gpu),gpu_peak_util=max(x['util'] for x in gpu),
                    environment='local process + SQLite, not Docker')
        (out/'summary.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),'utf8')
        print(result,flush=True)
    finally:
        for p in reversed(jobs):
            if p.poll() is None: p.terminate()
        for p in jobs:
            try: p.wait(timeout=12)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
        shutil.copytree(tmp/'docs',out,dirs_exist_ok=True)

