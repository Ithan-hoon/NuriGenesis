"""세계의 한 스텝을 PyTorch로 (그래픽카드에서) 계산한다.

`planet.py`의 `Planet.step()`을 그대로 옮겨 적은 것이다. 규칙은 하나도 다르지 않아야 한다.
- 숫자는 64비트 그대로 (32비트로 하면 물 흐르기의 결과가 달라진다).
- 난수는 `Planet`의 NumPy 난수를 같은 순서로 뽑아 올려 보낸다. 그래서 같은 케이스는 CPU 판과 같은 길을 간다
  (끝자리의 반올림 차이는 남는다).
- 세계의 상태는 `Planet`에 NumPy로 남아 있다. `push()`로 올리고 `pull()`로 내린다.
  세계만 돌릴 때는 `run(n)` (올리고, n번 돌리고, 내린다).

`planet.py`의 규칙을 바꾸면 여기도 같이 바꾼다. `check_planet_gpu.py`로 두 판을 견준다.
"""

from __future__ import annotations

import numpy as np
import torch

from .planet import N8, Planet

STATE = ("water", "snow", "soil", "plant", "gene", "seed", "root", "nutr")  # 올리는 것 (주민이 건드릴 수 있는 것 포함)
DERIVED = ("temp", "rain", "cloud")  # 스텝마다 새로 계산해 내리기만 하는 것


def _roll(a, s):
    return torch.roll(a, shifts=(int(s[0]), int(s[1])), dims=(0, 1))


def _nbr_mean(a):
    out = _roll(a, N8[0])
    for s in N8[1:]:
        out = out + _roll(a, s)
    return out / len(N8)


class PlanetGPU:
    def __init__(self, planet: Planet, device: str | None = None):
        self.p = planet
        self.dev = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        p, cfg = planet, planet.cfg
        if not hasattr(p, "root"):
            p.root = np.zeros(p.land.shape)
        p.wake_sea()
        f = self._up
        self.land_b = torch.from_numpy(np.ascontiguousarray(p.land)).to(self.dev)
        self.shallow = torch.from_numpy(np.ascontiguousarray(p.shallow)).to(self.dev)
        self.grow = torch.from_numpy(np.ascontiguousarray(p.grow)).to(self.dev)
        self.land = self.land_b.to(torch.float64)
        self.sh = self.shallow.to(torch.float64)
        self.n_sh = max(float(p.shallow.sum()), 1.0)
        self.n_land = max(float(p.land.sum()), 1.0)
        self.lat, self.elev, self.coast, self.ground, self.light = f(p.lat), f(p.elev), f(p.coast), f(p.ground), f(p.light)
        self.cloud_a, self.cloud_b, self.temp_noise = f(p._cloud_a), f(p._cloud_b), f(p._temp_noise)
        # 스텝마다 바뀌지 않는 것은 미리 계산해 둔다
        self.damp = self.land + (1.0 - self.land) * cfg.sea_damp  # 땅 1, 바다 sea_damp (64비트로)
        self.base = cfg.t_equator - (cfg.t_equator - cfg.t_pole) * torch.abs(self.lat) ** 1.5
        self.amp = cfg.season_amp * self.lat * self.damp
        self.high = cfg.lapse * torch.clamp(self.elev, min=0.0)
        self.near_sea = 0.25 + 0.75 * torch.exp(-self.coast / (cfg.coast_reach * p.scale))
        self.mount = 1.0 + 1.2 * torch.clamp(self.elev, min=0.0)
        self.mut = torch.tensor((cfg.mut_temp, cfg.mut_width, cfg.mut_thirst, cfg.mut_dorm, cfg.mut_aqua, cfg.mut_tox, cfg.mut_toxkind, cfg.mut_scent, cfg.mut_scent, cfg.mut_scent, cfg.mut_color), dtype=torch.float64, device=self.dev)
        self.g_lo = torch.tensor((-15.0, 3.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0), dtype=torch.float64, device=self.dev)
        self.g_hi = torch.tensor((42.0, 22.0, 1.0, 1.0, 1.0, 1.0, 2.999, 1.0, 1.0, 1.0, 1.0), dtype=torch.float64, device=self.dev)
        H, W = p.land.shape
        self.rows = torch.arange(H, device=self.dev)[:, None]
        self.cols = torch.arange(W, device=self.dev)[None, :]
        self.push()
        self._climate()

    def _up(self, a) -> torch.Tensor:
        return torch.from_numpy(np.ascontiguousarray(a, dtype=np.float64)).to(self.dev)

    def push(self) -> None:
        """세계의 상태를 올린다 (주민이 풀을 뜯는 것 같은 바깥의 변화가 여기서 들어온다)."""
        for k in STATE:
            setattr(self, k, self._up(getattr(self.p, k)))
        self.deep = torch.tensor(float(getattr(self.p, "deep", 0.0)), dtype=torch.float64, device=self.dev)

    def pull(self) -> None:
        """계산한 상태를 `Planet`에 내린다."""
        for k in STATE + DERIVED:
            setattr(self.p, k, getattr(self, k).cpu().numpy())
        self.p.deep = float(self.deep)

    def run(self, n: int) -> None:
        self.push()
        for _ in range(n):
            self.step()
        self.pull()

    # ── planet.py의 _climate ─────────────────────────────
    def _climate(self) -> None:
        p, cfg = self.p, self.p.cfg
        s, k, t = p.season(), p.scale, p.t
        a = _roll(self.cloud_a, (int(t * k / 23), int(t * k / 6)))
        b = _roll(self.cloud_b, (-int(t * k / 17), -int(t * k / 11)))
        cloud = (a + b) / 1.414
        self.cloud = cloud
        tn = torch.roll(self.temp_noise, shifts=int(t * k / 9), dims=1)
        temp = self.base + self.amp * s - self.high + cfg.weather_temp * tn - 1.5 * torch.clamp(cloud, 0.0, 2.0)
        self.temp = temp + 0.5 * getattr(cfg, "night_cool", 0.0) * p.sun() * self.damp
        ls = self.lat - 0.12 * s
        band = 0.07 + 1.0 * torch.exp(-((ls / 0.17) ** 2)) + 0.6 * torch.exp(-(((torch.abs(ls) - 0.58) / 0.15) ** 2))
        storm = torch.clamp((cloud - 0.35) * 2.2, 0.0, 3.0)
        self.rain = cfg.rain * band * self.near_sea * self.mount * storm

    # ── planet.py의 step ─────────────────────────────────
    def step(self) -> None:
        p, cfg = self.p, self.p.cfg
        p.t += 1
        self._climate()
        land, T = self.land, self.temp
        warm = torch.clamp(T, min=0.0) / 25.0

        rain = self.rain * land
        cold = T < 0.0
        zero = torch.zeros_like(rain)
        snow = self.snow + torch.where(cold, rain, zero)
        water = self.water + torch.where(cold, zero, rain)
        melt = torch.minimum(snow, cfg.melt * torch.clamp(T, min=0.0))
        snow = snow - melt
        water = water + melt

        for _ in range(p.flow_steps):
            surf = self.ground + water
            diffs = [torch.clamp(surf - _roll(surf, s), min=0.0) for s in N8]
            steep = [df**3 for df in diffs]
            total = steep[0]
            for st in steep[1:]:
                total = total + st
            big = diffs[0]
            for df in diffs[1:]:
                big = torch.maximum(big, df)
            out = torch.minimum(water, 0.5 * big)
            ok = total > 0
            share = torch.where(ok, out / torch.where(ok, total, torch.ones_like(total)), zero)
            water = water - out
            for s, df in zip(N8, steep):
                water = water + _roll(share * df, (-s[0], -s[1]))
            water = water * land

        wet = water > 0.02
        loss = torch.minimum(water, cfg.evap * warm + cfg.seep)
        water = water - loss

        soil = self.soil + cfg.soil_gain * torch.where(cold, zero, rain) + cfg.soil_gain * melt * 0.5
        soil = torch.where(wet, torch.clamp(soil, min=0.9), soil)
        soil = soil + 0.05 * (_nbr_mean(soil) - soil)
        soil = soil - cfg.soil_dry * (0.35 + warm)
        self.soil = torch.clamp(soil, 0.0, 1.0) * land
        self.snow, self.water = snow, water

        if p.t % cfg.plant_every == 0:
            self._plants(cfg.plant_every)

    # ── planet.py의 vigor ────────────────────────────────
    def vigor(self, gene):
        cfg = self.p.cfg
        soil = torch.where(self.shallow, 1.0, self.soil)
        topt, wid, th = gene[..., 0], torch.clamp(gene[..., 1], min=1.0), gene[..., 2]
        f_t = torch.exp(-(((self.temp - topt) / wid) ** 2)) * (9.0 / wid) ** cfg.width_cost
        f_m = torch.clamp((soil - (0.06 + 0.55 * th)) / 0.25, 0.0, 1.0)
        f_n = torch.clamp((self.nutr - (0.05 + 0.45 * th)) / 0.2, 0.0, 1.0)
        aqua = torch.clamp(gene[..., 4], 0.0, 1.0)
        f_w = torch.where(self.shallow, aqua * self.light, 1.0 - aqua)
        return f_w * f_t * f_m * f_n * (0.45 + 1.1 * th) * (1.0 - cfg.dorm_cost * gene[..., 3]) * (1.0 - cfg.tox_cost * torch.clamp(gene[..., 5], 0.0, 1.0))

    # ── planet.py의 _plants ──────────────────────────────
    def _plants(self, dt: int) -> None:
        p, cfg, rng = self.p, self.p.cfg, self.p.rng
        H, W = p.land.shape
        T, soil, b, g, root = self.temp, self.soil, self.plant, self.gene, self.root
        topt, wid, th = g[..., 0], g[..., 1], g[..., 2]
        zero = torch.zeros_like(b)
        have = (b > 0) | (root > 0.02)
        r = torch.where(have, self.vigor(g), zero)
        need = 0.06 + 0.55 * th
        stress = (
            (1.0 - torch.exp(-(((T - topt) / (1.7 * torch.clamp(wid, min=1.0))) ** 2)))
            + torch.clamp(1.0 - torch.where(self.shallow, 1.0, soil) / (0.6 * need), 0.0, 1.0)
            + torch.where(self.shallow, 1.0 - torch.clamp(g[..., 4], 0.0, 1.0), zero)
            + (self.snow > 0.3)
            + (self.water > 0.6) * 2.0
        )
        old = b
        b = b + dt * (cfg.plant_grow * r * torch.maximum(b, root) * (1.0 - b) - cfg.plant_die * b * torch.clamp(stress, 0.0, 3.0))
        b = torch.where(b < 0.004, zero, torch.clamp(b, 0.0, 1.0)) * self.grow

        lb, lr = getattr(cfg, "leak_bare", 1.0 - cfg.nutr_back), getattr(cfg, "leak_root", 1.0 - cfg.nutr_back)
        leak = self.land * (lb + (lr - lb) * root) + (1.0 - self.land) * (1.0 - cfg.nutr_back)
        deeper = (b > root).to(torch.float64)
        rate = deeper * getattr(cfg, "root_grow", 0.002) + (1.0 - deeper) * getattr(cfg, "root_die", 0.001)  # 64비트로
        root = torch.clamp(root + dt * rate * (b - root), 0.0, 1.0) * self.grow
        d = b - old
        take = cfg.nutr_body * torch.clamp(d, min=0.0)
        give = cfg.nutr_body * (1.0 - leak) * torch.clamp(-d, min=0.0)
        deep = self.deep
        rock = self.land * torch.clamp(1.0 - self.nutr, min=0.0) * (torch.clamp(deep, min=0.0) * (getattr(cfg, "uplift", 0.0005) * dt / self.n_land))
        deep = deep - rock.sum()
        nutr = self.nutr - take + give + rock
        washed = (cfg.nutr_body * leak * torch.clamp(-d, min=0.0) * self.land).sum()
        nutr = nutr + self.sh * (washed / self.n_sh)
        flow = torch.zeros_like(nutr)
        for s in N8:
            flow = flow + (_roll(nutr, s) - nutr) * _roll(self.sh, s)
        nutr = nutr + self.sh * (getattr(cfg, "sea_mix", 0.05) * dt / 8.0) * flow
        deep = deep + (cfg.nutr_body * leak * torch.clamp(-d, min=0.0) * self.sh).sum()
        uw, uc = getattr(cfg, "up_warm", 12.0), getattr(cfg, "up_cold", 2.0)
        rise = self.sh * torch.clamp((uw - self.temp) / (uw - uc), 0.0, 1.0) * (torch.clamp(deep, min=0.0) * (getattr(cfg, "up_rate", 0.0005) * dt / self.n_sh))
        nutr = nutr + rise
        deep = deep - rise.sum()
        b0 = b

        self.soil = torch.clamp(self.soil - dt * cfg.plant_drink * b * th, 0.0, 1.0)

        seed = self.seed + dt * cfg.seed_make * g[..., 3] * r * b
        seed = torch.clamp(seed * (1.0 - cfg.seed_rot * dt), 0.0, 1.0)
        sprout = (b <= 0) & (seed > 0.02) & (self.vigor(g) > 0.1)
        b = torch.where(sprout, 0.03, b)
        seed = torch.where(sprout, seed - 0.02, seed)
        p.sprouted = int(sprout.sum())

        # 난수는 CPU 판과 같은 순서로 뽑는다: 먼 씨, 방향 둘, 변이, 씨가 오는지, 밀어내는지
        far = torch.from_numpy(rng.random((H, W)) < cfg.seed_far).to(self.dev)
        dy_n, dx_n = rng.integers(-1, 2, (H, W)), rng.integers(-1, 2, (H, W))
        noise = self._up(rng.standard_normal((H, W, 11)))
        u_arrive, u_better = self._up(rng.random((H, W))), self._up(rng.random((H, W)))
        reach = torch.where(far, int(6 * p.scale), 1)
        dy = torch.from_numpy(dy_n).to(self.dev) * reach
        dx = torch.from_numpy(dx_n).to(self.dev) * reach
        sy = (self.rows + dy) % H
        sx = (self.cols + dx) % W
        src_b = b[sy, sx]
        cand = g[sy, sx] + noise * self.mut
        cand = torch.minimum(torch.maximum(cand, self.g_lo), self.g_hi)
        r_c = self.vigor(cand)
        arrive = self.grow & (src_b > 0) & ((dy != 0) | (dx != 0)) & (u_arrive < cfg.seed_rate * dt * src_b) & (r_c > 0.02)
        empty = (b <= 0) & (root <= 0.02)
        better = u_better < cfg.invade * torch.clamp(r_c - r, 0.0, 1.0)
        win = arrive & (empty | better)
        self.gene = torch.where(win[..., None], cand, g)
        self.plant = torch.where(win, torch.where(empty, 0.03, torch.clamp(0.5 * b, min=0.03)), b)
        self.seed = torch.where(win, zero, seed)
        self.root = torch.where(win, zero, root)
        d2 = self.plant - b0
        lost = cfg.nutr_body * leak * torch.clamp(-d2, min=0.0)
        nutr = nutr - cfg.nutr_body * torch.clamp(d2, min=0.0) + cfg.nutr_body * (1.0 - leak) * torch.clamp(-d2, min=0.0) + self.sh * ((lost * self.land).sum() / self.n_sh)
        deep = deep + (lost * self.sh).sum() + (nutr * (~self.grow)).sum()
        nutr = nutr * self.grow
        self.deep = deep + torch.clamp(nutr - 1.0, min=0.0).sum() - torch.clamp(-nutr, min=0.0).sum()
        self.nutr = torch.clamp(nutr, 0.0, 1.0)
