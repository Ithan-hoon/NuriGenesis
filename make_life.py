"""세계에 식물을 키운 뒤 주민을 올려서 돌린다.

    python make_life.py --seed 1 --plant-years 10 --years 10
    python make_life.py --config configs/1판.toml          (설정 파일로. 명령줄에 적은 옵션이 파일보다 먼저다)

도는 중에 멈추려면 기록 폴더 (runs/.../seedN)에 stop 이라는 이름의 파일을 둔다. 그 턴까지의 세계와 주민을 저장하고 끝낸다.
반 해마다도 저장한다 (pause.pkl). 강제로 꺼졌으면 마지막으로 저장한 자리에서 이을 수 있다.

    python make_life.py --config configs/1판.toml --years 0   (끝을 정하지 않고 돈다. 주민이 0이 되거나 stop 파일을 두면 끝난다)
끝없이 돌 때는 기록을 반 해짜리 조각 파일로 나눠 쌓는다 (pieces/). 최근 --recent-gb 만큼만 두고 오래된 조각부터 지우되,
--sample-every 해마다 --sample-years 해치는 samples/ 로 옮겨 지우지 않는다. 반 해 통계는 stats/y000000.jsonl 에 한 줄씩 쌓이고, --stats-years 해 (1,000해)마다 새 파일로 넘어간다 (stats/y001000.jsonl ...).
    python make_life.py --continue runs/.../seedN          (멈춘 자리에서 잇는다. 설정은 그 폴더의 config.toml)

식물만 키운 세계는 runs/life/seedN/planet.pkl 에 저장해 두고 다음에 다시 쓴다.
"""

import argparse
import itertools
import json
import lzma
import os
import pickle
import subprocess
import threading
import time
from collections import Counter
from pathlib import Path

import numpy as np

from nuri import picture as pic
from nuri import life as life_mod
from nuri import settings
from nuri.lang import T
from nuri.life import FLESH, G_BABY, G_SIZE, G_SPEED, G_SWIM, Life, LifeConfig
from nuri.planet import Planet, PlanetConfig

p = argparse.ArgumentParser(description=T(
    "세계에 식물을 키운 뒤 주민을 올려서 돌린다. 도는 중에 멈추려면 기록 폴더에 stop 이라는 이름의 파일을 둔다.",
    "Grows plants on a world, places residents and runs it. To stop a run, put a file named stop in its recording folder."))
p.add_argument("--seed", type=int, default=1, help=T(
    "세계 (지도)의 번호. --life-seed 를 주지 않으면 주민의 번호도 이것이다",
    "World (map) number. Also the resident number unless --life-seed is given"))
p.add_argument("--life-seed", type=int, default=None, help=T(
    "주민의 번호: 처음 주민의 뇌와 자리, 보충으로 들어오는 주민, 변이를 정한다. 주지 않으면 --seed 와 같다. 같은 세계에서 주민의 운만 바꿔 돌릴 때 쓴다",
    "Resident number: sets the first residents' brains and positions, the residents added by seeding, and mutations. Defaults to --seed. Use it to rerun the same world with different luck for the residents"))
p.add_argument("--size", type=int, default=256, help=T("세계의 크기 (한 변의 칸 수)", "World size (cells per side)"))
p.add_argument("--plant-years", type=int, default=10, help=T(
    "주민을 올리기 전에 식물만 키우는 햇수", "Years to grow plants only, before residents are placed"))
p.add_argument("--years", type=int, default=10, help=T(
    "주민을 올린 뒤 돌릴 햇수 (0이면 끝을 정하지 않는다)", "Years to run after residents are placed (0 = no end)"))
p.add_argument("--pieces", action=argparse.BooleanOptionalAction, default=False, help=T(
    "기록을 반 해짜리 조각 파일로 나눠 쌓는다 (--years 0 이면 늘 그렇게 한다)",
    "Record in half-year piece files (always on with --years 0)"))
p.add_argument("--recent-gb", type=float, default=300.0, help=T(
    "조각으로 쌓을 때: 최근 기록을 이만큼만 둔다 (GB). 넘으면 오래된 조각부터 지운다",
    "With pieces: keep only this much recent recording (GB). Older pieces are deleted first"))
p.add_argument("--stats-years", type=int, default=1000, help=T(
    "반 해 통계를 이 햇수마다 새 파일로 나눠 적는다 (stats/y000000.jsonl, y001000.jsonl ...). 파일 하나가 너무 커지지 않게",
    "Start a new half-year statistics file every this many years (stats/y000000.jsonl, y001000.jsonl ...), so no single file grows too large"))
p.add_argument("--sample-every", type=int, default=100, help=T(
    "조각으로 쌓을 때: 이 햇수마다 표본을 남긴다 (0이면 남기지 않는다)",
    "With pieces: keep a sample every this many years (0 = none)"))
p.add_argument("--sample-years", type=int, default=1, help=T(
    "조각으로 쌓을 때: 표본 하나의 길이 (해)", "With pieces: length of one sample (years)"))
p.add_argument("--pop", type=int, default=300, help=T(
    "처음 주민 수이자 창세 보충 하한", "Number of residents at the start, and the floor that seeding refills to"))
p.add_argument("--frames", type=int, default=200, help=T(
    "기록할 때 한 해에 남길 그림 수 (200 = 10턴마다)", "Images recorded per year (200 = every 10 turns)"))
p.add_argument("--resume", default="", help=T(
    "저장해 둔 세계와 주민(state.pkl)에서 이어서 돌린다", "Continue from a saved world and residents (state.pkl)"))
p.add_argument("--no-record", action="store_true", help=T(
    "Unity용 기록을 남기지 않는다", "Do not write the recording for the Unity viewer"))
p.add_argument("--record-years", type=float, default=2.0, help=T(
    "마지막 몇 해를 기록할지", "How many of the last years to record"))
p.add_argument("--no-body", action="store_true", help=T(
    "몸과 성장을 끈다 (첫 판과 비교용)", "Turn off bodies and growth (to compare with the first small world)"))
p.add_argument("--out", default="runs/life", help=T(
    "기록을 쌓을 폴더 (그 아래 seedN)", "Folder for the output (under it, seedN)"))
p.add_argument("--name", default="", help=T(
    "세상의 이름. 주면 기록을 runs/이름 에 바로 쌓는다 (같은 이름이 이미 있으면 시작하지 않는다). 안 주면 --out 아래 seedN 에 쌓는다",
    "Name of the world. If given, output goes straight to runs/NAME (the run does not start if that name exists). Otherwise it goes to seedN under --out"))
p.add_argument("--island", type=float, default=0.0, help=T(
    "섬의 반지름 (세계 너비에 대한 비율, 0이면 없음)", "Radius of the island (as a share of the world's width, 0 = none)"))
p.add_argument("--settle-year", type=float, default=3.0, help=T(
    "본토 주민을 섬으로 옮기는 해", "Year in which mainland residents are moved to the island"))
p.add_argument("--settlers", type=int, default=150, help=T("섬으로 옮기는 주민 수", "Number of residents moved to the island"))
p.add_argument("--plant-energy", type=float, default=None, help=T(
    "식물 1을 먹으면 얻는 에너지 (안 적으면 설정 파일이나 코드의 기본값)",
    "Energy gained from eating 1 of plant (default: the settings file or the code)"))
p.add_argument("--no-seed", action="store_true", help=T(
    "창세 보충을 끈다 (처음 놓은 주민만으로 간다)", "Turn off seeding (only the first residents, no refills)"))
p.add_argument("--gpu", action=argparse.BooleanOptionalAction, default=False, help=T(
    "세계와 주민의 눈·코를 그래픽카드로 계산한다 (규칙은 같다. nuri/planet_gpu.py, nuri/life_gpu.py)",
    "Compute the world and the residents' sight and smell on the graphics card (same rules. nuri/planet_gpu.py, nuri/life_gpu.py)"))
p.add_argument("--world", default="", help=T(
    "키워 둔 세계 파일(planet_*.pkl)을 가져다 쓴다", "Use a world grown earlier (planet_*.pkl)"))
p.add_argument("--set", nargs="*", default=[], metavar=T("이름=값", "NAME=VALUE"), help=T(
    "주민 쪽 수치를 바꾼다 (예: --set plant_energy=90 cost_repro=1)",
    "Change resident settings (e.g. --set plant_energy=90 cost_repro=1)"))
p.add_argument("--config", default="", help=T(
    "설정 파일 (TOML). 실행·세계·주민의 값을 여기서 읽는다. 없는 값은 코드의 기본값",
    "Settings file (TOML) for the run, the world and the residents. Missing values fall back to the code's defaults"))
p.add_argument("--continue", dest="cont", default="", metavar=T("폴더", "FOLDER"), help=T(
    "stop 파일로 멈춰 둔 실행을 그 자리에서 잇는다 (기록 폴더 runs/.../seedN). 설정은 그 폴더의 config.toml에서 읽는다",
    "Continue a run that was stopped with a stop file (its recording folder, runs/.../seedN). Settings are read from config.toml in that folder"))
conf = {"run": {}, "planet": {}, "life": {}}
pre, _ = p.parse_known_args()
if pre.cont and not pre.config:
    pre.config = str(Path(pre.cont) / "config.toml")
if pre.config:
    conf = settings.load(pre.config)
    known = {x.dest for x in p._actions}
    for k in conf["run"]:
        if k not in known:
            raise SystemExit(T(f"그런 실행 설정은 없다: {k}", f"No such run setting: {k}"))
    p.set_defaults(**conf["run"])  # 명령줄에 적은 것이 파일보다 먼저다
a = p.parse_args()
if a.world:
    a.world = a.world.format(seed=a.seed)  # 설정 파일에는 케이스 번호 자리를 {seed}로 적을 수 있다

if a.name and not a.cont:
    if a.name != a.name.strip() or a.name in (".", "..") or any(c in a.name for c in '/\\:*?"<>|'):
        raise SystemExit(T(f"세상의 이름으로 쓸 수 없다 (폴더 이름이 된다): {a.name!r}", f"Cannot be used as a world name (it becomes a folder name): {a.name!r}"))
    out = Path("runs") / a.name
    if out.exists() and any(out.iterdir()):
        raise SystemExit(T(f"그 이름의 세상이 이미 있다: {out} (이으려면 --continue {out.as_posix()})", f"A world with that name already exists: {out} (to continue it: --continue {out.as_posix()})"))
else:
    out = Path(a.cont) if a.cont else Path(a.out) / (f"seed{a.seed}" if a.life_seed is None or a.life_seed == a.seed else f"seed{a.seed}_life{a.life_seed}")
out.mkdir(parents=True, exist_ok=True)
stop_file = out / "stop"  # 이 파일이 생기면 그 턴까지를 저장하고 끝낸다
stop_file.unlink(missing_ok=True)  # 전에 남은 것이 있으면 치운다
t0 = time.time()
saved = Path(a.world) if a.world else out / f"planet_{a.size}_y{a.plant_years}.pkl"
resumed, pause = None, None
if a.cont:
    if a.set or a.resume:
        raise SystemExit(T("멈춰 둔 실행을 이을 때는 수치를 바꾸거나 다른 상태를 읽을 수 없다 (--set, --resume)", "When continuing a stopped run, settings cannot be changed and another state cannot be loaded (--set, --resume)"))
    if not (out / "pause.pkl").exists():
        raise SystemExit(T(f"이을 것이 없다 (pause.pkl이 없다. 끝까지 돈 실행이거나 첫 반 해도 못 채운 실행이다): {out}", f"Nothing to continue (no pause.pkl: the run finished, or did not reach its first half year): {out}"))
    pause = pickle.loads((out / "pause.pkl").read_bytes())
    w, resumed = pause.pop("world"), pause.pop("life")
    if getattr(resumed, "genome_width", resumed.genome.shape[1]) != life_mod.N_PARAMS:
        raise SystemExit(T("저장한 주민의 뇌와 지금의 뇌는 모양이 다르다. 이어 돌릴 수 없다.", "The saved residents' brains have a different shape from the current code. Cannot continue."))
    print(T(f"멈춘 자리에서 이음: {out} (주민을 올린 뒤 {pause['step'] / w.cfg.year:.2f}년, 주민 {len(resumed.genome)}마리)", f"Continuing where it stopped: {out} (year {pause['step'] / w.cfg.year:.2f} after residents were placed, {len(resumed.genome)} residents)"), flush=True)
elif a.resume:
    w, resumed = pickle.loads(Path(a.resume).read_bytes())
    g, k = resumed.genome, len(resumed.genome)
    if getattr(resumed, "genome_width", g.shape[1]) != life_mod.N_PARAMS:
        raise SystemExit(T("저장한 주민의 뇌와 지금의 뇌는 모양이 다르다 (눈과 행동이 바뀌었다). 이어 돌릴 수 없으니 새로 시작해야 한다.", "The saved residents' brains have a different shape from the current code (sight and actions changed). Cannot continue; start a new run."))
    resumed.last_mind = np.zeros((k, life_mod.N_MIND), dtype=np.uint8)
    if not hasattr(resumed, "bitten"):
        resumed.bitten = np.zeros(k, dtype=bool)
    print(T(f"이어서 돌림: {a.resume} ({w.t / w.cfg.year:.1f}년째, 주민 {k}마리)", f"Resuming: {a.resume} (world year {w.t / w.cfg.year:.1f}, {k} residents)"), flush=True)
elif saved.exists():
    w = pickle.loads(saved.read_bytes())
    print(T(f"저장해 둔 세계를 읽음: {saved}", f"Loaded a saved world: {saved}"), flush=True)
else:
    pcfg = PlanetConfig(seed=a.seed, width=a.size, height=a.size, island=a.island)
    settings.apply(pcfg, conf["planet"], T("세계", "world"))
    w = Planet(pcfg)
    year = w.cfg.year
    for _ in range(year):
        w.step()
    w.sow()
    for _ in range(a.plant_years * year):
        w.step()
    saved.write_bytes(pickle.dumps(w))
    print(T(f"식물만 {a.plant_years}년 키움 ({time.time() - t0:.0f}초) → {saved}", f"Grew plants only for {a.plant_years} years ({time.time() - t0:.0f} s) → {saved}"), flush=True)
diff = settings.differences(w.cfg, conf["planet"])
if diff:
    print(T("주의: 가져다 쓴 세계는 설정 파일과 다른 값으로 만들어졌다 (세계의 값을 그대로 쓴다): ", "Warning: the loaded world was made with values different from the settings file (the world's values are kept): ") + "; ".join(diff), flush=True)
year = w.cfg.year
land = w.land
island = getattr(w, "island", np.zeros_like(land))
if island.any():
    print(T(f"섬: {island.sum()}칸 (본토 {(land & ~island).sum()}칸), 식물이 있는 섬 땅 {(w.plant[island] > 0).mean():.0%}", f"Island: {island.sum()} cells (mainland {(land & ~island).sum()} cells), island land with plants {(w.plant[island] > 0).mean():.0%}"), flush=True)
print(T(f"주민을 올리기 전: 식물이 있는 땅 {(w.plant[land] > 0).mean():.0%}, 우거진 땅 {(w.plant[land] > 0.3).mean():.0%}, 흙의 양분 {w.nutr[land].mean():.2f}", f"Before residents: land with plants {(w.plant[land] > 0).mean():.0%}, lush land {(w.plant[land] > 0.3).mean():.0%}, soil nutrients {w.nutr[land].mean():.2f}"), flush=True)

sh = w.shallow
print(T(f"얕은 바다 {sh.sum()}칸 (땅 {land.sum()}칸), 해초가 있는 얕은 바다 {(w.plant[sh] > 0).mean():.0%}, 우거진 곳 {(w.plant[sh] > 0.3).mean():.0%}, 물살이 유전자: 땅 {w.gene[land & (w.plant > 0.05)][:, 4].mean():.2f} / 바다 {w.gene[sh & (w.plant > 0.05)][:, 4].mean() if (sh & (w.plant > 0.05)).any() else 0:.2f}", f"Shallow sea {sh.sum()} cells (land {land.sum()} cells), shallow sea with seaweed {(w.plant[sh] > 0).mean():.0%}, lush {(w.plant[sh] > 0.3).mean():.0%}, water-living gene: land {w.gene[land & (w.plant > 0.05)][:, 4].mean():.2f} / sea {w.gene[sh & (w.plant > 0.05)][:, 4].mean() if (sh & (w.plant > 0.05)).any() else 0:.2f}"), flush=True)
lcfg = LifeConfig(seed=a.seed if a.life_seed is None else a.life_seed, init_pop=a.pop, min_pop=0 if a.no_seed else a.pop, body_mode=not a.no_body)
settings.apply(lcfg, conf["life"], T("주민", "resident"))
if not a.cont:
    print(T(f"번호: 세계 {a.seed}, 주민 {lcfg.seed}", f"Numbers: world {a.seed}, residents {lcfg.seed}"), flush=True)
if a.plant_energy is not None:
    lcfg.plant_energy = a.plant_energy
for kv in a.set:
    k, v = kv.split("=")
    if not hasattr(lcfg, k):
        raise SystemExit(T(f"그런 수치는 없다: {k}", f"No such setting: {k}"))
    setattr(lcfg, k, type(getattr(lcfg, k))(float(v)))
if a.set:
    print(T("바꾼 수치: ", "Changed settings: ") + ", ".join(a.set), flush=True)
    (out / "changed.txt").write_text("\n".join(a.set), encoding="utf-8")
life = resumed if a.cont else Life(w, lcfg)  # 멈춘 자리에서 이을 때는 저장한 주민과 그 설정을 그대로 쓴다
if resumed is not None and not a.cont:
    life = resumed
    settings.apply(life.cfg, conf["life"], T("주민", "resident"))  # 이어 돌릴 때도 설정 파일의 값을 덮어쓴다
    for kv in a.set:  # 이어 돌릴 때 바꾼 수치는 저장된 주민의 설정에 덮어쓴다
        k, v = kv.split("=")
        setattr(life.cfg, k, type(getattr(lcfg, k))(float(v)))
if not a.cont:
    settings.dump(out / "config.toml", w.cfg, life.cfg, vars(a), title=T(f"이 실행에 쓰인 값 전부 ({out.as_posix()})", f"All the values used in this run ({out.as_posix()})"))  # 기록 옆에 그때의 설정을 남긴다


def code_stamp() -> dict:
    """지금 돌리는 코드가 git의 어느 커밋인지. 커밋하지 않고 고친 데가 있으면 dirty가 참이다 (그러면 그 커밋만으로는 같은 코드를 못 되찾는다)."""
    here = Path(__file__).resolve().parent
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=here, capture_output=True, text=True, timeout=20, check=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=here, capture_output=True, text=True, timeout=20, check=True).stdout.strip())
        return {"commit": head, "dirty": dirty}
    except Exception:
        return {"commit": "", "dirty": False}  # git이 없거나 저장소가 아니다


def code_name(c: dict) -> str:
    return c["commit"][:7] + (T(" + 커밋하지 않은 고침", " + uncommitted changes") if c["dirty"] else "") if c["commit"] else T("git 연동 안 됨", "no git")


code = code_stamp()
print(T("코드: ", "Code: ") + code_name(code) + ("" if code["commit"] else T(" (어느 코드로 돌았는지는 기록에 남지 않는다)", " (which code ran is not recorded)")), flush=True)
if pause and pause.get("code") and pause["code"] != code:
    print(T(f"주의: 멈추기 전과 코드가 다르다 (앞: {code_name(pause['code'])}, 지금: {code_name(code)}). 규칙이 바뀌었으면 앞과 뒤가 다른 세상이다.", f"Warning: the code differs from before the stop (before: {code_name(pause['code'])}, now: {code_name(code)}). If the rules changed, the two parts are different worlds."), flush=True)
with open(out / "code.jsonl", "a" if a.cont else "w", encoding="utf-8") as f:  # 시작하거나 이을 때마다 한 줄: 어느 턴부터 어느 코드로 돌았나
    f.write(json.dumps({"step": pause["step"] if pause else 0, **code, "when": time.strftime("%Y-%m-%d %H:%M:%S")}, ensure_ascii=False) + "\n")
rec = None
half = year // 2
pieces = a.pieces or a.years == 0  # 끝없이 돌 때는 늘 조각으로 쌓는다
if not a.no_record and not (pause and pause["rec"] is None):
    from nuri.planet_replay import PieceRecorder, PlanetRecorder

    life_start = w.t - (pause["step"] if pause else 0)  # 주민을 올린 턴 (세계의 턴으로). 기록의 머리말에 적어 뷰어가 누리력을 세게 한다

    if pieces:
        rec = PieceRecorder(out, w, every=year // a.frames, life=life, piece_steps=half, recent_gb=a.recent_gb, sample_every=a.sample_every, sample_years=a.sample_years, resume=pause["rec"] if pause else None, life_start=life_start)
    elif pause:
        rec = PlanetRecorder(out / "world.nurw", w, every=year // a.frames, life=life, start=pause["rec"]["start"], append=True, first=pause["rec"]["first"], offset=pause["rec"]["offset"])
    else:
        rec = PlanetRecorder(out / "world.nurw", w, every=year // a.frames, life=life, start=w.t + int(max(0.0, a.years - a.record_years) * year), life_start=life_start)

# 반 해 통계는 나오는 대로 stats/ 아래의 파일에 한 줄씩 적는다 (끝없이 돌아도 메모리에 쌓이지 않는다).
# 파일 하나에 --stats-years 해치. 이름의 숫자는 그 파일이 시작하는 해다: y000000.jsonl 에는 0.5해부터 1000.0해까지의 줄이 든다.
stats_dir = out / "stats"
stats_dir.mkdir(exist_ok=True)


def stats_name(step: int) -> str:
    """step 턴에 끝난 반 해의 줄이 들어갈 파일"""
    span = max(1, a.stats_years)
    return f"y{max(0, step - half) // year // span * span:06d}.jsonl"


def stats_files() -> list:
    return sorted(stats_dir.glob("y*.jsonl"))


if pause:
    stats_now = pause.get("stats_file", "y000000.jsonl")
    if "stats_file" not in pause and (out / "life.jsonl").exists():  # 2026-12-30 전의 실행: 통계가 life.jsonl 하나였다
        os.replace(out / "life.jsonl", stats_dir / stats_now)
    for f in stats_files():
        if f.name > stats_now:
            f.unlink()  # 저장한 뒤에 새로 생긴 파일은 버린다
    stats = open(stats_dir / stats_now, "r+b")
    stats.truncate(pause["stats_offset"])  # 저장한 뒤에 더 적힌 줄은 버린다
    stats.seek(0, 2)
else:
    for f in stats_files():
        f.unlink()
    stats_now = stats_name(0)
    stats = open(stats_dir / stats_now, "wb")
acc = pause["acc"] if pause else Counter()
spawned_total = pause["spawned_total"] if pause else 0
died_out = pause["died_out"] if pause else False
stopped, stop_at = False, 0


sample_job = None  # 표본의 상태를 옆에서 압축해 쓰는 일 (13초쯤 걸린다. 그동안 세상은 멈추지 않고 돈다)


def write_sample_state(to: Path, blob: bytes) -> None:
    t = time.time()
    with open(to / "state.pkl.xz.tmp", "wb") as f:  # 다 쓴 다음에 이름을 바꾼다
        f.write(lzma.compress(blob, preset=6))
        f.flush()
        os.fsync(f.fileno())
    os.replace(to / "state.pkl.xz.tmp", to / "state.pkl.xz")
    print(T(f"표본의 상태를 남김: {to.name} ({(to / 'state.pkl.xz').stat().st_size / 1e6:.0f}MB, 옆에서 {time.time() - t:.1f}초)", f"Saved the sample's state: {to.name} ({(to / 'state.pkl.xz').stat().st_size / 1e6:.0f}MB, {time.time() - t:.1f} s in the background)"), flush=True)


def save_point(done: int) -> None:
    """여기까지를 pause.pkl에 남긴다 (세계, 주민, 반 해 통계의 모으던 것, 기록의 자리). 이 파일이 있으면 이을 수 있는 실행이다."""
    gpu, life.gpu = life.gpu, None  # 그래픽카드의 것은 저장하지 않는다
    t_a = time.time()
    stats.flush()
    os.fsync(stats.fileno())
    info = {"world": w, "life": life, "step": done, "acc": acc, "died_out": died_out, "rec": rec.state() if rec else None, "stats_offset": stats.tell(), "stats_file": stats_now, "spawned_total": spawned_total, "code": code}
    tmp = out / "pause.pkl.tmp"
    t_b = time.time()
    with open(tmp, "wb") as f:  # 다 쓴 다음에 이름을 바꾼다. 쓰는 중에 꺼져도 앞의 것이 남는다
        blob = pickle.dumps(info)
        t_c = time.time()
        f.write(blob)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, out / "pause.pkl")
    t_d = time.time()
    span = int(a.sample_every * year)
    if pieces and span > 0 and done % span == 0:  # 표본이 시작되는 해의 상태는 따로 남긴다 (지우지 않는다. 그 해로 돌아가 다시 돌릴 때 쓴다)
        to = out / "samples" / f"{done // year}year"
        to.mkdir(parents=True, exist_ok=True)
        global sample_job
        if sample_job is not None:
            sample_job.join()  # 앞의 것이 아직 안 끝났으면 기다린다 (표본 사이가 아주 짧을 때만)
        sample_job = threading.Thread(target=write_sample_state, args=(to, blob))
        sample_job.start()
    t_e = time.time()
    print(T(f"저장 {t_e - t_a:.2f}초 (기록 파일 맞추기 {t_b - t_a:.2f}, 상태 묶기 {t_c - t_b:.2f}, 디스크에 쓰기 {t_d - t_c:.2f}, 표본의 상태 넘기기 {t_e - t_d:.2f}), {len(blob) / 1e6:.0f}MB, 주민 {life.n}마리", f"Save {t_e - t_a:.2f} s (syncing the recording {t_b - t_a:.2f}, packing the state {t_c - t_b:.2f}, writing to disk {t_d - t_c:.2f}, handing off the sample's state {t_e - t_d:.2f}), {len(blob) / 1e6:.0f}MB, {life.n} residents"), flush=True)
    life.gpu = gpu


gw = None
life.gpu = None
if a.gpu:
    import torch
    from nuri.life_gpu import SenseGPU
    from nuri.planet_gpu import PlanetGPU

    gw = PlanetGPU(w)
    life.gpu = SenseGPU(life)
    if rec:
        from nuri.picture_gpu import Painter

        rec.painter = Painter(w, gw.dev)
    print(T(f"그래픽카드로 계산: {gw.dev}", f"Computing on the graphics card: {gw.dev}"), flush=True)
first_step = pause["step"] + 1 if pause else 1
if pieces and not pause:
    save_point(0)  # 주민을 올린 그 순간 (0해의 상태)
for step in itertools.count(first_step) if a.years == 0 else range(first_step, a.years * year + 1):
    if stop_file.exists():
        stopped, stop_at = True, step - 1
        save_point(stop_at)
        break
    if gw is not None:
        gw.run(1)  # 주민이 건드린 세계를 올리고, 한 스텝 돌리고, 내린다
        if step % 200 == 0:
            torch.cuda.empty_cache()  # 주민 수가 바뀔 때마다 PyTorch가 잡아 둔 메모리가 쌓인다. 가끔 돌려준다 (계산에는 영향 없다)
    else:
        w.step()
    st = life.step()
    if life.n == 0 and not died_out:
        died_out = True
        life.seeding = False  # 주민이 0이 되면 끝이다: 보충이 켜져 있었어도 (놓을 땅이 없어 못 채운 것) 그 뒤로는 넣지 않는다. 이 반 해의 끝에서 멈춘다
        print(T(f"  *** 주민이 모두 죽음: {step / year:.2f}해 ({step}턴) ***", f"  *** All residents have died: year {step / year:.2f} (turn {step}) ***"), flush=True)
    for k, v in st.items():
        if k not in ("pop", "mean_gen", "max_gen"):
            acc[k] += v
    acc["pop_sum"] += st["pop"]
    if rec:
        rec.maybe_write(w, step) if pieces else rec.maybe_write(w)
    if island.any() and step == int(a.settle_year * year):
        print(T(f"  섬으로 옮김: {life.settle(island, a.settlers, land & ~island)}마리", f"  Moved to the island: {life.settle(island, a.settlers, land & ~island)} residents"), flush=True)
    if step % half == 0:
        n = max(acc["pop_sum"], 1)
        moves = acc["forward"]
        row = {
            "year": step / year,
            "pop": st["pop"],
            "pop_mean": acc["pop_sum"] / half,
            "spawned": acc["spawned"],
            "births": acc["births"],
            "starved": acc["deaths_starve"],
            "aged": acc["deaths_age"],
            "thirst": acc["deaths_thirst"],
            "drowned": acc["deaths_drown"],
            "drinks": acc["drinks"] / n * 1000,
            "in_water": acc["in_water"] / n,
            "in_deep": acc["in_deep"] / n,
            "swim_gene": float(life.genome[:, G_SWIM].mean()) if life.n else 0.0,
            "swim_p95": float(np.quantile(life.genome[:, G_SWIM], 0.95)) if life.n else 0.0,
            "wet": float(life.wet.mean()) if life.n else 0.0,
            "seeding": bool(life.seeding),
            "seed_off_year": life.seed_off_step / year if life.seed_off_step >= 0 else None,
            "speed_gene": float(life.genome[:, G_SPEED].mean()) if life.n else 0.0,
            "stride": float((life.genome[:, G_SPEED] * life.body() ** (1 / 3)).clip(max=1).mean()) if life.n else 0.0,
            "lifespan": acc["age_at_death"] / max(acc["deaths_starve"] + acc["deaths_age"], 1),
            "size_gene": float(life.genome[:, G_SIZE].mean()) if life.n else 0.0,
            "baby_gene": float(life.genome[:, G_BABY].mean()) if life.n else 0.0,
            "body": float(life.body().mean()) if life.n else 0.0,
            "grown": float((life.hp >= 0.9 * FLESH * life.genome[:, G_SIZE]).mean()) if life.n else 0.0,
            "mean_gen": st["mean_gen"],
            "max_gen": st["max_gen"],
            "move_share": moves / n,
            "turn_share": (acc["turn_left"] + acc["turn_right"]) / n,
            "nose_gene": float(life.genome[:, life_mod.G_NOSE].mean()) if life.n else 0.0,
            "scent_gene": float(life.genome[:, life_mod.G_SCENT].mean()) if life.n else 0.0,
            "meaty": float((life.meat_smell() > 0.1).mean()) if life.n else 0.0,
            "diet": float(life.genome[:, life_mod.G_DIET].mean()) if life.n else 0.0,
            "diet_lo": float((life.genome[:, life_mod.G_DIET] < 0.25).mean()) if life.n else 0.0,
            "diet_hi": float((life.genome[:, life_mod.G_DIET] > 0.75).mean()) if life.n else 0.0,
            "tol": [float(v) for v in life.genome[:, life_mod.G_TOL : life_mod.G_TOL + 3].mean(axis=0)] if life.n else [0.0, 0.0, 0.0],
            "tox_dead": acc["deaths_tox"],
            "carrion": acc["carrion"],
            "carcass_cells": int((w.carcass > 0.05).sum()),
            "toxic_plants": float((w.gene[..., 5][w.plant > 0.05] > 0.2).mean()) if (w.plant > 0.05).any() else 0.0,
            "plant_scent": [float(v) for v in w.gene[..., 7:10][w.plant > 0.05].mean(axis=0)] if (w.plant > 0.05).any() else [0.0, 0.0, 0.0],
            "hid_gene": float(np.floor(life.genome[:, life_mod.G_HID]).mean()) if life.n else 0.0,
            "night_gene": float(life.genome[:, life_mod.G_NIGHT].mean()) if life.n else 0.0,
            "absorb_gene": float(life.genome[:, life_mod.G_ABSORB].mean()) if life.n else 0.0,
            "absorb_top": float(np.quantile(life.genome[:, life_mod.G_ABSORB], 0.95)) if life.n else 0.0,
            "absorbed": acc.get("absorbed", 0.0) / n,
            "night_eyes": float((life.genome[:, life_mod.G_NIGHT] > 0.5).mean()) if life.n else 0.0,
            "root_land": float(w.root[land].mean()),
            "plant_mean": float(w.plant[land].mean()),
            "memo_gene": float(np.floor(life.genome[:, life_mod.G_MEMO]).mean()) if life.n else 0.0,
            "fur_gene": float(life.genome[:, life_mod.G_FUR].mean()) if life.n else 0.0,
            "cold": float((life.feel()[0] > 0).mean()) if life.n else 0.0,
            "hot": float((life.feel()[1] > 0).mean()) if life.n else 0.0,
            "temp_dead": acc["deaths_temp"],
            "fov_gene": float(life.genome[:, life_mod.G_FOV].mean()) if life.n else 0.0,
            "mouth_share": acc["mouth"] / n,
            "rest_share": acc["rest"] / n,
            "repro_share": acc["reproduce"] / n,
            "repro_small": acc.get("repro_small", 0),
            "repro_tired": acc.get("repro_tired", 0),
            "repro_lean": acc.get("repro_weak", 0),
            "can_repro": float(((life.hp >= getattr(life.cfg, "repro_grown", 0.0) * FLESH * life.genome[:, G_SIZE]) & (life.weak <= 1e-9)).mean()) if life.n else 0.0,
            "holding": acc.get("holding", 0) / n,
            "swallowed": acc.get("swallowed", 0),
            "spat": acc.get("spat", 0),
            "spit_share": acc.get("spit", 0) / n,
            "torn": acc.get("torn", 0.0),
            "mouth_hit": acc["mouth_hit"] / max(acc["mouth"], 1),
            "bite_share": acc["bite"] / n,
            "bite_hit": acc["bite_hits"] / max(acc["bite"], 1),
            "bitten_dead": acc["deaths_bitten"],
            "flesh_eaten": acc["flesh_eaten"],
            "plant_eaten": acc["ate"],
            "blocked": acc["blocked_moves"] / max(moves, 1),
            "plant_land": float((w.plant[land] > 0).mean()),
            "green_land": float((w.plant[land] > 0.3).mean()),
            "nutr": float(w.nutr[land].mean()),
            "lat_min": float(w.lat[life.y, life.x].min()) if life.n else 0.0,
            "lat_max": float(w.lat[life.y, life.x].max()) if life.n else 0.0,
        }
        if stats_name(step) != stats_now:  # 다음 파일로 넘어간다
            stats.close()
            stats_now = stats_name(step)
            stats = open(stats_dir / stats_now, "wb")
        stats.write((json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8"))
        stats.flush()
        spawned_total += row["spawned"]
        print(T(
            f"  {row['year']:4.1f}년: 주민 {row['pop']:5d} (평균 {row['pop_mean']:.0f}), 보충 {row['spawned']:5d}, 출생 {row['births']:6d}, 굶음 {row['starved']:5d} (목마름 {row['thirst']:5d}, 빠짐 {row['drowned']:5d}), 늙음 {row['aged']:3d}, "
            f"세대 {row['mean_gen']:.0f}, 수명 {row['lifespan']:.0f}, 다 자란 크기 {row['size_gene']:.2f}, 태어날 때 {row['baby_gene']:.2f}, 지금 몸 {row['body']:.2f}, 다 자람 {row['grown']:.0%} 속도 {row['speed_gene']:.2f} 보폭 {row['stride']:.2f} | 헤엄 {row['swim_gene']:.2f}(위쪽 {row['swim_p95']:.2f}) 물기 {row['wet']:.2f} 천 스텝당 마심 {row['drinks']:.0f} 물속 {row['in_water']:.0%}(깊은 데 {row['in_deep']:.1%}) | 걷기 {row['move_share']:.0%} 입 {row['mouth_share']:.0%}(맞힘 {row['mouth_hit']:.0%}) 쉬기 {row['rest_share']:.0%} 번식 {row['repro_share']:.0%} 막힘 {row['blocked']:.0%} | "
            f"우거진 땅 {row['green_land']:.0%} 양분 {row['nutr']:.2f} 위도 {row['lat_min']:+.2f}~{row['lat_max']:+.2f} ({time.time() - t0:.0f}초)",
            f"  year {row['year']:4.1f}: residents {row['pop']:5d} (mean {row['pop_mean']:.0f}), seeded {row['spawned']:5d}, births {row['births']:6d}, starved {row['starved']:5d} (thirst {row['thirst']:5d}, drowned {row['drowned']:5d}), old age {row['aged']:3d}, "
            f"generation {row['mean_gen']:.0f}, lifespan {row['lifespan']:.0f}, adult size {row['size_gene']:.2f}, at birth {row['baby_gene']:.2f}, body now {row['body']:.2f}, grown {row['grown']:.0%} speed {row['speed_gene']:.2f} stride {row['stride']:.2f} | swim {row['swim_gene']:.2f}(top {row['swim_p95']:.2f}) moisture {row['wet']:.2f} drinks per 1000 steps {row['drinks']:.0f} in water {row['in_water']:.0%}(deep {row['in_deep']:.1%}) | walk {row['move_share']:.0%} mouth {row['mouth_share']:.0%}(hit {row['mouth_hit']:.0%}) rest {row['rest_share']:.0%} reproduce {row['repro_share']:.0%} blocked {row['blocked']:.0%} | "
            f"lush land {row['green_land']:.0%} nutrients {row['nutr']:.2f} latitude {row['lat_min']:+.2f}~{row['lat_max']:+.2f} ({time.time() - t0:.0f} s)"),
            flush=True,
        )
        print(T(f"        앞으로 {row['move_share']:.0%}, 돌기 {row['turn_share']:.0%}, 입 {row['mouth_share']:.0%}, 쉬기 {row['rest_share']:.0%}, 번식 {row['repro_share']:.0%} | 시야각 {row['fov_gene']:.0f}도, 후각 {row['nose_gene']:.2f}, 냄새 세기 {row['scent_gene']:.2f}, 살 냄새 나는 주민 {row['meaty']:.0%}", f"        forward {row['move_share']:.0%}, turn {row['turn_share']:.0%}, mouth {row['mouth_share']:.0%}, rest {row['rest_share']:.0%}, reproduce {row['repro_share']:.0%} | field of view {row['fov_gene']:.0f} deg, nose {row['nose_gene']:.2f}, scent strength {row['scent_gene']:.2f}, residents smelling of meat {row['meaty']:.0%}"), flush=True)
        print(T(f"        털 {row['fur_gene']:.2f}, 추운 주민 {row['cold']:.0%}, 더운 주민 {row['hot']:.0%}, 추위·더위로 죽음 {row['temp_dead']}", f"        fur {row['fur_gene']:.2f}, cold residents {row['cold']:.0%}, hot residents {row['hot']:.0%}, died of cold or heat {row['temp_dead']}"), flush=True)
        print(T(f"        식성 {row['diet']:.2f} (풀 쪽 {row['diet_lo']:.0%}, 고기 쪽 {row['diet_hi']:.0%}), 주검이 있는 칸 {row['carcass_cells']}, 먹은 주검 {row['carrion']:.0f}, 독으로 죽음 {row['tox_dead']}, 내성 {row['tol'][0]:.2f}/{row['tol'][1]:.2f}/{row['tol'][2]:.2f}, 독 있는 식물 {row['toxic_plants']:.0%}", f"        diet {row['diet']:.2f} (plant side {row['diet_lo']:.0%}, meat side {row['diet_hi']:.0%}), cells with corpses {row['carcass_cells']}, corpse eaten {row['carrion']:.0f}, died of poison {row['tox_dead']}, tolerance {row['tol'][0]:.2f}/{row['tol'][1]:.2f}/{row['tol'][2]:.2f}, poisonous plants {row['toxic_plants']:.0%}"), flush=True)
        print(T(f"        메모 칸 {row['memo_gene']:.2f}개, 가운데 층 {row['hid_gene']:.1f}칸, 눈 {row['night_gene']:.2f} (밤눈 쪽 {row['night_eyes']:.0%}) | 흡수 {row['absorb_gene']:.2f} (위쪽 {row['absorb_top']:.2f}, 주민 하나가 턴마다 얻은 에너지 {row['absorbed']:.3f}) | 땅의 풀 평균 {row['plant_mean']:.2f}, 뿌리 평균 {row['root_land']:.2f}", f"        memory cells {row['memo_gene']:.2f}, hidden units {row['hid_gene']:.1f}, eyes {row['night_gene']:.2f} (night-eyed {row['night_eyes']:.0%}) | absorption {row['absorb_gene']:.2f} (top {row['absorb_top']:.2f}, energy gained per resident per turn {row['absorbed']:.3f}) | mean plants on land {row['plant_mean']:.2f}, mean roots {row['root_land']:.2f}"), flush=True)
        print(T(f"        출산: 낳을 수 있는 몸 {row['can_repro']:.0%} | 낳으려다 못 낳음: 덜 자라서 {row['repro_small']}, 아직 약해서 {row['repro_tired']}, 낳으면 죽을 몸이라 {row['repro_lean']}", f"        birth: bodies able to give birth {row['can_repro']:.0%} | tried and could not: not grown enough {row['repro_small']}, still weak {row['repro_tired']}, would die of it {row['repro_lean']}"), flush=True)
        print(T(f"        입: 물고 있는 주민 {row['holding']:.1%}, 삼킴을 고른 턴 가운데 삼킨 것 {row['swallowed']}, 뱉기: 행동의 {row['spit_share']:.1%} (내려놓은 것 {row['spat']}), 뜯은 살 {row['torn']:.0f}", f"        mouth: residents holding something {row['holding']:.1%}, swallowed {row['swallowed']}, spit: {row['spit_share']:.1%} of actions (put down {row['spat']}), flesh torn {row['torn']:.0f}"), flush=True)
        print(T(f"        물기: 행동의 {row['bite_share']:.1%} (맞힘 {row['bite_hit']:.0%}), 물려 죽음 {row['bitten_dead']}, 먹은 살 {row['flesh_eaten']:.0f} / 먹은 식물 {row['plant_eaten']:.0f}", f"        bite: {row['bite_share']:.1%} of actions (hit {row['bite_hit']:.0%}), killed by bites {row['bitten_dead']}, flesh eaten {row['flesh_eaten']:.0f} / plants eaten {row['plant_eaten']:.0f}"), flush=True)
        print(T(f"        해초: 얕은 바다의 {(w.plant[sh] > 0).mean():.0%}에 있음, 바다에 있는 주민 {(~land[life.y, life.x]).mean() if life.n else 0:.0%}", f"        seaweed: on {(w.plant[sh] > 0).mean():.0%} of the shallow sea, residents in the sea {(~land[life.y, life.x]).mean() if life.n else 0:.0%}"), flush=True)
        if island.any():
            on = island[life.y, life.x]
            for name, m in (("mainland", ~on), ("island", on)):  # 통계에 적히는 이름
                if m.any():
                    g = life.genome[m]
                    row[name] = {"pop": int(m.sum()), "size_gene": float(g[:, G_SIZE].mean()), "baby_gene": float(g[:, G_BABY].mean()), "body": float(life.body()[m].mean()), "swim": float(g[:, G_SWIM].mean()), "gen": float(life.gen[m].mean())}
                    r = row[name]
                    print(T(f"        {'섬' if name == 'island' else '본토'}: {r['pop']:5d}마리, 다 자란 크기 {r['size_gene']:.2f}, 태어날 때 {r['baby_gene']:.2f}, 지금 몸 {r['body']:.2f}, 헤엄 {r['swim']:.2f}, 세대 {r['gen']:.0f} | 우거진 땅 {(w.plant[island if name == 'island' else land & ~island] > 0.3).mean():.0%}", f"        {name}: {r['pop']:5d} residents, adult size {r['size_gene']:.2f}, at birth {r['baby_gene']:.2f}, body now {r['body']:.2f}, swim {r['swim']:.2f}, generation {r['gen']:.0f} | lush land {(w.plant[island if name == 'island' else land & ~island] > 0.3).mean():.0%}"), flush=True)
                else:
                    print(T(f"        {'섬' if name == 'island' else '본토'}: 없음", f"        {name}: none"), flush=True)
        acc.clear()
        if rec and pieces:
            rec.end_piece()  # 조각의 경계는 저장의 경계와 같다
        if died_out:
            break  # 주민이 없는 세계를 끝까지 돌리지 않는다
        save_point(step)  # 반 해마다 저장해 둔다 (강제로 꺼졌을 때 여기서 잇는다)
if rec:
    rec.close()

img = pic.view(w)
img[life.y, life.x] = (255, 40, 200)
pic.save_png(out / "end.png", pic.to_u8(img, 3 if a.size <= 256 else 2))
life.gpu = None  # 그래픽카드의 것은 저장하지 않는다
(out / "state.pkl").write_bytes(pickle.dumps((w, life)))  # 다음에 여기서 이어서 돌릴 수 있게
if sample_job is not None and sample_job.is_alive():
    print(T("표본의 상태를 마저 쓰는 중...", "Finishing the sample's state..."), flush=True)
    sample_job.join()
if stopped:
    stop_file.unlink(missing_ok=True)
    print(T(f"멈춤: 주민을 올린 뒤 {stop_at / year:.2f}년 ({stop_at}턴). 이으려면: python make_life.py --continue {out.as_posix()}", f"Stopped: year {stop_at / year:.2f} after residents were placed (turn {stop_at}). To continue: python make_life.py --continue {out.as_posix()}"), flush=True)
else:
    (out / "pause.pkl").unlink(missing_ok=True)
if life.seed_off_step >= 0:
    print(T(f"창세 보충이 꺼진 때: 주민을 올린 뒤 {life.seed_off_step / year:.2f}년", f"Seeding turned off: year {life.seed_off_step / year:.2f} after residents were placed"))
cap_step = getattr(life, "seed_cap_step", -1)
if cap_step >= 0:
    print(T(f"보충의 한도에 닿아 멈춘 때: 주민을 올린 뒤 {cap_step / year:.2f}년", f"Seeding reached its limit and stopped: year {cap_step / year:.2f} after residents were placed"))
OUTCOME_KO = {"stopped": "멈춤", "extinct": "멸망", "alive": "살아 있음"}  # result.json 에는 영어로 적는다
result = {"outcome": "stopped" if stopped else "extinct" if life.n == 0 or died_out else "alive", "years_run": life.step_count / year, "pop": life.n, "seed_off_year": life.seed_off_step / year if life.seed_off_step >= 0 else None, "seed_cap_year": cap_step / year if cap_step >= 0 else None, "spawned": int(spawned_total)}
(out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
print(T(f"결과: {OUTCOME_KO[result['outcome']]} (주민을 올린 뒤 {result['years_run']:.2f}년, 주민 {life.n}마리, 보충으로 넣은 주민 {result['spawned']}마리)", f"Result: {result['outcome']} ({result['years_run']:.2f} years after residents were placed, {life.n} residents, {result['spawned']} residents added by seeding)"))
stats.close()
if a.years > 0:  # 길이를 정하고 돈 실행은 전처럼 life.json 도 남긴다
    rows = [json.loads(line) for f in stats_files() for line in f.read_text(encoding="utf-8").splitlines() if line]
    (out / "life.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
print(T(f"끝: {time.time() - t0:.0f}초 → {out}", f"Done: {time.time() - t0:.0f} s → {out}"))
