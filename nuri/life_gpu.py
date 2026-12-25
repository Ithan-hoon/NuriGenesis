"""주민의 눈과 코를 PyTorch로 (그래픽카드에서) 계산한다.

`life.py`의 `Life._sense`에서 눈(식물, 다른 주민, 높낮이, 물, 식물의 색, 주검)과 `Life._smell`(코)을 그대로 옮겨 적은 것이다.
규칙은 하나도 다르지 않아야 한다. 주민과 세계의 상태는 NumPy로 남아 있고, 턴마다 필요한 것만 올려서 계산한 뒤 내린다.
쓰는 법: `life.gpu = SenseGPU(life)` 하면 `Life._sense`가 이것을 쓴다. `life.gpu = None`이면 원래대로.

`life.py`의 눈과 코를 바꾸면 여기도 같이 바꾼다. `check_life_gpu.py`로 두 판을 견준다.
"""

from __future__ import annotations

import numpy as np
import torch

from . import life as L

F64 = torch.float64


class SenseGPU:
    def __init__(self, life, device: str | None = None):
        self.dev = dev = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        p, cfg = life.p, life.cfg
        self.H, self.W = p.land.shape

        def f(a):
            return torch.from_numpy(np.ascontiguousarray(a, dtype=np.float64)).to(dev)

        def i(a):
            return torch.from_numpy(np.ascontiguousarray(a, dtype=np.int64)).to(dev)

        self.f = f
        self.eye_ox, self.eye_oy = i(L.EYE_OX), i(L.EYE_OY)
        self.eye_dist, self.eye_ang, self.face_ang = f(L.EYE_DIST), f(L.EYE_ANG), f(L.FACE_ANG)
        self.sm_ox, self.sm_oy, self.sm_dir, self.sm_d2 = i(L.SMELL_OX), i(L.SMELL_OY), i(L.SMELL_DIR), f(L.SMELL_D2)
        # 바뀌지 않는 세계의 것
        self.land = torch.from_numpy(np.ascontiguousarray(p.land)).to(dev).reshape(-1)
        self.ground = f(np.maximum(p.elev, 0.0)).reshape(-1)
        self.sea_depth = f(np.clip(-p.elev * cfg.sea_slope, 0.0, cfg.sea_depth)).reshape(-1)
        self.kinds = torch.arange(3, device=dev)

    def sense(self, life, body: np.ndarray):
        """(눈의 여섯 가지 (n, 25)씩: 식물, 다른 주민, 높낮이, 물, 식물의 색, 주검), 코 (n, 24), 썩는 냄새 (n, 8), 멀리서 오는 식물의 냄새 (n, 24). 눈은 밝기를 곱하기 전."""
        p, cfg, dev, f = life.p, life.cfg, self.dev, self.f
        H, W, n = self.H, self.W, life.n
        NE = L.N_EYE
        g = life.genome
        x = torch.from_numpy(life.x).to(dev)
        y = torch.from_numpy(life.y).to(dev)
        face = torch.from_numpy(life.face).to(dev)
        here = y * W + x
        bod = f(body)
        plant = f(p.plant).reshape(-1)
        carc = f(p.carcass).reshape(-1)
        rot = f(p.rot).reshape(-1)
        water = f(p.water).reshape(-1)
        gene = f(p.gene[..., 5:11]).reshape(-1, 6)  # 독의 양, 독의 종류, 냄새 셋, 색
        depth = torch.where(self.land, water, self.sea_depth)
        occ = torch.full((H * W,), -1, dtype=torch.int64, device=dev)
        occ[here] = torch.arange(n, device=dev)

        # ── 눈 (life.py의 eye_bins와 _sense) ──
        fov = torch.deg2rad(f(g[:, L.G_FOV]))[:, None]
        reach = torch.clamp(torch.sqrt(2.0 * cfg.eye_area / fov), min=1.0)
        rel = (self.eye_ang[None, :] - self.face_ang[face][:, None] + np.pi) % (2.0 * np.pi) - np.pi
        inside = (torch.abs(rel) <= fov / 2.0 + 1e-9) & (self.eye_dist[None, :] <= reach + 0.5)
        sect = torch.clamp(torch.floor((rel + fov / 2.0) / fov * L.N_SECT), 0, L.N_SECT - 1).to(torch.int64)
        ring = torch.clamp(torch.floor((self.eye_dist[None, :] - 0.5) / reach * L.N_RING), 0, L.N_RING - 1).to(torch.int64)
        bins = torch.where(inside, ring * L.N_SECT + sect, NE)  # 안 보이는 칸은 버리는 자리(맨 끝)로
        c = ((y[:, None] + self.eye_oy[None, :]) % H) * W + (x[:, None] + self.eye_ox[None, :]) % W

        def binsum(v):
            return torch.zeros((n, NE + 1), dtype=F64, device=dev).scatter_add_(1, bins, v)[:, :NE]

        count = torch.clamp(binsum(torch.ones(bins.shape, dtype=F64, device=dev)), min=1.0)
        pl = plant[c]
        e_plant = binsum(pl) / count
        e_hue = binsum(pl * (2.0 * gene[:, 5][c] - 1.0)) / torch.clamp(binsum(pl), min=1e-9)
        e_dead = binsum(carc[c] / L.FLESH)
        o = occ[c]
        e_others = binsum(torch.where(o >= 0, bod[torch.clamp(o, min=0)], 0.0))
        cliff = cfg.cliff * bod ** (-1.0 / 3.0)
        e_rise = torch.clamp(binsum((self.ground[c] - self.ground[here][:, None]) * p.scale / cliff[:, None]) / count, -1.0, 1.0)
        e_water = binsum(torch.clamp(depth[c] / 2.0, 0.0, 1.0)) / count

        # ── 코 (life.py의 _smell) ──
        c2 = ((y[:, None] + self.sm_oy[None, :]) % H) * W + (x[:, None] + self.sm_ox[None, :]) % W
        o = occ[c2]
        has = o >= 0
        j = torch.clamp(o, min=0)
        scent = f(life.scent(body))
        w = torch.where(has, scent[j] / self.sm_d2[None, :], 0.0)
        mark = torch.from_numpy(np.ascontiguousarray(g[:, L.G_MARK : L.G_MARK + L.N_MARK])).to(dev)  # 32비트 그대로 (life.py와 같게)
        far = torch.clamp(torch.abs(mark[:, None, :] - mark[j]).mean(dim=2) / np.float32(cfg.mark_far), 0.0, 1.0).to(F64)
        di = (self.sm_dir[None, :] - face[:, None]) % 8
        nose = f(g[:, L.G_NOSE])[:, None]

        def dirsum(v):
            return torch.zeros((n, 8), dtype=F64, device=dev).scatter_add_(1, di, v)

        meat = f(life.meat_smell(body))
        s = (carc[c2] / L.FLESH) ** (2.0 / 3.0) / self.sm_d2[None, :]
        r = rot[c2]
        s0 = (carc[here] / L.FLESH) ** (2.0 / 3.0) / 8.0
        r0 = rot[here]
        out = [dirsum(w), dirsum(w * far), dirsum(w * meat[j]) + dirsum(s * (1.0 - r)) + (s0 * (1.0 - r0))[:, None]]
        # 식물의 냄새 (planet.py의 plant_smell): 칸마다 한 번 계산해 두고 가져다 쓴다
        kind = torch.clamp(gene[:, 1].to(torch.int64), 0, 2)
        psmell = gene[:, 2:5] + (self.kinds[None, :] == kind[:, None]) * torch.clamp(gene[:, 0], 0.0, 1.0)[:, None]
        psmell = torch.clamp(psmell, 0.0, 1.0) * (plant > 0.02)[:, None]
        amt = plant[c2] / self.sm_d2[None, :]
        foot = psmell[here] * plant[here][:, None] / 8.0
        plant_far = torch.cat([torch.tanh(nose * (dirsum(psmell[:, q][c2] * amt) + foot[:, q : q + 1])) for q in range(3)], dim=1)
        rot_smell = torch.tanh(nose * (dirsum(s * r) + (s0 * r0)[:, None]))
        smell = torch.cat([torch.tanh(nose * v) for v in out], dim=1)

        packed = torch.cat([e_plant, e_others, e_rise, e_water, e_hue, e_dead, smell, rot_smell, plant_far], dim=1).cpu().numpy()
        cut = np.cumsum([NE, NE, NE, NE, NE, NE, 24, 8])
        return np.split(packed, cut, axis=1)
