from pathlib import Path
from base64 import b64encode
import httpx, json

c = httpx.Client(trust_env=False, timeout=90)
rows = []
for k in ["04029", "03101", "04028"]:
    uid = "D04_" + k
    wav = c.get("http://127.0.0.1:8326/api/audio/" + uid).raise_for_status().content
    old = (
        c.post("http://127.0.0.1:8326/api/detect", files={"file": ("pump.wav", wav)})
        .raise_for_status()
        .json()["prediction"]
    )
    new = (
        c.post(
            "http://127.0.0.1:8402/infer",
            json=dict(inspection_id=uid, audio=b64encode(wav).decode()),
        )
        .raise_for_status()
        .json()
    )
    diff = abs(old["anomaly_score"] - new["score"])
    rows.append(
        dict(
            uid=uid,
            original=old["anomaly_score"],
            onnx=new["score"],
            delta=diff,
            old_review=old["manual_review"],
            new_review=bool(new["reasons"]),
        )
    )
    print(rows[-1])
    assert diff < 0.001 and old["manual_review"] == bool(new["reasons"])
Path("docs/parity.json").write_text(json.dumps(rows, indent=2))
