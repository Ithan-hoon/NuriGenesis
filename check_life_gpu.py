"""주민의 눈과 코: CPU 판(life.py)과 GPU 판(life_gpu.py)을 같은 주민들로 견준다.

예: python check_life_gpu.py --state runs/2026-12-25_군락과뿌리/seed1/state.pkl --steps 100
"""
import argparse, copy, pickle, time
from pathlib import Path

import numpy as np
import torch

from nuri import life as L
from nuri.life_gpu import SenseGPU

p = argparse.ArgumentParser()
p.add_argument("--state", required=True)
p.add_argument("--steps", type=int, default=100, help="두 판으로 따로 이만큼 돌려 전체 모습을 견준다")
p.add_argument("--device", default="")
a = p.parse_args()

w, life = pickle.loads(Path(a.state).read_bytes())
g = life.genome
if g.shape[1] != L.N_PARAMS:  # 옛 기록: 모자란 유전자는 0으로 (속도만 재는 용도)
    life.genome = np.concatenate([g, np.zeros((len(g), L.N_PARAMS - g.shape[1]), dtype=g.dtype)], axis=1)
for k, v in L.LifeConfig().__dict__.items():
    if not hasattr(life.cfg, k):
        setattr(life.cfg, k, v)
life.gpu = None
print(f"세계 {w.land.shape[0]}x{w.land.shape[1]}, 주민 {life.n}마리")

# 1) 같은 순간의 입력을 두 판으로 계산해 견준다
occ = life._occupancy()
t = time.perf_counter()
cpu = life._sense(occ)
t_cpu = time.perf_counter() - t
life.gpu = SenseGPU(life, a.device or None)
life._sense(occ)  # 처음 한 번은 준비에 시간이 든다
if life.gpu.dev.type == "cuda":
    torch.cuda.synchronize()
t = time.perf_counter()
for _ in range(5):
    gpu = life._sense(occ)
t_gpu = (time.perf_counter() - t) / 5
diff = np.abs(cpu.astype(np.float64) - gpu.astype(np.float64))
print(f"감각 한 번: NumPy {1000 * t_cpu:.0f} ms, PyTorch ({life.gpu.dev}) {1000 * t_gpu:.1f} ms → {t_cpu / t_gpu:.0f}배")
print(f"입력 {cpu.shape}: 가장 큰 차 {diff.max():.2e}, 1e-5 넘게 다른 값 {(diff > 1e-5).mean():.4%}")
NE = L.N_EYE
parts = [("눈: 식물", 0, NE), ("눈: 다른 주민", NE, 2 * NE), ("눈: 높낮이", 2 * NE, 3 * NE), ("눈: 물", 3 * NE, 4 * NE), ("코", 4 * NE + 6, 4 * NE + 30), ("썩는 냄새", 4 * NE + 31, 4 * NE + 39), ("눈: 식물의 색", 4 * NE + 50, 5 * NE + 50), ("눈: 주검", 5 * NE + 58, 6 * NE + 58), ("멀리서 오는 식물의 냄새", 6 * NE + 58, 6 * NE + 82)]
for name, i, j in parts:
    print(f"  {name}: 가장 큰 차 {diff[:, i:j].max():.2e} (값의 범위 {cpu[:, i:j].min():.3g}~{cpu[:, i:j].max():.3g})")

# 2) 따로 돌려 전체 모습을 견준다 (칸마다 같지는 않다: 끝자리 차이로 행동이 갈리면 그 뒤가 달라진다)
if a.steps > 0:
    for name, use in (("NumPy", False), ("PyTorch", True)):
        w2, l2 = copy.deepcopy((w, life))
        l2.gpu = SenseGPU(l2, a.device or None) if use else None
        births = deaths = 0
        t = time.perf_counter()
        for _ in range(a.steps):
            w2.step()
            st = l2.step()
            births += st["births"]
            deaths += st["deaths_starve"] + st["deaths_age"]
        dt = (time.perf_counter() - t) / a.steps
        print(f"{name}: {a.steps}턴 뒤 주민 {l2.n}, 출생 {births}, 죽음 {deaths}, 에너지 평균 {l2.energy.mean():.3f}, 몸 평균 {l2.body().mean():.4f}, 풀 평균 {w2.plant[w2.land].mean():.4f} | 한 턴 {1000 * dt:.0f} ms (세계 포함)")
