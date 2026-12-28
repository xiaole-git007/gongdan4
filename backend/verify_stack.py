"""在部署的 API 容器内核验栈，或在本地只读检查已有任务。"""
from .store import query, one, get, cache, s3, bucket
from pathlib import Path
import hashlib, sys, json, httpx, argparse

def digest(content):
    return hashlib.sha256(content).hexdigest()

def evidence(uid):
    row=one('select * from tasks where id=:uid',uid=uid)
    if row['state']!='已完成': raise RuntimeError('需要一条已完成的检测记录')
    p=json.loads(row['payload'])
    reviews=query('select * from reviews where task=:uid order by revision',uid=uid)
    for name in ('visual','audio','fusion','agent'):
        if p[name]['inspection_id']!=uid: raise RuntimeError('模型编号不一致')
    for name,sha in p['hashes'].items():
        if digest(get(uid+'/'+name))!=sha: raise RuntimeError('原件摘要变化')
    report=get(uid+'/report-'+str(len(reviews)))
    if uid.encode() not in report or not p['agent']['sources']:
        raise RuntimeError('报告或引用不完整')
    return dict(inspection_id=uid,input=p['hashes'],task=digest(row['payload'].encode()),
                reviews=digest(json.dumps(reviews,sort_keys=True).encode()),revision=len(reviews),
                report=digest(report),heat=digest(get(uid+'/heat')))

def stack():
    if not cache or not cache.ping() or not s3 or not s3.bucket_exists(bucket):
        raise RuntimeError('请确认 Redis 与 MinIO 可用')
    if one('select current_database() as db')['db']!='inspection':
        raise RuntimeError('数据库不匹配')
    with httpx.Client(trust_env=False,timeout=12) as c:
        for target in ['frontend/health','backend:8000/health','visual:8000/health',
                       'audio:8000/health','fusion:8000/health','agent:8000/health']:
            r=c.get('http://'+target).raise_for_status()
            if not r.json()['ready']:raise RuntimeError(target+' 未就绪')
        for target in ['qdrant:6333/readyz','ollama:11434/api/tags',
                       'prometheus:9090/-/ready','grafana:3000/api/health']:
            c.get('http://'+target).raise_for_status()
    return {'checks':13,'ready':True}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--task')
    p.add_argument('--stack',action='store_true')
    args=p.parse_args()
    if args.stack: result=stack()
    elif args.task: result=evidence(args.task)
    else: p.error('需要 --stack 或 --task 已完成编号')
    print(json.dumps(result,sort_keys=True))

