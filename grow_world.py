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
a = p.parse_args()
t0 = time.time()
cfg = PlanetConfig(seed=a.seed, width=a.size, height=a.size)
for kv in a.set:
    k, v = kv.split("=")
    setattr(cfg, k, type(getattr(cfg, k))(v))
w = Planet(cfg)
for _ in range(w.cfg.year):
    w.step()
w.sow()
for _ in range(a.years * w.cfg.year):
    w.step()
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
f = out / f"planet_{a.size}_seed{a.seed}_y{a.years}{a.tag}.pkl"
f.write_bytes(pickle.dumps(w))
land = w.land
print(f"식물만 {a.years}년 키움 ({time.time() - t0:.0f}초) → {f}: 땅 {land.sum()}칸, 식물이 있는 땅 {(w.plant[land] > 0).mean():.0%}, 우거진 땅 {(w.plant[land] > 0.3).mean():.0%}", flush=True)
