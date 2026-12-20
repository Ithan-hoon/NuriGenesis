"""육식 주민을 직접 심어 본다.

질문: 육식이 안 생기는 이유가 (1) 육식으로 사는 자리 자체가 없어서인가,
(2) 자리는 있는데 초식에서 거기까지 건너가지 못해서인가.

방법 (세 단계):
  1. 준비   — 초식 세계를 평소처럼 진화시킨다.
  2. 지원   — 육식 주민(식성 1.0)이 목표 수보다 적으면 매 스텝 채워 넣는다.
              처음에는 초식 주민 일부의 식성만 1.0으로 바꾸고, 그 뒤로는 살아 있는 육식 주민을 복제(변이 포함)해 넣는다.
              초식의 뇌로는 사냥을 못 하므로, 육식 혈통이 사냥하는 뇌로 진화할 시간을 주는 단계다.
  3. 자립   — 지원을 끊고 육식 혈통이 남는지 본다.

실행 (달리기 설정을 쓰려면 NURI_SPRINT=1):
  python -m experiments.plant_carnivore --seed 1 --flesh-k 4 --out runs/plant
"""
from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

import nuri.core as core
from experiments import predation3 as p3
from experiments.predation3 import BODY, G_DIET, G_SIZE, HP_MAX, PredWorld3
from nuri.core import Config


def carn_mask(w) -> np.ndarray:
    return w.diet > 0.5


def support(w, target: int) -> int:
    """육식 주민이 target보다 적으면 채운다. 채운 수를 돌려준다."""
    carn = np.flatnonzero(carn_mask(w))
    need = target - len(carn)
    if need <= 0:
        return 0
    if len(carn) == 0:  # 처음: 초식 주민의 식성만 바꾼다 (뇌와 몸은 그대로)
        pick = w.rng.choice(w.n, size=min(need, w.n), replace=False)
        w.genome[pick, G_DIET] = 1.0
        return len(pick)
    cfg = w.cfg
    occ = w._occupancy()
    free = np.flatnonzero(occ.ravel() < 0)
    need = min(need, len(free))
    cells = w.rng.choice(free, size=need, replace=False)
    parents = w.rng.choice(carn, size=need, replace=True)
    child = w.genome[parents] + (w.rng.standard_normal((need, core.N_PARAMS)) * cfg.mut_sigma).astype(np.float32)
    child[:, G_DIET] = np.clip(child[:, G_DIET], 0.0, 1.0)
    child[:, G_SIZE] = np.maximum(child[:, G_SIZE], p3.S_MIN)
    if w.speed_mode:
        child[:, p3.G_SPEED] = np.maximum(child[:, p3.G_SPEED], 1.0 if w.sprint_mode else p3.V_MIN)
    if p3.HEADING:
        child[:, p3.G_HEAD] = w.genome[parents, p3.G_HEAD]
        child[:, p3.G_PARENT] = -1
        child[:, p3.G_REST] = 0
    g = child[:, G_SIZE].astype(np.float64)
    body = BODY * g / HP_MAX if w.grow_mode else g  # 갓 태어난 몸 크기
    energy = 0.5 * cfg.max_energy * body
    w._append(cells % cfg.width, cells // cfg.width, energy, w.gen[parents] + 1, child)
    return need


def snapshot(w, phase: str, step: int, added: int, window: int) -> dict:
    r = w.report()
    cm = carn_mask(w)
    d = w.diet.astype(np.float64)
    row = {
        "phase": phase, "step": step, "pop": w.n, "carn": int(cm.sum()), "carn_share": float(cm.mean()) if w.n else 0.0,
        "added_per_step": added / window,
        "diet_mid": float(((d >= 0.2) & (d <= 0.8)).mean()) if w.n else 0.0,
        "food_meat": r["food_flesh"] + r["food_corpse"], "killed_share": r["killed_share"],
        "herb_size": float(w.size[~cm].mean()) if (~cm).any() else None,
        "carn_size": float(w.size[cm].mean()) if cm.any() else None,
        "herb_body": float(w.body()[~cm].mean()) if (~cm).any() else None,
        "carn_body": float(w.body()[cm].mean()) if cm.any() else None,
        "carn_age": float(w.age[cm].mean()) if cm.any() else None,
        "herb_age": float(w.age[~cm].mean()) if (~cm).any() else None,
    }
    if w.speed_mode:
        v = w.genome[:, p3.G_SPEED]
        row["herb_speed"] = float(v[~cm].mean()) if (~cm).any() else None
        row["carn_speed"] = float(v[cm].mean()) if cm.any() else None
    row["mouth_resident"] = r["mouth_resident"]
    return row


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--warm", type=int, default=40000)
    p.add_argument("--support", type=int, default=20000)
    p.add_argument("--free", type=int, default=20000)
    p.add_argument("--target", type=int, default=50, help="지원 단계에서 유지할 육식 주민 수")
    p.add_argument("--window", type=int, default=1000)
    p.add_argument("--flesh-k", type=float, default=4.0)
    p.add_argument("--out", default="runs/plant")
    p.add_argument("--ledger", type=int, default=0, help="지원 단계의 마지막 이만큼 스텝 동안 두 무리의 가계부를 잰다")
    p.add_argument("--lock-diet", action="store_true", help="육식 혈통(식성 0.5 초과)의 식성을 1.0에 묶는다 (풀 쪽으로 못 돌아가게)")
    p.add_argument("--series", type=int, default=0, help="지원 시작부터 이만큼 스텝마다 두 무리의 가계부를 따로 저장한다")
    p.add_argument("--script", default=None, choices=["none", "kin", "carn"], help="육식 주민을 손으로 짠 사냥 규칙으로 움직인다")
    p.add_argument("--recov", type=float, default=0.0, help="출산 후 회복 (처음부터 적용)")
    a = p.parse_args()

    PredWorld3.init_diet = 0.0
    PredWorld3.diet_curve = "bell"
    PredWorld3.bite_first = True
    PredWorld3.hp_mode = PredWorld3.grow_mode = True
    PredWorld3.pain_fix = True
    PredWorld3.heal = 0.3
    PredWorld3.flesh_bite = 0.25
    PredWorld3.flesh_k = a.flesh_k
    if p3.SPRINT:
        PredWorld3.speed_mode = PredWorld3.sprint_mode = True
    PredWorld3.heading_mode = p3.HEADING
    PredWorld3.recov = a.recov

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tag = (f"{a.script}_" if a.script else "") + (f"r{a.recov:g}_" if a.recov else "")
    path = out / f"{tag}k{a.flesh_k:g}_seed{a.seed}.jsonl"
    t0 = time.perf_counter()
    w = PredWorld3(Config(seed=a.seed))
    rows = []
    series = []
    step = 0
    for phase, steps in (("warm", a.warm), ("support", a.support), ("free", a.free)):
        if w.n == 0:
            break
        added = 0
        w.reset_counters()
        if phase != "warm":
            w.script = a.script
            if a.script:
                w.cfg.min_pop = 0  # 사냥꾼 실험에서는 창세 보충을 끈다 (보충된 주민이 공짜 먹이가 되지 않게)
        for i in range(steps):
            if phase == "support" and a.ledger and i == steps - a.ledger:
                w.ledger = defaultdict(lambda: np.zeros(2))
                led_added = 0
            if a.series and phase != "warm" and w.ledger is None:
                w.ledger = defaultdict(lambda: np.zeros(2))
                led_added = 0
            w.step()
            step += 1
            if a.lock_diet and phase != "warm":
                d = w.genome[:, G_DIET]
                d[d > 0.5] = 1.0
            if phase == "support":
                k_add = support(w, a.target)
                added += k_add
                if w.ledger is not None:
                    led_added += k_add
            if w.n == 0:  # 전부 죽었다
                rows.append({"phase": phase, "step": step, "pop": 0, "carn": 0, "extinct": True})
                break
            if a.series and phase != "warm" and step % a.series == 0:
                led = {k: v.tolist() for k, v in w.ledger.items()}
                led.update(phase=phase, step=step, added=led_added, carn=int(carn_mask(w).sum()), pop=w.n)
                series.append(led)
                w.ledger = None
            if step % a.window == 0:
                if phase != "warm" or step == a.warm:
                    rows.append(snapshot(w, phase, step, added, a.window))
                added = 0
                w.reset_counters()
        if w.n == 0:
            break
        if phase == "support" and w.ledger is not None and not a.series:
            led = {k: v.tolist() for k, v in w.ledger.items()}
            led["added"] = led_added
            (out / f"ledger_k{a.flesh_k:g}_seed{a.seed}.json").write_text(json.dumps(led, indent=1), encoding="utf-8")
            w.ledger = None
    if a.series:
        (out / f"{tag}series_k{a.flesh_k:g}_seed{a.seed}.json").write_text(json.dumps(series), encoding="utf-8")
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    last = rows[-1]
    print(f"k={a.flesh_k:g} seed {a.seed}: 끝 인구 {last['pop']} 육식 {last['carn']} ({time.perf_counter() - t0:.0f}초) → {path}")


if __name__ == "__main__":
    main()
