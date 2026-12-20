"""계절 실험: 잡식의 합이 100%보다 낮을 때, 겨울이 있으면 잡식이 살아남는가.

약육강식 실험 3의 세계(experiments/predation3.py)에 두 가지를 얹는다.
  - 식성 곡선: 종 모양. 반반(d=0.5)일 때 풀+고기 합이 --mid-sum (기본 0.8 = 풀 40% + 고기 40%).
  - 계절: 한 해 --year 스텝, 그중 마지막 --winter-frac이 겨울. 겨울에는 풀 재생이 --winter-regrow배.
창세 보충은 처음 5,000스텝만 한다 (그 뒤 멸종하면 멸종으로 기록).

실행) .venv\\Scripts\\python -m experiments.seasons --seed 1 --winter-regrow 0.25
결과) runs/seasons/w<겨울배수>_seed<seed>.jsonl (계절의 4분의 1마다 한 줄)
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import numpy as np

from experiments.predation3 import PredWorld3
from nuri.core import Config

DIET_BINS = np.linspace(0.0, 1.0, 11)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--steps", type=int, default=100000)
    p.add_argument("--year", type=int, default=500)
    p.add_argument("--winter-frac", type=float, default=0.25)
    p.add_argument("--winter-regrow", type=float, default=1.0)
    p.add_argument("--mid-sum", type=float, default=0.8)
    p.add_argument("--metab-exp", type=float, default=1.0, help="유지비 = 덩치^이 값")
    p.add_argument("--out", default="runs/seasons")
    args = p.parse_args()

    PredWorld3.diet_curve = "bell"
    PredWorld3.bell_var = 0.125 / math.log(2.0 / args.mid_sum)
    PredWorld3.year = args.year if args.winter_regrow < 1.0 else 0
    PredWorld3.winter_frac = args.winter_frac
    PredWorld3.winter_regrow = args.winter_regrow
    PredWorld3.metab_exp = args.metab_exp

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"w{args.winter_regrow}_seed{args.seed}.jsonl"
    quarter = args.year // 4
    w = PredWorld3(Config(seed=args.seed))
    t0 = time.perf_counter()
    with path.open("w", encoding="utf-8") as f:
        for i in range(args.steps):
            if i == 5000:
                w.cfg.min_pop = 0
            w.step()
            if w.n == 0:
                f.write(json.dumps({"step": i + 1, "extinct": True}) + "\n")
                break
            if (i + 1) % quarter == 0:
                r = w.report()
                d = w.diet.astype(np.float64)
                keys = (
                    "pop diet_mean size_mean food_grass food_flesh food_corpse killed_share "
                    "share_rest share_move share_repro share_mouth mean_energy_frac "
                    "killed starve age births spawned max_gen corr_diet_size"
                ).split()
                row = {k: r[k] for k in keys}
                row.update(
                    step=i + 1,
                    quarter=((i + 1) // quarter - 1) % 4,  # 0~2 = 여름, 3 = 겨울
                    pop_end=w.n,
                    diet_hist=(np.histogram(d, DIET_BINS)[0] / len(d)).round(3).tolist(),
                )
                f.write(json.dumps(row) + "\n")
                w.reset_counters()
    print(f"겨울 {args.winter_regrow} seed {args.seed}: {i + 1}스텝, {time.perf_counter() - t0:.0f}초")


if __name__ == "__main__":
    main()
