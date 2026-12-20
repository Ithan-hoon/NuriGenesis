"""계절 실험 세계를 Unity 뷰어로 볼 수 있게 녹화한다.

먼저 --warmup 스텝을 기록 없이 돌려 진화시킨 뒤, --record 스텝을 매 스텝 기록한다.
실행) .venv\\Scripts\\python -m experiments.record_seasons --winter-regrow 0.1
결과) runs/seasons_view/w<겨울배수>.nuri  → 뷰어의 경로 칸에 넣고 "열기"
"""
from __future__ import annotations

import argparse
import math
import time
from pathlib import Path

from experiments.predation3 import PredWorld3
from experiments.replay3 import Recorder3
from nuri.core import Config


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--warmup", type=int, default=100000)
    p.add_argument("--record", type=int, default=5000)
    p.add_argument("--year", type=int, default=500)
    p.add_argument("--winter-frac", type=float, default=0.25)
    p.add_argument("--winter-regrow", type=float, default=0.1)
    p.add_argument("--mid-sum", type=float, default=0.8)
    p.add_argument("--out", default="runs/seasons_view")
    args = p.parse_args()

    PredWorld3.diet_curve = "bell"
    PredWorld3.bell_var = 0.125 / math.log(2.0 / args.mid_sum)
    PredWorld3.year = args.year if args.winter_regrow < 1.0 else 0
    PredWorld3.winter_frac = args.winter_frac
    PredWorld3.winter_regrow = args.winter_regrow

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"w{args.winter_regrow}.nuri"
    w = PredWorld3(Config(seed=args.seed))
    t0 = time.perf_counter()
    for i in range(args.warmup):
        if i == 5000:
            w.cfg.min_pop = 0
        w.step()
        if w.n == 0:
            print(f"기록 전에 멸종 ({i + 1}스텝)")
            return
    rec = Recorder3(path, w, 1)
    for _ in range(args.record):
        w.step()
        rec.write(w)
        if w.n == 0:
            break
    rec.close()
    print(f"{path}  {path.stat().st_size / 1e6:.0f}MB  주민 {w.n}  ({time.perf_counter() - t0:.0f}초)")


if __name__ == "__main__":
    main()
