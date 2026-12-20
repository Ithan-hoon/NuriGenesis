"""약육강식 실험: "옆 칸에 있는 주민을 입에 넣기"라는 선택지가 있을 때, 풀이 모자라면 서로 먹는가.

코어는 건드리지 않는다. 이 파일 안에서만 행동 8개(방향별 "옆 칸의 것을 입에 넣기")를 더한다.
규칙은 전부 이 실험용 잠정값이고 설계 문서에 확정된 것이 아니다.

  - 행동 11~18: 방향 d의 옆 칸에 주민이 있으면 그 주민의 에너지를 최대 bite만큼 가져온다.
    아무도 없으면 아무 일도 없다 (비용만 든다). 옆 칸의 풀은 못 먹는다.
  - 에너지가 0이 된 주민은 죽는다 ("먹혀 죽음"으로 따로 센다).
  - 한 주민을 여럿이 물면 에너지 많은 쪽부터 (같으면 id 작은 쪽).

순서: 풍요(기본 풀 재생)로 진화 → 그 세계를 그대로 두고 풀 재생만 줄여서 이어 돌림(창세 보충 끔).

실행) .venv\\Scripts\\python -m experiments.predation
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

import nuri.core as core

N_BASE = 11
N_ACT = N_BASE + 8
A_BITE0 = N_BASE

# 코어의 뇌 크기를 이 프로세스 안에서만 늘린다.
core.N_ACTIONS = N_ACT
core.N_PARAMS = core.N_IN * core.N_HID + core.N_HID + core.N_HID * N_ACT + N_ACT

from nuri.core import A_MOUTH, A_REPRO, DIAGONAL, DIRS, Config, World  # noqa: E402


class PredWorld(World):
    bite_enabled = True  # False면 무는 행동은 아무 효과 없는 헛동작 (비교용)

    def reset_counters(self) -> None:
        self.c = dict(
            obs=0, bite_try=0, bite_hit=0, nb_occ=0.0, meat=0.0, grass=0.0,
            kills=0, starve=0, age=0, births=0, spawned=0, pop_sum=0, steps=0,
        )

    def step(self) -> dict:  # 코어의 step에 "옆 주민 입에 넣기"만 끼워 넣은 것
        cfg = self.cfg
        W, H = cfg.width, cfg.height
        c = self.c
        if self.n > 0:
            occ = self._occupancy()
            action = self._think(self._sense(occ))
            self.last_action = np.minimum(action, 255).astype(np.uint8)
            c["obs"] += self.n

            self.age += 1
            self.energy -= cfg.cost_base

            movers = np.flatnonzero(action < 8)
            if len(movers):
                d = action[movers]
                self.energy[movers] -= cfg.cost_move * np.where(DIAGONAL[d], cfg.diag_factor, 1.0)
                tx = (self.x[movers] + DIRS[d, 0]) % W
                ty = (self.y[movers] + DIRS[d, 1]) % H
                ok = occ[ty, tx] < 0
                if ok.any():
                    winners, cells = self._resolve(movers[ok], (ty * W + tx)[ok])
                    self.x[winners] = cells % W
                    self.y[winners] = cells // W

            # 옆 칸의 주민을 입에 넣기
            eaten = np.zeros(self.n, dtype=bool)
            biters = np.flatnonzero(action >= A_BITE0)
            if len(biters):
                self.energy[biters] -= cfg.cost_mouth
                d = action[biters] - A_BITE0
                occ2 = self._occupancy()
                tx = (self.x[biters] + DIRS[d, 0]) % W
                ty = (self.y[biters] + DIRS[d, 1]) % H
                victim = occ2[ty, tx]
                hit = victim >= 0
                c["bite_try"] += len(biters)
                c["bite_hit"] += int(hit.sum())
                nx = (self.x[biters][:, None] + DIRS[:, 0]) % W
                ny = (self.y[biters][:, None] + DIRS[:, 1]) % H
                c["nb_occ"] += float((occ2[ny, nx] >= 0).mean(axis=1).sum())
                if self.bite_enabled and hit.any():
                    b, v = biters[hit], victim[hit]
                    order = np.lexsort((self.ids[b], -self.energy[b]))
                    for i in order:
                        bi, vi = b[i], v[i]
                        if self.energy[vi] <= 0 or self.energy[bi] <= 0:
                            continue
                        take = min(self.energy[vi], cfg.bite)
                        self.energy[vi] -= take
                        self.energy[bi] += take
                        c["meat"] += take
                        if self.energy[vi] <= 0:
                            eaten[vi] = True

            eaters = np.flatnonzero(action == A_MOUTH)
            if len(eaters):
                ex, ey = self.x[eaters], self.y[eaters]
                gain = np.minimum(self.grass[ey, ex], cfg.bite)
                self.grass[ey, ex] -= gain
                self.energy[eaters] += gain - cfg.cost_mouth
                c["grass"] += float(gain.sum())
            np.minimum(self.energy, cfg.max_energy, out=self.energy)

            parents = np.flatnonzero((action == A_REPRO) & (self.energy > cfg.cost_repro))
            if len(parents):
                self.energy[parents] -= cfg.cost_repro
                d = self.rng.integers(0, 8, size=len(parents))
                tx = (self.x[parents] + DIRS[d, 0]) % W
                ty = (self.y[parents] + DIRS[d, 1]) % H
                occ = self._occupancy()
                ok = occ[ty, tx] < 0
                if ok.any():
                    winners, cells = self._resolve(parents[ok], (ty * W + tx)[ok])
                    give = self.energy[winners] * cfg.child_frac
                    self.energy[winners] -= give
                    noise = self.rng.standard_normal((len(winners), core.N_PARAMS)) * cfg.mut_sigma
                    self._append(cells % W, cells // W, give, self.gen[winners] + 1,
                                 self.genome[winners] + noise.astype(np.float32))
                    c["births"] += len(winners)
                    eaten = np.concatenate([eaten, np.zeros(len(winners), dtype=bool)])

            dead = self.energy <= 0
            old = (self.age >= cfg.max_age) & ~dead
            c["kills"] += int((dead & eaten).sum())
            c["starve"] += int((dead & ~eaten).sum())
            c["age"] += int(old.sum())
            keep = ~(dead | old)
            if not keep.all():
                for key in ("ids", "x", "y", "energy", "age", "gen", "genome", "last_action"):
                    setattr(self, key, getattr(self, key)[keep])

        np.minimum(self.grass + cfg.grass_regrow, cfg.grass_max, out=self.grass)
        if cfg.min_pop > 0 and self.n < cfg.min_pop:
            c["spawned"] += self._spawn_random(cfg.min_pop - self.n)
        self.step_count += 1
        c["pop_sum"] += self.n
        c["steps"] += 1
        return {"pop": self.n}

    def report(self) -> dict:
        c = self.c
        obs, tries, deaths = max(c["obs"], 1), max(c["bite_try"], 1), max(c["kills"] + c["starve"] + c["age"], 1)
        food = max(c["meat"] + c["grass"], 1e-9)
        return {
            "pop": c["pop_sum"] / max(c["steps"], 1),
            "bite_share": c["bite_try"] / obs,          # 전체 행동 중 "옆 주민 입에 넣기" 비율
            "hit_rate": c["bite_hit"] / tries,          # 물었을 때 실제로 누가 있던 비율
            "chance_hit": c["nb_occ"] / tries,          # 아무 방향이나 물었다면 맞았을 비율
            "meat_share": c["meat"] / food,             # 먹은 것 중 다른 주민에게서 온 비율
            "killed_share": c["kills"] / deaths,        # 죽음 중 먹혀 죽은 비율
            "kills": c["kills"], "starve": c["starve"], "age": c["age"],
            "births": c["births"], "spawned": c["spawned"],
            "max_gen": int(self.gen.max()) if self.n else 0,
        }


def run_phase(w: PredWorld, steps: int, window: int) -> dict:
    """steps만큼 돌리고 마지막 window 스텝의 통계를 돌려준다."""
    w.reset_counters()
    for i in range(steps):
        if i == steps - window:
            w.reset_counters()
        w.step()
        if w.n == 0:
            return {"extinct_at": i + 1}
    return w.report()


def fmt(r: dict) -> str:
    if "extinct_at" in r:
        return f"멸종 (기근 {r['extinct_at']}스텝째)"
    return (
        f"인구 {r['pop']:5.0f}  물기 {r['bite_share']*100:4.1f}%  적중 {r['hit_rate']*100:4.1f}% "
        f"(찍으면 {r['chance_hit']*100:4.1f}%)  먹은 것 중 고기 {r['meat_share']*100:4.1f}%  "
        f"죽음 중 먹힘 {r['killed_share']*100:4.1f}%  보충 {r['spawned']}"
    )


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", nargs="*", type=int, default=[1, 2, 3])
    p.add_argument("--rich-steps", type=int, default=20000)
    p.add_argument("--famine-steps", type=int, default=15000)
    p.add_argument("--regrow", nargs="*", type=float, default=[0.04, 0.02, 0.01, 0.005])
    p.add_argument("--window", type=int, default=5000)
    p.add_argument("--out", default="runs/predation")
    args = p.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    result = {}
    for seed in args.seeds:
        w = PredWorld(Config(seed=seed))
        r = run_phase(w, args.rich_steps, args.window)
        ckpt = out / f"rich_seed{seed}.npz"
        w.save(ckpt)
        result[f"seed{seed}"] = {"rich": r, "famine": {}}
        print(f"seed {seed} 풍요(재생 0.04) {args.rich_steps}스텝: {fmt(r)}", flush=True)
        for g in args.regrow:
            w = PredWorld.load(ckpt)
            w.cfg.grass_regrow = g
            w.cfg.min_pop = 0
            r = run_phase(w, args.famine_steps, args.window)
            result[f"seed{seed}"]["famine"][str(g)] = r
            print(f"   이어서 재생 {g:<5}: {fmt(r)}", flush=True)
    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"저장: {out / 'result.json'}")


if __name__ == "__main__":
    main()
