import cv2, numpy as np, torch, base64, json, os
from torchvision.models import resnet50
from pathlib import Path
from services.measurement.geometry import measure

os.environ["YOLO_OFFLINE"] = "true"
from ultralytics import YOLO

device = "cuda" if torch.cuda.is_available() else "cpu"
torch.set_num_threads(2)
cv2.setNumThreads(1)
net = resnet50()
net.load_state_dict(
    torch.load("models/resnet50-11ad3fa6.pth", map_location="cpu", weights_only=True)
)
net = torch.nn.Sequential(*list(net.children())[:-2]).eval().to(device)
pcb = YOLO("models/pcb_strict.pt")
params = np.load("models/cast.npz")
threshold = json.loads(Path("models/threshold.json").read_text())["threshold"]


def image(s):
    a = cv2.imdecode(np.frombuffer(base64.b64decode(s), np.uint8), 1)
    if a is None:
        raise ValueError("图片解码失败")
    return a


def pack(a):
    return base64.b64encode(cv2.imencode(".jpg", a)[1]).decode()


@torch.inference_mode()
def predict(x):
    a = image(x["image"])
    h, w = a.shape[:2]
    boxes = []
    if x["kind"] == "pcb":
        t = 0.25
        res = pcb.predict(a, imgsz=640, conf=t, iou=0.7, device=device, verbose=False)[
            0
        ]
        for l, u, r, b, q, k in res.boxes.data.cpu().tolist():
            boxes.append(
                dict(
                    label=["open", "short", "mousebite", "spur", "copper", "pin-hole"][
                        int(k)
                    ],
                    bbox=[round(i, 1) for i in [l, u, r, b]],
                    confidence=q,
                )
            )
        s = max([b["confidence"] for b in boxes], default=0)
        conf = s if boxes else None
        heat = res.plot()
        version = "pcb_strict · 640"
    else:
        t = threshold
        z = (
            cv2.resize(a, (224, 224), interpolation=cv2.INTER_AREA)[:, :, ::-1].astype(
                "float32"
            )
            / 255
        )
        z = (z - np.float32([0.485, 0.456, 0.406])) / np.float32([0.229, 0.224, 0.225])
        f = net(torch.tensor(z, device=device).permute(2, 0, 1)[None])[0].cpu().numpy()
        s = float(1 / (1 + np.exp(-(f.mean((1, 2)) @ params["w"] + params["bias"]))))
        conf = s if s >= t else 1 - s
        m = np.maximum(
            0, (f * params["w"][:, None, None]).mean(0) * (1 if s >= t else -1)
        )
        heat = cv2.addWeighted(
            a,
            0.4,
            cv2.applyColorMap(
                cv2.resize((255 * m / max(m.max(), 1e-9)).astype("uint8"), (w, h)),
                cv2.COLORMAP_JET,
            ),
            0.6,
            0,
        )
        version = "D03 · ResNet50"
    measurement = x["measure"]
    if x.get("gauge"):
        im = image(x["gauge"])
        if im.shape[1] > im.shape[0]:
            im = cv2.rotate(im, cv2.ROTATE_90_CLOCKWISE)
        c = json.loads(Path("models/public_camera.json").read_text())
        data, view = measure(
            im, c, "length", [740, 535, 275, 375], True, 85.6, 85.5, 85.7
        )
        measurement = dict(
            value=data["measured_mm"],
            calibration_proxy_mm=data["calibration_proxy_mm"],
            manual_review=data["manual_review"],
            lo=85.5,
            hi=85.7,
            source="03-1 独立标定卡教学工位",
            view=pack(view),
        )
    return dict(
        version=version,
        device=device,
        status="NG" if s >= t else "OK",
        score=s,
        confidence=conf,
        threshold=t,
        boxes=boxes,
        heat=pack(heat),
        size=[w, h],
        measure=measurement,
    )
