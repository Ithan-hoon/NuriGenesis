"""세계의 CPU 판(planet.py)과 GPU 판(planet_gpu.py)을 같은 세계에서 같은 만큼 돌려 견준다.

예: python check_planet_gpu.py --world runs/worlds/planet_256_seed1_y25_colony.pkl --steps 400
     python check_planet_gpu.py --size 64 --steps 2000   (새 세계를 만들어 첫 식물을 심고 견준다)
"""
import argparse, copy, pickle, time
from pathlib import Path

import numpy as np
import torch

from nuri.lang import T
from nuri.planet import Planet, PlanetConfig
from nuri.planet_gpu import PlanetGPU, STATE, DERIVED

p = argparse.ArgumentParser(description=T("세계의 CPU 판과 GPU 판을 같은 세계에서 같은 만큼 돌려 견준다.", "Runs the CPU and GPU versions of the world from the same state for the same number of turns and compares them."))
p.add_argument("--world", default="", help=T("키워 둔 세계 파일 (비우면 새 세계를 만든다)", "A world grown earlier (empty = make a new one)"))
p.add_argument("--size", type=int, default=64, help=T("새 세계의 크기", "Size of the new world"))
p.add_argument("--seed", type=int, default=1, help=T("새 세계의 번호", "Number of the new world"))
p.add_argument("--steps", type=int, default=400, help=T("돌릴 턴 수", "Turns to run"))
p.add_argument("--device", default="", help=T("계산할 장치 (비우면 알아서 고른다)", "Device to compute on (empty = pick automatically)"))
p.add_argument("--no-cpu", action="store_true", help=T("GPU 판의 시간만 잰다", "Only time the GPU version"))
a = p.parse_args()

if a.world:
    w = pickle.loads(Path(a.world).read_bytes())
    if isinstance(w, tuple):
        w = w[0]
else:
    w = Planet(PlanetConfig(seed=a.seed, width=a.size, height=a.size))
    for _ in range(200):
        w.step()
    w.sow()
if not hasattr(w, "root"):
    w.root = np.zeros(w.land.shape)
H, W = w.land.shape
land = w.land
print(T(f"세계 {H}x{W}, {w.t}턴째에서 {a.steps}턴, 식물이 있는 땅 {(w.plant[land] > 0).mean():.0%}", f"World {H}x{W}, {a.steps} turns from turn {w.t}, land with plants {(w.plant[land] > 0).mean():.0%}"))

w_gpu = copy.deepcopy(w)
g = PlanetGPU(w_gpu, a.device or None)
g.run(4)  # 처음 한 번은 준비에 시간이 든다
if g.dev.type == "cuda":
    torch.cuda.synchronize()
t = time.perf_counter()
g.run(a.steps - 4)
if g.dev.type == "cuda":
    torch.cuda.synchronize()
t_gpu = (time.perf_counter() - t) / (a.steps - 4)
print(T(f"PyTorch ({g.dev}): 한 턴 {1000 * t_gpu:.2f} ms", f"PyTorch ({g.dev}): one turn {1000 * t_gpu:.2f} ms"))
if not a.no_cpu:
    t = time.perf_counter()
    for _ in range(a.steps):
        w.step()
    t_cpu = (time.perf_counter() - t) / a.steps
    print(T(f"NumPy (CPU): 한 턴 {1000 * t_cpu:.2f} ms → {t_cpu / t_gpu:.1f}배", f"NumPy (CPU): one turn {1000 * t_cpu:.2f} ms → {t_cpu / t_gpu:.1f}x"))
    print(T("가장 큰 차 (칸마다 견줌):", "Largest difference (cell by cell):"))
    for k in STATE + DERIVED:
        x, y = getattr(w, k), getattr(w_gpu, k)
        diff = np.abs(x - y)
        print(T(f"  {k:6s} {diff.max():.2e}   (다른 칸 {(diff > 1e-6).mean():.2%}, 값의 범위 {x.min():.3g}~{x.max():.3g})", f"  {k:6s} {diff.max():.2e}   (cells that differ {(diff > 1e-6).mean():.2%}, value range {x.min():.3g}~{x.max():.3g})"))
    for name, pl in (("NumPy", w), ("PyTorch", w_gpu)):
        print(T(f"  {name}: 식물이 있는 땅 {(pl.plant[land] > 0).mean():.2%}, 우거진 땅 {(pl.plant[land] > 0.3).mean():.2%}, 풀 평균 {pl.plant[land].mean():.4f}, 뿌리 평균 {pl.root[land].mean():.4f}, 흙의 양분 {pl.nutr[land].mean():.4f}, 물 {pl.water.sum():.1f}", f"  {name}: land with plants {(pl.plant[land] > 0).mean():.2%}, lush land {(pl.plant[land] > 0.3).mean():.2%}, mean plants {pl.plant[land].mean():.4f}, mean roots {pl.root[land].mean():.4f}, soil nutrients {pl.nutr[land].mean():.4f}, water {pl.water.sum():.1f}"))
