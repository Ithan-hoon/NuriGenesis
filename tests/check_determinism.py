"""결정론 검증.

1. 같은 seed로 두 번 돌리면 매 구간의 상태 해시가 같은가.
2. 다른 seed면 달라지는가.
3. 중간에 저장했다가 이어 돌려도 한 번에 돌린 것과 같은가.

실행) .venv\\Scripts\\python -m tests.check_determinism
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from nuri.core import Config, World
from nuri.lang import T

STEPS = 3000
EVERY = 500


def run(seed: int, steps: int = STEPS) -> list[str]:
    w = World(Config(seed=seed))
    hashes = []
    for i in range(steps):
        w.step()
        if (i + 1) % EVERY == 0:
            hashes.append(w.state_hash())
    return hashes


def main() -> int:
    ok = True

    a, b = run(7), run(7)
    same = a == b
    print(T(f"[1] 같은 seed, 두 번 실행 → 해시 {len(a)}개 일치: {same}", f"[1] same seed, run twice → {len(a)} hashes match: {same}"))
    ok &= same

    c = run(8)
    differ = a[-1] != c[-1]
    print(T(f"[2] 다른 seed → 결과 다름: {differ}", f"[2] different seed → results differ: {differ}"))
    ok &= differ

    w = World(Config(seed=7))
    for _ in range(STEPS // 2):
        w.step()
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "ck.npz"
        w.save(path)
        w2 = World.load(path)
    for _ in range(STEPS - STEPS // 2):
        w2.step()
    resumed = w2.state_hash() == a[-1]
    print(T(f"[3] 저장 후 이어 돌리기 → 한 번에 돌린 것과 일치: {resumed}", f"[3] save and continue → matches a single run: {resumed}"))
    ok &= resumed

    print(T("통과", "passed") if ok else T("실패", "failed"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
