"""Find the rhythm of a guitar riff in a recording: note attacks, placed on the 16th-note grid."""
import math

import numpy as np

FRAME = 1024
HOP = 256
MIN_GAP_S = 0.05       # attacks closer than this are one attack
SILENCE_RMS = 0.002    # recordings quieter than this (overall) have no riff in them
NUDGE_CONCENTRATION = 0.6  # how consistent the timing must be before a constant delay is corrected
NUDGE_MIN_STEPS = 0.08


def detect_onsets(samples: np.ndarray, sr: int) -> list[tuple[float, float]]:
    """(time in seconds, strength 0-1) of each note attack, using a log-compressed spectral flux."""
    x = np.asarray(samples, dtype=np.float32)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if len(x) < FRAME * 2 or float(np.sqrt(np.mean(x ** 2))) < SILENCE_RMS:
        return []
    n_frames = 1 + (len(x) - FRAME) // HOP
    idx = np.arange(FRAME)[None, :] + HOP * np.arange(n_frames)[:, None]
    mag = np.abs(np.fft.rfft(x[idx] * np.hanning(FRAME), axis=1))
    logmag = np.log1p(mag * 20.0)
    flux = np.maximum(0.0, np.diff(logmag, axis=0)).sum(axis=1)
    flux = np.concatenate([[0.0], flux])
    if flux.max() <= 0:
        return []
    med = float(np.median(flux))
    mad = float(np.median(np.abs(flux - med)))
    threshold = max(0.12 * float(flux.max()), med + 4.0 * mad)
    width = 3
    peaks = []
    for t in range(width, n_frames - width):
        v = flux[t]
        if v >= threshold and v == flux[t - width:t + width + 1].max():
            peaks.append(t)
    onsets: list[tuple[float, float]] = []
    top = float(flux.max())
    for t in peaks:
        when = (t * HOP + FRAME / 4) / sr
        if onsets and when - onsets[-1][0] < MIN_GAP_S:
            if flux[t] / top > onsets[-1][1]:
                onsets[-1] = (when, flux[t] / top)
            continue
        onsets.append((when, flux[t] / top))
    return onsets


def _latency_in_steps(positions: list[float], weights: list[float]) -> float:
    """Constant delay (in 16ths, -0.5..0.5) if the playing sits consistently off the grid, else 0."""
    angles = [2 * math.pi * p for p in positions]
    c = sum(w * math.cos(a) for w, a in zip(weights, angles))
    s = sum(w * math.sin(a) for w, a in zip(weights, angles))
    total = sum(weights)
    if total <= 0 or math.hypot(c, s) / total < NUDGE_CONCENTRATION:
        return 0.0
    offset = math.atan2(s, c) / (2 * math.pi)
    return offset if abs(offset) >= NUDGE_MIN_STEPS else 0.0


def riff_strengths(onsets: list[tuple[float, float]], bpm: float, bars: int, start: float = 0.0) -> tuple[float, ...]:
    """Strength (0-1) of the riff at each 16th step of `bars` bars, counting from `start` seconds."""
    step_s = 60.0 / bpm / 4
    n = bars * 16
    pos = [((t - start) / step_s, v) for t, v in onsets if t >= start - step_s]
    pos = [(p, v) for p, v in pos if -0.5 <= p < n + 0.5]
    out = [0.0] * n
    if not pos:
        return tuple(out)
    shift = _latency_in_steps([p for p, _ in pos], [v for _, v in pos])
    for p, v in pos:
        i = round(p - shift)
        if 0 <= i < n:
            out[i] = max(out[i], float(v))
    peak = max(out)
    return tuple(v / peak for v in out) if peak > 0 else tuple(out)
