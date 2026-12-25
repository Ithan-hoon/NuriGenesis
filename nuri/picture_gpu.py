"""기록에 넣는 그림 석 장 (지도, 기온, 식물의 종류)을 PyTorch로 그린다.

`picture.py`의 `view`, `heat`, `kinds`를 그대로 옮겨 적은 것이다 (색과 식이 같아야 한다). 512에서 지도 한 장을 그리는 데 NumPy로는 0.18초가 들어서 옮겼다.
`picture.py`의 이 셋을 바꾸면 여기도 같이 바꾼다.
"""

from __future__ import annotations

import numpy as np
import torch

F64 = torch.float64


class Painter:
    def __init__(self, planet, device):
        self.dev = dev = torch.device(device)
        self.land = torch.from_numpy(np.ascontiguousarray(planet.land)).to(dev)
        self.elev = self._up(planet.elev)
        g = self._up(planet.ground)
        dx = torch.roll(g, -1, 1) - torch.roll(g, 1, 1)
        dy = torch.roll(g, -1, 0) - torch.roll(g, 1, 0)
        self.shade = torch.clamp(1.0 - 0.09 * (dx + dy), 0.55, 1.35)[..., None]  # 왼쪽 위에서 비추는 빛 (땅은 바뀌지 않는다)

    def _up(self, a):
        return torch.from_numpy(np.ascontiguousarray(a, dtype=np.float64)).to(self.dev)

    def col(self, *c):
        return torch.tensor(c, dtype=F64, device=self.dev)

    def mix(self, a, b, k):
        k = torch.clamp(k, 0.0, 1.0)[..., None]
        return a * (1 - k) + b * k

    def ramp(self, v, stops):
        v = torch.clamp(v, 0.0, 1.0)
        out = torch.zeros(v.shape + (3,), dtype=F64, device=self.dev)
        for (p0, c0), (p1, c1) in zip(stops, stops[1:]):
            k = torch.clamp((v - p0) / (p1 - p0), 0.0, 1.0)[..., None]
            seg = ((v >= p0) & (v <= p1))[..., None]
            out = torch.where(seg, self.col(*c0) * (1 - k) + self.col(*c1) * k, out)
        return out

    def frames(self, p):
        """(지도, 기온, 식물의 종류) — 각각 (높이, 너비, 3) uint8, `picture.to_u8`을 거친 것과 같다."""
        col, mix = self.col, self.mix
        land, e = self.land, self.elev
        landc = land[..., None]
        plant, soil, water, snow, temp = (self._up(getattr(p, k)) for k in ("plant", "soil", "water", "snow", "temp"))
        g = self._up(p.gene[..., (0, 1, 2, 10)])  # 좋아하는 기온, 견디는 폭, 물 욕심, 색
        leaf = self.ramp(g[..., 3], [(0.0, (196, 150, 40)), (0.5, (50, 132, 52)), (1.0, (40, 118, 150))]) * (1.15 - 0.45 * g[..., 2])[..., None]

        # view
        sea = mix(col(42, 94, 160), col(12, 32, 84), -e * 1.6)
        sea = mix(sea, col(214, 230, 240), (-temp - 6.0) / 8.0)
        dry = mix(col(205, 180, 130), col(120, 96, 68), soil * 1.3)
        ground = mix(dry, col(128, 122, 116), (e - 0.45) / 0.3)
        ground = mix(ground, leaf, plant * 1.15)
        ground = ground * self.shade
        wd = torch.clamp(water, min=0.0)
        ground = mix(ground, col(58, 128, 196), 0.3 * torch.clamp(wd / 0.1, 0, 1) + 0.7 * torch.clamp((wd - 0.3) / 1.2, 0, 1))
        ground = mix(ground, col(246, 248, 252), torch.sqrt(torch.clamp(snow, min=0.0)) * 1.3)
        sea = mix(sea, leaf * 0.75, torch.where(land, 0.0, plant) * 0.9)
        view = torch.where(landc, ground, sea)
        c = getattr(p, "carcass", None)
        if c is not None:
            view = mix(view, mix(col(190, 60, 60), col(70, 60, 50), self._up(p.rot)), torch.clamp(self._up(c) / 10.0, 0.0, 0.85))

        # heat
        stops = [(0.0, (70, 30, 120)), (0.3, (60, 110, 220)), (0.46, (235, 240, 250)), (0.62, (120, 200, 110)), (0.8, (250, 215, 80)), (1.0, (200, 40, 30))]
        heat = self.ramp((temp + 30.0) / 65.0, stops) * (land.to(F64) + (1.0 - land.to(F64)) * 0.72)[..., None]

        # kinds
        k = torch.stack([(g[..., 0] + 10.0) / 45.0, g[..., 2], (g[..., 1] - 3.0) / 16.0], dim=-1)
        k = 40.0 + 215.0 * torch.clamp(k, 0.0, 1.0)
        bare = torch.where(landc, col(34, 30, 28), col(12, 18, 34))
        kinds = torch.where((plant > 0.02)[..., None], k, bare)

        out = torch.stack([view, heat, kinds]).clamp(0, 255).to(torch.uint8).cpu().numpy()
        return out[0], out[1], out[2]
