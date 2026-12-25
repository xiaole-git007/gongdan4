"""Run with the work order 03-2 project as current directory."""

import sys, torch
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from src.predict import Detector, classify


class Pair(torch.nn.Module):
    def __init__(self):
        super().__init__()
        a, b = Detector("plain"), Detector("standard")
        self.a, self.b = a.net, b.net
        print("secondary threshold", float(b.t))

    def forward(self, x):
        return (
            classify(self.a, x, "plain").sigmoid(),
            classify(self.b, x, "standard").sigmoid(),
        )


model = Pair().cpu().eval()
x = torch.randn(1, 64, 496)
torch.onnx.export(
    model,
    x,
    str(Path(__file__).with_name("pump.onnx")),
    input_names=["mel"],
    output_names=["plain", "standard"],
    opset_version=17,
)
