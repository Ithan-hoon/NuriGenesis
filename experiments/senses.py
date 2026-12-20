"""주민이 감각을 실제로 쓰는지 재기.

세 가지를 본다.
  1) 행동이 보이는 것에 따라 달라지는가 (진화한 세계를 그대로 돌리면서 관찰)
  2) 눈을 가리면 어떻게 되는가 (진화한 세계에서 감각 입력만 다른 주민 것과 뒤섞기)
  3) 처음부터 그 감각 없이 진화하면 어떻게 되는가 (입력을 0으로 고정하고 처음부터)

실행) .venv\\Scripts\\python -m experiments.senses
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from nuri.core import A_MOUTH, A_REPRO, A_REST, CENTER, DIRS, Config, World

# 입력 열 묶음
GRASS_OWN = np.array([CENTER])
GRASS_AROUND = np.array([i for i in range(25) if i != CENTER])
OTHERS = np.arange(25, 49)
ENERGY = np.array([49])

CONDITIONS = {
    "그대로": [],
    "발밑 풀 가림": [GRASS_OWN],
    "주변 풀 가림": [GRASS_AROUND],
    "다른 주민 가림": [OTHERS],
    "자기 에너지 가림": [ENERGY],
    "전부 가림": [GRASS_OWN, GRASS_AROUND, OTHERS, ENERGY],
}

# 방향 d로 한 칸 간 곳이 5x5 시야에서 몇 번째 칸인지
NB_CELL = (DIRS[:, 1] + 2) * 5 + (DIRS[:, 0] + 2)
NB_OTHER_COL = 25 + np.where(NB_CELL < CENTER, NB_CELL, NB_CELL - 1)
GRASS_BINS = np.array([0.25, 0.5, 0.75])


class Probe:
    def __init__(self):
        self.obs = 0
        self.bin_n = np.zeros(4)
        self.bin_mouth = np.zeros(4)
        self.own_sum = 0.0  # 모든 주민의 발밑 풀 합
        self.mouth_n = 0
        self.mouth_gain = 0.0
        self.move_n = 0
        self.target_grass = 0.0
        self.nb_grass = 0.0
        self.nb_best = 0.0
        self.target_occ = 0.0
        self.nb_occ = 0.0
        self.actions = np.zeros(11)

    def add(self, inp: np.ndarray, action: np.ndarray, grass_max: float) -> None:
        n = len(action)
        self.obs += n
        self.actions += np.bincount(action, minlength=11)
        own = inp[:, CENTER]
        mouth = action == A_MOUTH
        b = np.digitize(own, GRASS_BINS)
        self.bin_n += np.bincount(b, minlength=4)
        self.bin_mouth += np.bincount(b[mouth], minlength=4)
        self.own_sum += float(own.sum()) * grass_max
        self.mouth_n += int(mouth.sum())
        self.mouth_gain += float(own[mouth].sum()) * grass_max

        mv = np.flatnonzero(action < 8)
        if len(mv):
            d = action[mv]
            nb_g = inp[mv][:, NB_CELL] * grass_max
            nb_o = inp[mv][:, NB_OTHER_COL]
            r = np.arange(len(mv))
            self.move_n += len(mv)
            self.target_grass += float(nb_g[r, d].sum())
            self.nb_grass += float(nb_g.mean(axis=1).sum())
            self.nb_best += float(nb_g.max(axis=1).sum())
            self.target_occ += float(nb_o[r, d].sum())
            self.nb_occ += float(nb_o.mean(axis=1).sum())

    def summary(self) -> dict:
        o = max(self.obs, 1)
        m = max(self.move_n, 1)
        return {
            "p_mouth_by_own_grass": (self.bin_mouth / np.maximum(self.bin_n, 1)).round(3).tolist(),
            "share_of_time_by_own_grass": (self.bin_n / o).round(3).tolist(),
            "gain_per_mouth": self.mouth_gain / max(self.mouth_n, 1),
            "mean_own_grass": self.own_sum / o,
            "intake_per_capita_step": self.mouth_gain / o,
            "move_target_grass": self.target_grass / m,
            "move_neighbor_mean_grass": self.nb_grass / m,
            "move_neighbor_best_grass": self.nb_best / m,
            "move_target_occupied": self.target_occ / m,
            "move_neighbor_occupied": self.nb_occ / m,
            "share_move": float(self.actions[:8].sum() / o),
            "share_mouth": float(self.actions[A_MOUTH] / o),
            "share_rest": float(self.actions[A_REST] / o),
            "share_repro": float(self.actions[A_REPRO] / o),
        }


class ProbeWorld(World):
    """감각 입력을 가릴 수 있고, 진짜로 보인 것과 고른 행동을 기록하는 세계."""

    blind: list = []
    blind_mode = "shuffle"  # shuffle: 다른 주민의 입력과 뒤섞기 / zero: 0으로 고정
    probe: Probe | None = None
    probe_rng = None

    def _sense(self, occ):
        inp = super()._sense(occ)
        self._true = inp
        if self.blind:
            inp = inp.copy()
            for cols in self.blind:
                if self.blind_mode == "zero":
                    inp[:, cols] = 0.0
                else:
                    perm = self.probe_rng.permutation(len(inp))
                    inp[:, cols] = self._true[perm][:, cols]
        return inp

    def _think(self, inp):
        action = super()._think(inp)
        if self.probe is not None:
            self.probe.add(self._true, action, self.cfg.grass_max)
        return action


def run_blindfold(ckpt: Path, blind: list, steps: int) -> dict:
    """진화한 세계를 불러와 감각을 가린 채 steps만큼 돌린다. 창세 보충은 끈다."""
    w = ProbeWorld.load(ckpt)
    w.cfg.min_pop = 0
    w.blind = blind
    w.probe_rng = np.random.default_rng(12345)
    early = Probe()
    w.probe = early
    pops = []
    for i in range(steps):
        if i == 300:
            w.probe = None
        s = w.step()
        pops.append(s["pop"])
        if w.n == 0:
            break
    out = early.summary()
    out["pop_start"] = pops[0]
    out["pop_end_mean"] = float(np.mean(pops[-1000:])) if len(pops) == steps else 0.0
    out["extinct_at"] = None if len(pops) == steps else len(pops)
    return out


def run_scratch(seed: int, blind: list, steps: int) -> dict:
    """처음부터 그 감각 없이(입력 0 고정) 진화시킨다."""
    w = ProbeWorld(Config(seed=seed))
    w.blind = blind
    w.blind_mode = "zero"
    pops, last_spawn, spawned = [], 0, 0
    for i in range(steps):
        s = w.step()
        pops.append(s["pop"])
        if s["spawned"]:
            last_spawn = s["step"]
            spawned += s["spawned"]
    return {
        "pop_last5000": float(np.mean(pops[-5000:])),
        "last_spawn_step": last_spawn,
        "spawned": spawned,
        "max_gen": s["max_gen"],
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--runs", nargs="*", default=["seed1", "seed2", "seed3", "nobs1", "nobs2", "nobs3", "nobs4", "nobs5"])
    p.add_argument("--steps", type=int, default=3000)
    p.add_argument("--scratch-seeds", nargs="*", type=int, default=[1, 2, 3])
    p.add_argument("--scratch-steps", type=int, default=20000)
    p.add_argument("--out", default="runs/senses/result.json")
    args = p.parse_args()

    result = {"blindfold": {}, "scratch": {}}

    print("=== 1·2) 진화한 세계에서 눈 가리기 ===")
    for run in args.runs:
        ckpt = Path("runs") / run / "checkpoint.npz"
        result["blindfold"][run] = {}
        for name, blind in CONDITIONS.items():
            r = run_blindfold(ckpt, blind, args.steps)
            result["blindfold"][run][name] = r
            end = f"{r['pop_end_mean']:6.0f}" if r["extinct_at"] is None else f"멸종@{r['extinct_at']}"
            print(
                f"{run:6} {name:10}  인구 {r['pop_start']:4} -> {end:>8}  "
                f"섭취/마리/스텝 {r['intake_per_capita_step']:.3f}  한입 {r['gain_per_mouth']:.2f} "
                f"(발밑 평균 {r['mean_own_grass']:.2f})",
                flush=True,
            )

    print("\n=== 3) 처음부터 그 감각 없이 진화 ===")
    scratch_conditions = {
        "그대로": [],
        "주변 풀 없음": [GRASS_AROUND],
        "다른 주민 없음": [OTHERS],
        "발밑 풀만": [GRASS_AROUND, OTHERS, ENERGY],
        "발밑 풀 없음": [GRASS_OWN],
        "아무 감각 없음": [GRASS_OWN, GRASS_AROUND, OTHERS, ENERGY],
    }
    for name, blind in scratch_conditions.items():
        result["scratch"][name] = {}
        for seed in args.scratch_seeds:
            r = run_scratch(seed, blind, args.scratch_steps)
            result["scratch"][name][seed] = r
            print(
                f"{name:10} seed {seed}  인구(마지막 5000) {r['pop_last5000']:6.0f}  "
                f"보충 {r['spawned']:5}마리, 마지막 보충 {r['last_spawn_step']:6}  최고 세대 {r['max_gen']}",
                flush=True,
            )

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n저장: {out}")


if __name__ == "__main__":
    main()
