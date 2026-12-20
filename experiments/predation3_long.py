"""약육강식 실험 3·4의 세계를 오래 돌리면서 식성·덩치 분포가 어떻게 변하는지 기록한다.

실행) .venv\\Scripts\\python -m experiments.predation3_long --seed 1 --steps 300000 --diet-curve convex
결과) runs/predation3_long/seed<seed>.jsonl (every 스텝마다 한 줄)
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from experiments.predation3 import PredWorld3
from nuri.core import Config

DIET_BINS = np.linspace(0.0, 1.0, 11)
SIZE_BINS = np.array([0.0, 0.3, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 99.0])


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--steps", type=int, default=300000)
    p.add_argument("--every", type=int, default=10000)
    p.add_argument("--diet-curve", default="convex", choices=["linear", "convex"])
    p.add_argument("--out", default="runs/predation3_long")
    args = p.parse_args()
    PredWorld3.diet_curve = args.diet_curve

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"seed{args.seed}.jsonl"
    w = PredWorld3(Config(seed=args.seed))
    t0 = time.perf_counter()
    with path.open("w", encoding="utf-8") as f:
        for i in range(args.steps):
            w.step()
            if w.n == 0:
                f.write(json.dumps({"step": i + 1, "extinct": True}) + "\n")
                break
            if (i + 1) % args.every == 0:
                r = w.report()
                d, s = w.diet.astype(np.float64), w.size.astype(np.float64)
                row = {
                    "step": i + 1,
                    "pop": r["pop"],
                    "diet_mean": r["diet_mean"],
                    "diet_hist": (np.histogram(d, DIET_BINS)[0] / len(d)).round(3).tolist(),
                    "size_mean": r["size_mean"],
                    "size_hist": (np.histogram(s, SIZE_BINS)[0] / len(s)).round(3).tolist(),
                    "size_max": float(s.max()),
                    "corr_diet_size": r["corr_diet_size"],
                    "food_grass": r["food_grass"],
                    "food_flesh": r["food_flesh"],
                    "food_corpse": r["food_corpse"],
                    "killed_share": r["killed_share"],
                    "max_gen": r["max_gen"],
                    "spawned": r["spawned"],
                }
                f.write(json.dumps(row) + "\n")
                f.flush()
                w.reset_counters()
    print(f"seed {args.seed}: {i + 1}스텝, {time.perf_counter() - t0:.0f}초 → {path}")


if __name__ == "__main__":
    main()
