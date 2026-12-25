"""세계의 CPU 판(planet.py)과 GPU 판(planet_gpu.py)을 같은 세계에서 같은 만큼 돌려 견준다.

예: python check_planet_gpu.py --world runs/worlds/planet_256_seed1_y25_colony.pkl --steps 400
     python check_planet_gpu.py --size 64 --steps 2000   (새 세계를 만들어 첫 식물을 심고 견준다)
"""
import argparse, copy, pickle, time
from pathlib import Path

import numpy as np
import torch

from nuri.planet import Planet, PlanetConfig
from nuri.planet_gpu import PlanetGPU, STATE, DERIVED

p = argparse.ArgumentParser()
p.add_argument("--world", default="")
p.add_argument("--size", type=int, default=64)
p.add_argument("--seed", type=int, default=1)
p.add_argument("--steps", type=int, default=400)
p.add_argument("--device", default="")
p.add_argument("--no-cpu", action="store_true", help="GPU 판의 시간만 잰다")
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
print(f"세계 {H}x{W}, {w.t}턴째에서 {a.steps}턴, 식물이 있는 땅 {(w.plant[land] > 0).mean():.0%}")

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
print(f"PyTorch ({g.dev}): 한 턴 {1000 * t_gpu:.2f} ms")
if not a.no_cpu:
    t = time.perf_counter()
    for _ in range(a.steps):
        w.step()
    t_cpu = (time.perf_counter() - t) / a.steps
    print(f"NumPy (CPU): 한 턴 {1000 * t_cpu:.2f} ms → {t_cpu / t_gpu:.1f}배")
    print("가장 큰 차 (칸마다 견줌):")
    for k in STATE + DERIVED:
        x, y = getattr(w, k), getattr(w_gpu, k)
        diff = np.abs(x - y)
        print(f"  {k:6s} {diff.max():.2e}   (다른 칸 {(diff > 1e-6).mean():.2%}, 값의 범위 {x.min():.3g}~{x.max():.3g})")
    for name, pl in (("NumPy", w), ("PyTorch", w_gpu)):
        print(f"  {name}: 식물이 있는 땅 {(pl.plant[land] > 0).mean():.2%}, 우거진 땅 {(pl.plant[land] > 0.3).mean():.2%}, 풀 평균 {pl.plant[land].mean():.4f}, 뿌리 평균 {pl.root[land].mean():.4f}, 흙의 양분 {pl.nutr[land].mean():.4f}, 물 {pl.water.sum():.1f}")
