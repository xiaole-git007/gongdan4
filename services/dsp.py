import numpy as np
import wave, io


def mel(x):
    frames = np.lib.stride_tricks.sliding_window_view(x, 512)[::320]
    power = np.abs(np.fft.rfft(frames * np.hanning(512), axis=1)) ** 2
    bins = 700 * (np.exp(np.linspace(0, np.log(1 + 8000 / 700), 66)) - 1)
    freqs = np.arange(257) * 16000 / 512
    tri = np.diff(bins)
    w = np.maximum(
        0,
        np.minimum(
            (freqs - bins[:-2, None]) / tri[:-1, None],
            (bins[2:, None] - freqs) / tri[1:, None],
        ),
    )
    return np.log(1e-8 + w @ power.T).astype("float32")
