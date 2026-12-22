"""세계를 그림(PNG)으로 뽑는다. 바깥 도구 없이 numpy와 zlib만 쓴다."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

import numpy as np


def save_png(path: str | Path, rgb: np.ndarray) -> None:
    """rgb: (높이, 너비, 3) uint8"""
    h, w, _ = rgb.shape
    raw = np.concatenate([np.zeros((h, 1), np.uint8), rgb.reshape(h, w * 3)], axis=1).tobytes()

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(png)


def mix(a, b, k):
    k = np.clip(k, 0.0, 1.0)[..., None]
    return a * (1 - k) + b * k


def col(*c):
    return np.array(c, dtype=float)


def ramp(v, stops):
    """v(0~1)를 색 계단으로. stops = [(위치, (r,g,b)), ...]"""
    v = np.clip(v, 0.0, 1.0)
    out = np.zeros(v.shape + (3,))
    for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
        k = np.clip((v - p0) / (p1 - p0), 0.0, 1.0)
        seg = (v >= p0) & (v <= p1)
        out[seg] = (col(*c0) * (1 - k[..., None]) + col(*c1) * k[..., None])[seg]
    return out


def shade(p) -> np.ndarray:
    """왼쪽 위에서 비추는 빛으로 높낮이를 드러낸다."""
    g = p.ground
    dx = np.roll(g, -1, 1) - np.roll(g, 1, 1)
    dy = np.roll(g, -1, 0) - np.roll(g, 1, 0)
    return np.clip(1.0 - 0.09 * (dx + dy), 0.55, 1.35)


def leaf(p) -> np.ndarray:
    """잎 색: 식물의 색 유전자대로 (0 = 누런빛, 0.5 = 풀빛, 1 = 푸른빛). 물 욕심이 크면 짙게."""
    g = p.gene
    c = ramp(g[..., 10], [(0.0, (196, 150, 40)), (0.5, (50, 132, 52)), (1.0, (40, 118, 150))])  # 식물의 색 유전자 (주민 눈에 보이는 것과 같다)
    return c * (1.15 - 0.45 * g[..., 2])[..., None]


def kinds(p) -> np.ndarray:
    """식물의 유전자를 그대로 색으로: 빨강 = 좋아하는 기온, 초록 = 물 욕심, 파랑 = 견디는 폭. 식물이 없으면 어둡게."""
    g = p.gene
    c = np.stack([(g[..., 0] + 10.0) / 45.0, g[..., 2], (g[..., 1] - 3.0) / 16.0], axis=-1)
    c = 40.0 + 215.0 * np.clip(c, 0.0, 1.0)
    bare = np.where(p.land[..., None], col(34, 30, 28), col(12, 18, 34))
    return np.where((p.plant > 0.02)[..., None], c, bare)


def view(p) -> np.ndarray:
    """위에서 내려다본 모습: 바다, 흙, 풀, 바위, 물, 눈."""
    e = p.elev
    sea = mix(col(42, 94, 160), col(12, 32, 84), -e * 1.6)
    sea = mix(sea, col(214, 230, 240), (-p.temp - 6.0) / 8.0)  # 얼어붙은 바다
    dry = mix(col(205, 180, 130), col(120, 96, 68), p.soil * 1.3)  # 마른 흙 → 젖은 흙
    ground = mix(dry, col(128, 122, 116), (e - 0.45) / 0.3)  # 높은 곳은 바위
    ground = mix(ground, leaf(p), p.plant * 1.15)
    ground = ground * shade(p)[..., None]
    wd = np.clip(p.water, 0, None)
    ground = mix(ground, col(58, 128, 196), 0.3 * np.clip(wd / 0.1, 0, 1) + 0.7 * np.clip((wd - 0.3) / 1.2, 0, 1))  # 얕은 물은 옅게, 깊은 물만 진하게
    ground = mix(ground, col(246, 248, 252), np.sqrt(np.clip(p.snow, 0, None)) * 1.3)
    sea = mix(sea, leaf(p) * 0.75, np.where(p.land, 0.0, p.plant) * 0.9)  # 해초
    img = np.where(p.land[..., None], ground, sea)
    c = getattr(p, "carcass", None)
    if c is not None:  # 주검: 신선하면 붉게, 썩으면 거무스름하게
        img = mix(img, mix(col(190, 60, 60), col(70, 60, 50), p.rot), np.clip(c / 10.0, 0.0, 0.85))
    return img


def heat(p) -> np.ndarray:
    """기온: -30도(보라) ~ 0도(흰색) ~ 35도(빨강)"""
    stops = [(0.0, (70, 30, 120)), (0.3, (60, 110, 220)), (0.46, (235, 240, 250)), (0.62, (120, 200, 110)), (0.8, (250, 215, 80)), (1.0, (200, 40, 30))]
    img = ramp((p.temp + 30.0) / 65.0, stops)
    return img * np.where(p.land, 1.0, 0.72)[..., None]


def terrain(p) -> np.ndarray:
    """높낮이와 걷기 어려움: 바다(파랑), 평지(연두), 비탈(노랑), 가파른 곳(주황), 못 가는 곳(빨강)"""
    e = p.elev
    img = ramp(np.clip(e, 0, 1), [(0.0, (190, 210, 150)), (0.3, (170, 160, 110)), (0.7, (130, 110, 100)), (1.0, (245, 245, 245))])
    img = img * shade(p)[..., None]
    img = mix(img, col(240, 150, 40), (p.slope - 0.02) / 0.04 * 0.7)
    img = mix(img, col(210, 30, 30), (p.slope > 0.07) * 1.0)
    sea = mix(col(120, 170, 220), col(10, 30, 90), -e * 2.0)
    return np.where(p.land[..., None], img, sea)


def rainmap(p, acc) -> np.ndarray:
    """한 해 동안 내린 비: 메마름(모래색) ~ 많음(파랑)"""
    v = acc / max(np.quantile(acc[p.land], 0.98), 1e-9)
    img = ramp(v, [(0.0, (225, 200, 150)), (0.25, (190, 210, 140)), (0.6, (70, 160, 150)), (1.0, (30, 60, 170))])
    return np.where(p.land[..., None], img, col(30, 40, 70))


def grid(tiles: list[np.ndarray], cols: int, gap: int = 6) -> np.ndarray:
    h, w, _ = tiles[0].shape
    rows = (len(tiles) + cols - 1) // cols
    out = np.full((rows * h + (rows + 1) * gap, cols * w + (cols + 1) * gap, 3), 18.0)
    for i, t in enumerate(tiles):
        r, c = divmod(i, cols)
        y, x = gap + r * (h + gap), gap + c * (w + gap)
        out[y : y + h, x : x + w] = t
    return out


def to_u8(img, scale: int = 1) -> np.ndarray:
    a = np.clip(img, 0, 255).astype(np.uint8)
    return a.repeat(scale, 0).repeat(scale, 1) if scale > 1 else a
