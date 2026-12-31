"""식물만 키운 세계를 만들어 저장한다 (make_life.py --world 로 가져다 쓴다)."""
import argparse, pickle, sys, time
from pathlib import Path
from nuri.lang import T
from nuri.planet import Planet, PlanetConfig

p = argparse.ArgumentParser(description=T(
    "식물만 키운 세계를 만들어 저장한다 (make_life.py --world 로 가져다 쓴다).",
    "Grows a world with plants only and saves it (use it with make_life.py --world)."))
p.add_argument("--seed", type=int, default=1, help=T("세계 (지도)의 번호", "World (map) number"))
p.add_argument("--size", type=int, default=512, help=T("세계의 크기 (한 변의 칸 수)", "World size (cells per side)"))
p.add_argument("--years", type=int, default=10, help=T("식물을 키울 햇수", "Years to grow plants"))
p.add_argument("--out", default="runs/worlds", help=T("세계 파일을 둘 폴더", "Folder for the world file"))
p.add_argument("--set", nargs="*", default=[], metavar=T("이름=값", "NAME=VALUE"), help=T(
    "세계 쪽 수치를 바꾼다 (예: --set plant_grow=0.04)", "Change world settings (e.g. --set plant_grow=0.04)"))
p.add_argument("--tag", default="", help=T("파일 이름 끝에 붙일 말", "Text added to the end of the file name"))
p.add_argument("--gpu", action="store_true", help=T(
    "그래픽카드로 계산한다 (nuri/planet_gpu.py). 규칙과 난수는 같고, 칸마다의 값은 끝자리 반올림 차이가 쌓여 CPU 판과 달라진다",
    "Compute on the graphics card (nuri/planet_gpu.py). Rules and random numbers are the same, but rounding differences add up so cell values drift from the CPU version"))
a = p.parse_args()
t0 = time.time()
cfg = PlanetConfig(seed=a.seed, width=a.size, height=a.size)
for kv in a.set:
    k, v = kv.split("=")
    setattr(cfg, k, type(getattr(cfg, k))(v))
w = Planet(cfg)
if a.gpu:
    from nuri.planet_gpu import PlanetGPU

    g = PlanetGPU(w)
    g.run(w.cfg.year)
    w.sow()
    for y in range(a.years):
        g.run(w.cfg.year)
        print(T(f"  {y + 1}년 ({time.time() - t0:.0f}초)", f"  year {y + 1} ({time.time() - t0:.0f} s)"), flush=True)
else:
    for _ in range(w.cfg.year):
        w.step()
    w.sow()
    for y in range(a.years):
        for _ in range(w.cfg.year):
            w.step()
        print(T(f"  {y + 1}년 ({time.time() - t0:.0f}초)", f"  year {y + 1} ({time.time() - t0:.0f} s)"), flush=True)
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
f = out / f"planet_{a.size}_seed{a.seed}_y{a.years}{a.tag}.pkl"
f.write_bytes(pickle.dumps(w))
land = w.land
print(T(f"식물만 {a.years}년 키움 ({time.time() - t0:.0f}초) → {f}: 땅 {land.sum()}칸, 식물이 있는 땅 {(w.plant[land] > 0).mean():.0%}, 우거진 땅 {(w.plant[land] > 0.3).mean():.0%}", f"Grew plants only for {a.years} years ({time.time() - t0:.0f} s) → {f}: land {land.sum()} cells, land with plants {(w.plant[land] > 0).mean():.0%}, lush land {(w.plant[land] > 0.3).mean():.0%}"), flush=True)
