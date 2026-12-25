import os, httpx, numpy as np, json, time, hashlib
from pathlib import Path
from functools import lru_cache

host = os.getenv("OLLAMA", "http://127.0.0.1:11434")
db = os.getenv("QDRANT")
docs = json.loads(Path("models/records.json").read_text("utf8"))
vec = np.load("models/vectors.npy")
model = "qwen3-vl:2b"
embedding = "qwen3-embedding:0.6b"
client = httpx.Client(timeout=150, trust_env=False)


def ready():
    try:
        names = {
            m["name"]
            for m in client.get(host + "/api/tags", timeout=3).json()["models"]
        }
        return {model, embedding} <= names and (
            not db or client.get(db + "/readyz", timeout=3).is_success
        )
    except Exception:
        return False


@lru_cache(1)
def index():
    if db:
        base = db + "/collections/kb34"
        if client.get(base).status_code == 404:
            client.put(
                base, json={"vectors": {"size": 1024, "distance": "Cosine"}}
            ).raise_for_status()
        client.put(
            base + "/points?wait=true",
            json={"points": [dict(id=i, vector=v.tolist()) for i, v in enumerate(vec)]},
        ).raise_for_status()
    return True


@lru_cache(32)
def retrieve(query):
    index()
    q = (
        client.post(host + "/api/embed", json=dict(model=embedding, input=query))
        .raise_for_status()
        .json()["embeddings"]
    )
    result = {}
    for v in q:
        if db:
            ids = [
                i["id"]
                for i in client.post(
                    db + "/collections/kb34/points/search", json=dict(vector=v, limit=2)
                )
                .raise_for_status()
                .json()["result"]
            ]
        else:
            ids = np.argsort(-(vec @ np.array(v)))[:2]
        for i in ids:
            result[docs[i]["id"]] = docs[i]
    return list(result.values())


def predict(x):
    begin = time.perf_counter()
    v, a, f = x["visual"], x["audio"], x["fusion"]
    if any(k["inspection_id"] != x["inspection_id"] for k in (v, a, f)):
        raise ValueError("任务编号不一致")
    refs = retrieve(
        (
            "融合判定与冲突 R1 关键尺寸超差",
            "水泵异常怎样复测定因",
            "叶轮不良不能推定裂纹位置" if x["kind"] == "cast" else "PCB 缺陷检测 框",
            "模拟配对边界 真实同步",
        )
    )
    ragms = round(1000 * (time.perf_counter() - begin))
    schema = {
        "type": "object",
        "properties": {
            "appearance": {
                "type": "string",
                "enum": [
                    "轮廓不规则",
                    "明暗差异",
                    "纹理差异",
                    "未见明显异常",
                    "无法确认",
                ],
            }
        },
        "required": ["appearance"],
    }
    r = (
        client.post(
            host + "/api/chat",
            json=dict(
                model=model,
                stream=False,
                think=False,
                options=dict(temperature=0.25, num_ctx=4096, num_predict=1600, seed=34),
                messages=[
                    dict(
                        role="user",
                        images=[x["image"]],
                        content="观察工业零件原图，只填 appearance 描述可见外观，不能推断根因。不确定填无法确认。仅返回一个 JSON 对象，字段和选项严格遵守以下结构。"
                        + json.dumps(schema, ensure_ascii=False),
                    )
                ],
            ),
        )
        .raise_for_status()
        .json()
    )
    raw = r["message"]["content"]
    obs = json.loads(raw[raw.index("{") : raw.rindex("}") + 1])["appearance"]
    if obs not in schema["properties"]["appearance"]["enum"]:
        raise ValueError("描述不符合约束")
    notes = [
        "复核标定和公差" if f["rule"].startswith("R1") else "核对原图与适用工艺规范"
    ]
    if v["status"] == "NG":
        notes.append("隔离样件并复查检测区域")
    if a["reasons"] or a["status"] == "异常" or f["reasons"]:
        notes.append("同转速、负载下复听并复测")
    selected = next((z for z in refs if z["id"] == "F-36"), None)
    if not selected:
        notes.append("未检索到融合判定条款，须另核原始规则")
    else:
        notes.append("融合规则依据 [" + selected["id"] + "] " + selected["section"])
    return dict(
        version=model,
        embedding=embedding,
        observation=obs,
        advice="。".join(notes) + "。仅作教学辅助，禁止生产放行。",
        sources=refs,
        rag_ms=ragms,
        vlm_ms=round(r["total_duration"] / 1e6),
        trace=[
            "校验任务关联",
            "检索教学资料",
            "视觉模型观察原图",
            "按融合规则生成复核建议",
        ],
    )
