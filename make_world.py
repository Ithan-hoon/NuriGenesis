"""주민 없이 세계만 돌려서 그림으로 뽑는다.

    python make_world.py --seed 1 --years 4

runs/world/seed1/ 아래에 그림과 요약이 생긴다.
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np

from nuri import picture as pic
from nuri.planet import Planet, PlanetConfig

p = argparse.ArgumentParser()
p.add_argument("--seed", type=int, default=1)
p.add_argument("--size", type=int, default=256)
p.add_argument("--years", type=int, default=4, help="식물을 심은 뒤 돌릴 햇수 (마지막 한 해를 그림으로 남긴다)")
p.add_argument("--frames", type=int, default=40, help="기록할 때 한 해에 남길 프레임 수")
p.add_argument("--out", default="runs/world")
p.add_argument("--no-plants", action="store_true", help="식물을 심지 않는다 (세계만 확인)")
p.add_argument("--record", action="store_true", help="Unity에서 볼 기록 파일도 남긴다")
a = p.parse_args()

cfg = PlanetConfig(seed=a.seed, width=a.size, height=a.size)
w = Planet(cfg)
out = Path(a.out) / f"seed{a.seed}"
out.mkdir(parents=True, exist_ok=True)
t0 = time.time()
for _ in range(cfg.year):  # 빈 세계를 한 해 먼저 돌려 물과 흙이 자리를 잡게 한다
    w.step()
spot = (0, 0) if a.no_plants else w.sow()
base = w.t
print(f"첫 식물을 심은 곳: 줄 {spot[0]}, 칸 {spot[1]} (위도 {w.lat[spot]:+.2f})", flush=True)

pic.save_png(out / "terrain.png", pic.to_u8(pic.terrain(w), 2 if a.size <= 256 else 1))

rec = None
if a.record:
    from nuri.planet_replay import PlanetRecorder

    rec = PlanetRecorder(out / "world.nurw", w, every=cfg.year // a.frames)

last = (a.years - 1) * cfg.year
kind_shots = {a.years * cfg.year * k // 4 for k in (1, 2, 3, 4)}
kinds = []
shots = {last + cfg.year * k // 4: name for k, name in ((1, "여름"), (2, "가을"), (3, "겨울"), (4, "봄"))}  # 북반구 기준
views, heats, rows = [], [], []
rain_acc = np.zeros_like(w.rain)
for step in range(1, a.years * cfg.year + 1):
    w.step()
    if rec:
        rec.maybe_write(w)
    if step > last:
        rain_acc += w.rain
    if step % (cfg.year // 4) == 0:
        rows.append(w.summary())
    if step in kind_shots:
        kinds.append(pic.kinds(w))
    if step % cfg.year == 0:
        r = rows[-1]
        print(f"  {step // cfg.year}년: 식물이 있는 땅 {r['plant_land']:.0%}, 좋아하는 기온 {r.get('gene_temp_p05', 0):.0f}~{r.get('gene_temp_p95', 0):.0f}도, 폭 {r.get('gene_width_p05', 0):.0f}~{r.get('gene_width_p95', 0):.0f}, 물 욕심 {r.get('gene_thirst_p05', 0):.2f}~{r.get('gene_thirst_p95', 0):.2f}, 씨 버티기 {r.get('gene_dorm_p05', 0):.2f}~{r.get('gene_dorm_p95', 0):.2f}, 흙의 양분 {r['nutr_mean']:.2f}, 호수 {r['lake_land']:.0%} ({time.time() - t0:.0f}초)", flush=True)
    if step in shots:
        views.append(pic.view(w))
        heats.append(pic.heat(w))
if rec:
    rec.close()

big = 2 if a.size <= 256 else 1
pic.save_png(out / "seasons.png", pic.to_u8(pic.grid(views, 2), big))
pic.save_png(out / "plants.png", pic.to_u8(pic.grid(kinds, 2), big))
pic.save_png(out / "temperature.png", pic.to_u8(pic.grid(heats, 4)))
pic.save_png(out / "rain.png", pic.to_u8(pic.rainmap(w, rain_acc), big))
(out / "summary.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")

for r in rows[-4:]:
    print(
        f"{r['year']:.2f}년 계절 {r['season']:+.0f} | 땅 평균 {r['temp_land_mean']:5.1f}도 얼음 {r['frozen_land']:.0%} 눈 {r['snow_land']:.0%} | "
        f"호수 {r['lake_land']:.1%} 젖은 땅 {r['wet_land']:.0%} 흙 물기 {r['soil_mean']:.2f} | 풀 평균 {r['grass_mean']:.2f} 푸른 땅 {r['green_land']:.0%}"
    )
print(f"땅 {w.land.mean():.0%}, {time.time() - t0:.0f}초 → {out}")
