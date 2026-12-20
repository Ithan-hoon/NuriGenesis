"""누리 프로토타입 실행.

예) .venv\\Scripts\\python run.py --seed 1 --steps 50000 --out runs/seed1
이어서 돌리기) ... --resume runs/seed1/checkpoint.npz --steps 50000 --out runs/seed1
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from dataclasses import asdict
from pathlib import Path

from nuri.core import Config, World
from nuri.replay import Recorder


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--steps", type=int, default=10000)
    p.add_argument("--out", type=str, default="runs/default")
    p.add_argument("--resume", type=str, default=None)
    p.add_argument("--min-pop", type=int, default=None, help="창세 보충 하한 (0이면 끄기)")
    p.add_argument("--report-every", type=int, default=5000)
    p.add_argument("--record-every", type=int, default=10, help="재생 파일에 몇 스텝마다 기록할지 (0이면 끄기)")
    args = p.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    if args.resume:
        world = World.load(args.resume)
    else:
        cfg = Config(seed=args.seed)
        if args.min_pop is not None:
            cfg.min_pop = args.min_pop
        world = World(cfg)
    (out / "config.json").write_text(json.dumps(asdict(world.cfg), indent=2), encoding="utf-8")

    recorder = None
    if args.record_every > 0:
        recorder = Recorder(out / "replay.nuri", world, args.record_every, append=bool(args.resume))

    stats_path = out / "stats.csv"
    new_file = not (args.resume and stats_path.exists())
    writer = None
    t0 = time.perf_counter()
    spawned_window = 0
    with stats_path.open("w" if new_file else "a", newline="", encoding="utf-8") as f:
        for i in range(args.steps):
            s = world.step()
            if writer is None:
                writer = csv.DictWriter(f, fieldnames=list(s.keys()))
                if new_file:
                    writer.writeheader()
            writer.writerow(s)
            if recorder is not None:
                recorder.maybe_write(world)
            spawned_window += s["spawned"]
            if (i + 1) % args.report_every == 0:
                print(
                    f"step {s['step']:>8}  pop {s['pop']:>5}  max_gen {s['max_gen']:>5}  "
                    f"mean_gen {s['mean_gen']:>7.1f}  spawned(구간) {spawned_window:>5}  "
                    f"mouth {s['mouth']:>4}  repro {s['reproduce']:>4}",
                    flush=True,
                )
                spawned_window = 0
            if world.n == 0:
                print(f"멸종: step {s['step']}")
                break
    elapsed = time.perf_counter() - t0
    if recorder is not None:
        recorder.close()
    world.save(out / "checkpoint.npz")
    print(f"{i + 1} 스텝, {elapsed:.1f}초, 초당 {(i + 1) / elapsed:.0f} 스텝")
    print(f"state hash: {world.state_hash()}")


if __name__ == "__main__":
    main()
