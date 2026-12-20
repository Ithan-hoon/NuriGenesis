"""약육강식 실험 2: 대상을 안 가리는 입 + 물린 걸 느끼는 감각 + 육식·초식 유전자.

코어는 건드리지 않는다. 규칙은 전부 이 실험용 잠정값이다.

  - 입에 넣기: 발밑 또는 주변 8칸 중 한 곳을 골라, 거기 있는 것을 입에 넣는다 (행동 9개).
    그 칸에 다른 주민이 있으면 주민(에너지를 최대 bite만큼), 없으면 풀(최대 bite만큼).
  - 식성 유전자 d (0=초식 ~ 1=육식): 풀에서 얻는 에너지 x (1-d), 주민에게서 얻는 에너지 x d.
    뺏긴 쪽은 d와 상관없이 전부 잃는다. 모든 주민은 d=0(초식)에서 시작하고 돌연변이로 변한다.
  - 아픔 감각: 직전 스텝에 어느 방향에서 얼마나 뺏겼는지 (입력 8개). 되물지 도망갈지는 뇌가 정한다.
  - 에너지가 0이 되면 죽는다. 같은 것을 여럿이 물면 에너지 많은 쪽부터 (같으면 id 작은 쪽).

실행) .venv\\Scripts\\python -m experiments.predation2
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

import nuri.core as core

N_IN = 50 + 8            # 기존 감각 + 아픔 8방향
N_HID = core.N_HID
N_ACT = 11 + 8           # 기존 11개 + 방향별 입에 넣기 8개
A_DIRMOUTH0 = 11
N_BRAIN = N_IN * N_HID + N_HID + N_HID * N_ACT + N_ACT
core.N_PARAMS = N_BRAIN + 1  # 마지막 칸 = 식성 유전자

from nuri.core import A_MOUTH, A_REPRO, DIAGONAL, DIRS, Config, World  # noqa: E402


class PredWorld2(World):
    init_diet: float | None = 0.0  # 처음 주민의 식성. None이면 0~1 무작위

    def __init__(self, cfg: Config):
        self.pain = np.zeros((0, 8), dtype=np.float32)
        super().__init__(cfg)
        self.reset_counters()

    @classmethod
    def load(cls, path):
        w = super().load(path)
        w.pain = np.zeros((w.n, 8), dtype=np.float32)
        w.reset_counters()
        return w

    @property
    def diet(self) -> np.ndarray:
        return self.genome[:, -1]

    def reset_counters(self) -> None:
        self.c = dict(
            obs=0, steps=0, pop_sum=0, grass_gain=0.0, meat_gain=0.0,
            m_own=0, m_nb_grass=0, m_nb_res=0,
            kills=0, starve=0, age=0, births=0, spawned=0,
            hurt=0, hurt_biteback=0, hurt_move=0, hurt_toward=0, hurt_anybite=0,
            calm=0, calm_move=0, calm_anybite=0,
        )

    def _append(self, x, y, energy, gen, genome):
        super()._append(x, y, energy, gen, genome)
        self.pain = np.concatenate([self.pain, np.zeros((len(x), 8), dtype=np.float32)])

    def _spawn_random(self, k: int) -> int:
        n0 = self.n
        k = super()._spawn_random(k)
        if self.init_diet is None:
            self.genome[n0:, -1] = self.rng.uniform(size=k)
        else:
            self.genome[n0:, -1] = self.init_diet
        return k

    def _sense(self, occ):
        return np.concatenate([super()._sense(occ), self.pain], axis=1)

    def _think(self, inp):
        n, g = self.n, self.genome
        a = N_IN * N_HID
        b = a + N_HID
        c = b + N_HID * N_ACT
        w1 = g[:, :a].reshape(n, N_HID, N_IN)
        w2 = g[:, b:c].reshape(n, N_ACT, N_HID)
        h = np.tanh(np.matmul(w1, inp[:, :, None])[:, :, 0] + g[:, a:b])
        logits = np.matmul(w2, h[:, :, None])[:, :, 0] + g[:, c:c + N_ACT]
        return np.argmax(logits + self.rng.gumbel(size=logits.shape), axis=1)

    def step(self) -> dict:
        cfg = self.cfg
        W, H = cfg.width, cfg.height
        c = self.c
        if self.n > 0:
            occ = self._occupancy()
            action = self._think(self._sense(occ))
            self.last_action = np.minimum(action, 255).astype(np.uint8)
            c["obs"] += self.n

            # 물린 직후의 반응 기록
            hurt = self.pain.sum(axis=1) > 0
            if hurt.any():
                src = np.argmax(self.pain[hurt], axis=1)
                ah = action[hurt]
                c["hurt"] += int(hurt.sum())
                c["hurt_biteback"] += int((ah == A_DIRMOUTH0 + src).sum())
                c["hurt_anybite"] += int((ah >= A_DIRMOUTH0).sum())
                c["hurt_move"] += int((ah < 8).sum())
                c["hurt_toward"] += int((ah == src).sum())
            ac = action[~hurt]
            c["calm"] += len(ac)
            c["calm_move"] += int((ac < 8).sum())
            c["calm_anybite"] += int((ac >= A_DIRMOUTH0).sum())
            self.pain = np.zeros((self.n, 8), dtype=np.float32)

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

            # 입에 넣기: 고른 칸에 있는 것을 가리지 않고 넣는다.
            eaten = np.zeros(self.n, dtype=bool)
            mouthers = np.flatnonzero((action == A_MOUTH) | (action >= A_DIRMOUTH0))
            if len(mouthers):
                self.energy[mouthers] -= cfg.cost_mouth
                occ2 = self._occupancy()
                order = mouthers[np.lexsort((self.ids[mouthers], -self.energy[mouthers]))]
                en, grass, diet = self.energy, self.grass, self.diet
                for i in order:
                    if en[i] <= 0:
                        continue
                    a = action[i]
                    if a == A_MOUTH:
                        tx, ty, v, d = self.x[i], self.y[i], -1, -1
                        c["m_own"] += 1
                    else:
                        d = a - A_DIRMOUTH0
                        tx = (self.x[i] + DIRS[d, 0]) % W
                        ty = (self.y[i] + DIRS[d, 1]) % H
                        v = occ2[ty, tx]
                    if v >= 0:
                        c["m_nb_res"] += 1
                        if en[v] <= 0:
                            continue
                        take = min(en[v], cfg.bite)
                        en[v] -= take
                        gain = take * diet[i]
                        en[i] += gain
                        c["meat_gain"] += gain
                        self.pain[v, (d + 4) % 8] += take / cfg.bite
                        if en[v] <= 0:
                            eaten[v] = True
                    else:
                        if d >= 0:
                            c["m_nb_grass"] += 1
                        take = min(grass[ty, tx], cfg.bite)
                        grass[ty, tx] -= take
                        gain = take * (1.0 - diet[i])
                        en[i] += gain
                        c["grass_gain"] += gain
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
                    child = self.genome[winners] + noise.astype(np.float32)
                    child[:, -1] = np.clip(child[:, -1], 0.0, 1.0)
                    self._append(cells % W, cells // W, give, self.gen[winners] + 1, child)
                    c["births"] += len(winners)
                    eaten = np.concatenate([eaten, np.zeros(len(winners), dtype=bool)])

            dead = self.energy <= 0
            old = (self.age >= cfg.max_age) & ~dead
            c["kills"] += int((dead & eaten).sum())
            c["starve"] += int((dead & ~eaten).sum())
            c["age"] += int(old.sum())
            keep = ~(dead | old)
            if not keep.all():
                for key in ("ids", "x", "y", "energy", "age", "gen", "genome", "last_action", "pain"):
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
        div = lambda a, b: a / b if b else 0.0  # noqa: E731
        d = self.diet
        deaths = c["kills"] + c["starve"] + c["age"]
        mouths = c["m_own"] + c["m_nb_grass"] + c["m_nb_res"]
        return {
            "pop": div(c["pop_sum"], c["steps"]),
            "diet_mean": float(d.mean()) if self.n else 0.0,
            "diet_herb": float((d < 0.2).mean()) if self.n else 0.0,
            "diet_mid": float(((d >= 0.2) & (d <= 0.8)).mean()) if self.n else 0.0,
            "diet_carn": float((d > 0.8).mean()) if self.n else 0.0,
            "diet_max": float(d.max()) if self.n else 0.0,
            "meat_share": div(c["meat_gain"], c["meat_gain"] + c["grass_gain"]),
            "killed_share": div(c["kills"], deaths),
            "mouth_share": div(mouths, c["obs"]),
            "mouth_own": div(c["m_own"], mouths),
            "mouth_nb_grass": div(c["m_nb_grass"], mouths),
            "mouth_nb_resident": div(c["m_nb_res"], mouths),
            "hurt_per_capita_step": div(c["hurt"], c["obs"]),
            "hurt_biteback": div(c["hurt_biteback"], c["hurt"]),
            "hurt_anybite": div(c["hurt_anybite"], c["hurt"]),
            "hurt_move": div(c["hurt_move"], c["hurt"]),
            "hurt_move_toward": div(c["hurt_toward"], c["hurt"]),
            "calm_move": div(c["calm_move"], c["calm"]),
            "calm_anybite": div(c["calm_anybite"], c["calm"]),
            "kills": c["kills"], "starve": c["starve"], "age": c["age"],
            "spawned": c["spawned"],
            "max_gen": int(self.gen.max()) if self.n else 0,
        }


def run_phase(w: PredWorld2, steps: int, window: int) -> dict:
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
        return f"멸종 ({r['extinct_at']}스텝째)"
    return (
        f"인구 {r['pop']:4.0f} | 식성 평균 {r['diet_mean']:.2f} (초식 {r['diet_herb']*100:3.0f}% "
        f"중간 {r['diet_mid']*100:3.0f}% 육식 {r['diet_carn']*100:3.0f}%) | 고기 {r['meat_share']*100:4.1f}% "
        f"먹혀 죽음 {r['killed_share']*100:4.1f}% | 입: 발밑 {r['mouth_own']*100:2.0f} 옆풀 {r['mouth_nb_grass']*100:2.0f} "
        f"옆주민 {r['mouth_nb_resident']*100:2.0f} | 물린 뒤 되물기 {r['hurt_biteback']*100:4.1f}% "
        f"이동 {r['hurt_move']*100:2.0f}% (평소 {r['calm_move']*100:2.0f}%) | 보충 {r['spawned']}"
    )


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", nargs="*", type=int, default=[1, 2, 3])
    p.add_argument("--rich-steps", type=int, default=30000)
    p.add_argument("--famine-steps", type=int, default=15000)
    p.add_argument("--regrow", nargs="*", type=float, default=[0.04, 0.02, 0.01, 0.005])
    p.add_argument("--window", type=int, default=5000)
    p.add_argument("--out", default="runs/predation2")
    p.add_argument("--init-diet", default="0", help="처음 식성 (0~1 숫자, 또는 random)")
    args = p.parse_args()
    PredWorld2.init_diet = None if args.init_diet == "random" else float(args.init_diet)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    result = {}
    t0 = time.perf_counter()
    for seed in args.seeds:
        w = PredWorld2(Config(seed=seed))
        r = run_phase(w, args.rich_steps, args.window)
        ckpt = out / f"rich_seed{seed}.npz"
        w.save(ckpt)
        result[f"seed{seed}"] = {"rich": r, "famine": {}}
        print(f"seed {seed} 풍요 {args.rich_steps}스텝: {fmt(r)}", flush=True)
        for g in args.regrow:
            w = PredWorld2.load(ckpt)
            w.cfg.grass_regrow = g
            w.cfg.min_pop = 0
            r = run_phase(w, args.famine_steps, args.window)
            result[f"seed{seed}"]["famine"][str(g)] = r
            print(f"  재생 {g:<5}: {fmt(r)}", flush=True)
        (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"저장: {out / 'result.json'}  ({time.perf_counter() - t0:.0f}초)")


if __name__ == "__main__":
    main()
