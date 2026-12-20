"""감각이 개체에게 이득인지 재기: 진화한 세계에서 절반만 눈을 가리고 경쟁시킨다.

다 같이 가리면 인구는 풀 재생량이 정해버려서 차이가 안 보인다.
그래서 절반(과 그 자손)만 가리고, 가린 쪽 혈통의 비율이 50%에서 어떻게 변하는지 본다.

실행) .venv\\Scripts\\python -m experiments.senses_compete
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from experiments.senses import ENERGY, GRASS_AROUND, GRASS_OWN, OTHERS
from nuri.core import World

CONDITIONS = {
    "안 가림(기준)": [],
    "발밑 풀 가림": [GRASS_OWN],
    "주변 풀 가림": [GRASS_AROUND],
    "다른 주민 가림": [OTHERS],
    "자기 에너지 가림": [ENERGY],
    "전부 가림": [GRASS_OWN, GRASS_AROUND, OTHERS, ENERGY],
}


class CompeteWorld(World):
    blind: list = []
    probe_rng = None
    tag_by_id = None  # id -> 가린 혈통인지

    def _resolve(self, idx, cells):
        winners, c = super()._resolve(idx, cells)
        self._last_winners = winners
        return winners, c

    def _append(self, x, y, energy, gen, genome):
        parents = self.ids[self._last_winners]
        first = self.next_id
        super()._append(x, y, energy, gen, genome)
        need = self.next_id
        if need > len(self.tag_by_id):
            grown = np.zeros(max(need, 2 * len(self.tag_by_id)), dtype=bool)
            grown[: len(self.tag_by_id)] = self.tag_by_id
            self.tag_by_id = grown
        self.tag_by_id[first:need] = self.tag_by_id[parents]

    def _sense(self, occ):
        inp = super()._sense(occ)
        tagged = self.tag_by_id[self.ids]
        if self.blind and tagged.any():
            true = inp
            inp = inp.copy()
            rows = np.flatnonzero(tagged)
            for cols in self.blind:
                src = self.probe_rng.integers(0, len(true), size=len(rows))
                inp[np.ix_(rows, cols)] = true[np.ix_(src, cols)]
        return inp


def run(ckpt: Path, blind: list, steps: int, tag_seed: int) -> list[float]:
    w = CompeteWorld.load(ckpt)
    w.cfg.min_pop = 0
    w.blind = blind
    w.probe_rng = np.random.default_rng(tag_seed)
    w.tag_by_id = np.zeros(w.next_id + 1024, dtype=bool)
    half = w.probe_rng.permutation(w.n)[: w.n // 2]
    w.tag_by_id[w.ids[half]] = True
    shares = []
    for i in range(steps):
        w.step()
        if w.n == 0:
            break
        if (i + 1) % 500 == 0:
            shares.append(float(w.tag_by_id[w.ids].mean()))
    return shares


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--runs", nargs="*", default=["seed1", "seed2", "seed3", "nobs1", "nobs2", "nobs3", "nobs4", "nobs5"])
    p.add_argument("--steps", type=int, default=3000)
    p.add_argument("--out", default="runs/senses/compete.json")
    args = p.parse_args()

    result = {}
    for name, blind in CONDITIONS.items():
        result[name] = {}
        finals = []
        for k, run_name in enumerate(args.runs):
            shares = run(Path("runs") / run_name / "checkpoint.npz", blind, args.steps, 100 + k)
            result[name][run_name] = shares
            finals.append(shares[-1])
            print(f"{name:10} {run_name:6} 가린 혈통 비율(500스텝마다): " + " ".join(f"{s:.2f}" for s in shares), flush=True)
        f = np.array(finals)
        print(f"  => {name}: {args.steps}스텝 뒤 평균 {f.mean():.3f} (최소 {f.min():.2f}, 최대 {f.max():.2f})\n", flush=True)
        result[name]["_mean_final"] = float(f.mean())
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"저장: {out}")


if __name__ == "__main__":
    main()
