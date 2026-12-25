"""식물만 키운 세계를 만들어 저장한다 (make_life.py --world 로 가져다 쓴다)."""
import argparse, pickle, sys, time
from pathlib import Path
from nuri.planet import Planet, PlanetConfig

p = argparse.ArgumentParser()
p.add_argument("--seed", type=int, default=1)
p.add_argument("--size", type=int, default=512)
p.add_argument("--years", type=int, default=10)
p.add_argument("--out", default="runs/worlds")
p.add_argument("--set", nargs="*", default=[], metavar="이름=값", help="세계 쪽 수치를 바꾼다 (예: --set plant_grow=0.04)")
p.add_argument("--tag", default="", help="파일 이름 끝에 붙일 말")
p.add_argument("--gpu", action="store_true", help="그래픽카드로 계산한다 (nuri/planet_gpu.py). 규칙과 난수는 같고, 칸마다의 값은 끝자리 반올림 차이가 쌓여 CPU 판과 달라진다")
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
        print(f"  {y + 1}년 ({time.time() - t0:.0f}초)", flush=True)
else:
    for _ in range(w.cfg.year):
        w.step()
    w.sow()
    for y in range(a.years):
        for _ in range(w.cfg.year):
            w.step()
        print(f"  {y + 1}년 ({time.time() - t0:.0f}초)", flush=True)
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
f = out / f"planet_{a.size}_seed{a.seed}_y{a.years}{a.tag}.pkl"
f.write_bytes(pickle.dumps(w))
land = w.land
print(f"식물만 {a.years}년 키움 ({time.time() - t0:.0f}초) → {f}: 땅 {land.sum()}칸, 식물이 있는 땅 {(w.plant[land] > 0).mean():.0%}, 우거진 땅 {(w.plant[land] > 0.3).mean():.0%}", flush=True)
