from pathlib import Path
import os, sys, subprocess, time, webbrowser, urllib.request

os.chdir(Path(__file__).parent)
Path("runtime").mkdir(exist_ok=True)


def online(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


if __name__ == "__main__":
    for port, role in enumerate(
        [
            "backend",
            "visual-service",
            "audio-service",
            "fusion-service",
            "diagnosis-agent",
        ],
        8400,
    ):
        if role == "backend" and "--models" in sys.argv:
            continue
        if online(port):
            continue
        target = "backend.app:app" if not port - 8400 else "services.server:app"
        with open("runtime/" + role + ".log", "ab") as f:
            subprocess.Popen(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    "-m",
                    "uvicorn",
                    target,
                    "--port",
                    str(port),
                    "--host",
                    "127.0.0.1",
                ],
                env=dict(
                    os.environ,
                    ROLE=role,
                    PYTHONUTF8="1",
                    YOLO_CONFIG_DIR=str(Path("runtime").resolve()),
                ),
                stdout=f,
                stderr=f,
                stdin=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
    if len(sys.argv) == 1:
        for _ in range(90):
            if all(online(i) for i in range(8400, 8405)):
                webbrowser.open("http://127.0.0.1:8400/")
                break
            time.sleep(1)
