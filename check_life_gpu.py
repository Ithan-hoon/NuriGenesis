"""주민의 눈과 코: CPU 판(life.py)과 GPU 판(life_gpu.py)을 같은 주민들로 견준다.

예: python check_life_gpu.py --state runs/2026-12-25_군락과뿌리/seed1/state.pkl --steps 100
"""
import argparse, copy, pickle, time
from pathlib import Path

import numpy as np
import torch

from nuri import life as L
from nuri.lang import T
from nuri.life_gpu import SenseGPU

p = argparse.ArgumentParser(description=T("주민의 눈과 코: CPU 판과 GPU 판을 같은 주민들로 견준다.", "Residents' sight and smell: compares the CPU and GPU versions on the same residents."))
p.add_argument("--state", required=True, help=T("저장해 둔 세계와 주민 (state.pkl)", "A saved world and residents (state.pkl)"))
p.add_argument("--steps", type=int, default=100, help=T("두 판으로 따로 이만큼 돌려 전체 모습을 견준다", "Run both versions separately for this many turns and compare the overall picture"))
p.add_argument("--device", default="", help=T("계산할 장치 (비우면 알아서 고른다)", "Device to compute on (empty = pick automatically)"))
a = p.parse_args()

w, life = pickle.loads(Path(a.state).read_bytes())
# 옛 기록의 모자란 유전자는 읽을 때 0으로 채워진다 (속도만 재는 용도)
for k, v in L.LifeConfig().__dict__.items():
    if not hasattr(life.cfg, k):
        setattr(life.cfg, k, v)
life.gpu = None
print(T(f"세계 {w.land.shape[0]}x{w.land.shape[1]}, 주민 {life.n}마리", f"World {w.land.shape[0]}x{w.land.shape[1]}, {life.n} residents"))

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
print(T(f"감각 한 번: NumPy {1000 * t_cpu:.0f} ms, PyTorch ({life.gpu.dev}) {1000 * t_gpu:.1f} ms → {t_cpu / t_gpu:.0f}배", f"One round of senses: NumPy {1000 * t_cpu:.0f} ms, PyTorch ({life.gpu.dev}) {1000 * t_gpu:.1f} ms → {t_cpu / t_gpu:.0f}x"))
print(T(f"입력 {cpu.shape}: 가장 큰 차 {diff.max():.2e}, 1e-5 넘게 다른 값 {(diff > 1e-5).mean():.4%}", f"Inputs {cpu.shape}: largest difference {diff.max():.2e}, values differing by more than 1e-5 {(diff > 1e-5).mean():.4%}"))
NE = L.N_EYE
parts = [(T("눈: 식물", "sight: plants"), 0, NE), (T("눈: 다른 주민", "sight: other residents"), NE, 2 * NE), (T("눈: 높낮이", "sight: height"), 2 * NE, 3 * NE), (T("눈: 물", "sight: water"), 3 * NE, 4 * NE), (T("코", "nose"), 4 * NE + 6, 4 * NE + 30), (T("썩는 냄새", "smell of rot"), 4 * NE + 31, 4 * NE + 39), (T("눈: 식물의 색", "sight: plant color"), 4 * NE + 50, 5 * NE + 50), (T("눈: 주검", "sight: corpses"), 5 * NE + 58, 6 * NE + 58), (T("멀리서 오는 식물의 냄새", "plant smell from afar"), 6 * NE + 58, 6 * NE + 82)]
for name, i, j in parts:
    print(T(f"  {name}: 가장 큰 차 {diff[:, i:j].max():.2e} (값의 범위 {cpu[:, i:j].min():.3g}~{cpu[:, i:j].max():.3g})", f"  {name}: largest difference {diff[:, i:j].max():.2e} (value range {cpu[:, i:j].min():.3g}~{cpu[:, i:j].max():.3g})"))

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
        print(T(f"{name}: {a.steps}턴 뒤 주민 {l2.n}, 출생 {births}, 죽음 {deaths}, 에너지 평균 {l2.energy.mean():.3f}, 몸 평균 {l2.body().mean():.4f}, 풀 평균 {w2.plant[w2.land].mean():.4f} | 한 턴 {1000 * dt:.0f} ms (세계 포함)", f"{name}: after {a.steps} turns residents {l2.n}, births {births}, deaths {deaths}, mean energy {l2.energy.mean():.3f}, mean body {l2.body().mean():.4f}, mean plants {w2.plant[w2.land].mean():.4f} | one turn {1000 * dt:.0f} ms (world included)"))
