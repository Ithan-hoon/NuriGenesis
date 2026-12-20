"""약육강식 실험 3: 덩치 + 시체 + 진한 고기 + 힘겨루기.

코어는 건드리지 않는다. 규칙의 형태는 설계 문서(v0.3)를 따르고, 수치는 전부 이 실험용 잠정값이다.

  입에 넣기   발밑 또는 주변 8칸 중 한 곳. 그 칸에 다른 주민이 있으면 주민, 없고 시체가 있으면 시체, 아니면 풀.
  덩치 s     유전자 (모두 1.0에서 시작). 유지비·이동비 x s, 에너지 상한 x s, 한 입 크기 x s. 눈에 보인다.
  식성 d     유전자 (0=초식 ~ 1=육식). 풀에서 얻는 양 x (1-d), 고기에서 얻는 양 x d.
  진한 고기   고기(주민·시체)는 한 입에 풀의 MEAT배까지 들어온다. 에너지를 새로 만들지는 않는다.
  물기       A가 B를 물면 뜯긴다. 양 = 한 입 x min(1, sA/sB). B가 그 스텝에 이동했으면 빗나간다.
             서로 물면 힘겨루기: 덩치 큰 쪽만 뜯고, 둘 다 FIGHT만큼 잃는다 (덩치가 같으면 아무도 못 뜯는다).
  아픔       직전 스텝에 어느 방향에서 얼마나 뜯겼는지 (입력 8개).
  몸        태어날 때 부모가 BODY x s(자식)만큼 낸다. 죽으면 그만큼(+남은 에너지)이 시체로 칸에 남는다.
  시체       스텝마다 ROT 비율로 줄고, CORPSE_LIFE 스텝이 지나면 사라진다.

실행) .venv\\Scripts\\python -m experiments.predation3
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import time
from pathlib import Path

import numpy as np

import nuri.core as core

MEAT = 3.0
BODY = 10.0
ROT = 0.005
CORPSE_LIFE = 300
FIGHT = 1.0
HP_MAX = 30.0  # 체력 상한 = HP_MAX x 덩치. 태어날 때는 몸값(BODY x 덩치)만큼만 갖고 시작한다
HEAL = 0.1  # 스텝마다 에너지를 체력으로 바꾸는 양 (x 덩치). 에너지가 상한의 30%를 넘을 때만
S_MIN = 0.2

N_IN = 25 + 24 + 25 + 1 + 8  # 풀, 다른 주민의 덩치, 시체, 자기 에너지, 아픔
N_HID = core.N_HID
SPRINT = os.environ.get("NURI_SPRINT") == "1"  # 달리기 행동 8개와 최고 속도 유전자를 켠다 (뇌 크기가 달라져서 불러올 때 정해야 한다)
HEADING = os.environ.get("NURI_HEADING") == "1"  # 주민에게 앞뒤(바라보는 방향)를 준다. SPRINT와 함께만 쓴다
assert SPRINT or not HEADING
N_ACT = 11 + 8 + (8 if SPRINT else 0)
A_DIR0 = 11
A_RUN0 = 19  # 달리기 8방향 (SPRINT일 때만 나온다)
SPEED_KEEP = 0.25  # 최고 속도가 1 늘 때마다 유지비가 이 비율만큼 는다
N_BRAIN = N_IN * N_HID + N_HID + N_HID * N_ACT + N_ACT
G_DIET = N_BRAIN
G_SIZE = N_BRAIN + 1
G_SPEED = N_BRAIN + 2  # 속도 모드에서만 쓴다 (그때 core.N_PARAMS = N_BRAIN + 3)
V_MIN = 0.2
core.N_PARAMS = N_BRAIN + 2 + (1 if SPRINT else 0) + (3 if HEADING else 0)
G_REST = N_BRAIN + 5  # 출산 후 회복이 끝날 때까지 남은 스텝 (상태). HEADING일 때만 있다
G_PARENT = N_BRAIN + 4  # 부모의 id (상태. 창세·복제로 들어온 주민은 -1). HEADING일 때만 있다
G_HEAD = N_BRAIN + 3  # 바라보는 방향 0~7 (유전자가 아니라 상태. 유전체 배열의 남는 칸에 얹어 둔다. 자식은 부모의 방향을 그대로 받는다)
TURNS = np.array([-2, -1, 0, 1, 2])  # 한 스텝에 돌 수 있는 각도 (45도 단위): 왼쪽 90, 왼쪽 45, 그대로, 오른쪽 45, 오른쪽 90
RING2 = np.array(  # 두 칸 떨어진 16칸, 북쪽부터 시계 방향. 45도 돌 때마다 2칸씩 밀린다
    [(0, -2), (1, -2), (2, -2), (2, -1), (2, 0), (2, 1), (2, 2), (1, 2), (0, 2), (-1, 2), (-2, 2), (-2, 1), (-2, 0), (-2, -1), (-2, -2), (-1, -2)],
    dtype=np.int64,
)

from nuri.core import A_MOUTH, A_REPRO, DIAGONAL, DIRS, OTHERS_COLS, OX, OY, Config, World  # noqa: E402


class PredWorld3(World):
    init_diet: float | None = 0.0
    diet_curve = "linear"  # linear: 풀 1-d, 고기 d / convex: 풀 1-d², 고기 1-(1-d)² (반반이면 둘 다 75%)
    bell_var = 0.1364  # 종 모양 곡선의 분산. 0.125/ln(2/m)이면 반반일 때 합이 m (0.1364 → 80%)
    year = 0  # 한 해 길이(스텝). 0이면 계절 없음
    winter_frac = 0.25  # 한 해 중 겨울의 비율 (해의 끝)
    winter_regrow = 1.0  # 겨울의 풀 재생 배수 (0이면 전혀 안 자람)
    metab_exp = 1.0  # 유지비 = cost_base x 덩치^metab_exp. 1보다 작으면 큰 몸이 굶고 더 오래 버틴다
    recov = 0.0  # 출산 후 회복: 에너지 통 하나만큼을 새끼에게 줬을 때 못 움직이는 스텝 수 (0이면 없음). 준 만큼 비례한다
    script = None  # "none" / "kin" / "carn": 식성 0.5 초과 주민을 뇌 대신 손으로 짠 사냥 규칙으로 움직인다 (진단용). none = 누구든 문다, kin = 부모·자식·형제는 안 문다, carn = 같은 육식은 안 문다
    heading_mode = False  # True면 감각이 '내 앞' 기준으로 들어오고, 행동은 돌기 + (앞으로 걷기, 앞으로 달리기, 쉬기, 발밑 입에 넣기, 앞 물기, 번식)
    fertile = None  # bool 격자를 넣으면 풀이 그 칸에서만 자란다 (나머지는 맨땅)
    ledger = None  # dict를 넣으면 식성 0.5 이하/초과 두 무리의 에너지 수입·지출을 따로 쌓는다 (측정용, 세계에는 영향 없음)
    flesh_k = 1.0  # 살 1(체력 1)의 에너지 값. 살을 만들 때 이만큼 들고, 먹으면 이만큼 나온다 (체력 모드에서만)
    sprint_mode = False  # True면 속도 유전자는 '최고 속도'(능력)다. 평소 걷기는 모두 같고, 달리기·덮치기·도망칠 때만 쓰인다
    speed_mode = False  # True면 속도 유전자가 있다. 물린 쪽이 먼저 반응을 고르고, 움직이면 속도에 따라 확률로 빠져나간다
    pain_fix = False  # True면 아픔 입력을 살점 한 입 크기 기준으로 잰다 (체력 모드에서 신호가 너무 작던 것 보정)
    grow_mode = False  # True면 덩치 유전자는 '다 자란 크기'이고, 지금 몸 크기 = 체력 / HP_MAX (작게 태어나 자란다)
    heal = HEAL  # 스텝마다 에너지를 몸으로 바꾸는 양 (x 지금 몸 크기)
    flesh_bite = 1.0  # 체력 모드에서 살점 한 입의 크기 = 풀 한 입 x 이 값
    hp_mode = False  # True면 물기가 에너지가 아니라 몸(체력)을 깎는다
    tear_frac = 1.0  # 한 입에 상대가 지금 가진 에너지의 이 비율까지만 뜯는다 (1.0이면 제한 없음)
    bite_first = False  # True면 무는 쪽이 이동보다 먼저 행동하고, 물린 쪽은 다시 결정한다
    bite_residents = True  # False면 주민이 있는 칸을 물어도 아무 일도 없다 (비교용)

    def __init__(self, cfg: Config):
        self.pain = np.zeros((0, 8), dtype=np.float32)
        self.hp = np.zeros(0)
        self.corpse = np.zeros((cfg.height, cfg.width))
        self.corpse_age = np.zeros((cfg.height, cfg.width), dtype=np.int64)
        super().__init__(cfg)
        self.reset_counters()

    @property
    def diet(self):
        return self.genome[:, G_DIET]

    @property
    def size(self):
        return self.genome[:, G_SIZE]

    def body(self):
        """지금 몸 크기. 성장 모드가 아니면 유전자 그대로."""
        if self.grow_mode:
            return np.maximum(self.hp / HP_MAX, 0.01)
        return self.size.astype(np.float64)

    def is_winter(self) -> bool:
        return self.year > 0 and (self.step_count % self.year) >= self.year * (1.0 - self.winter_frac)

    def reset_counters(self) -> None:
        keys = (
            "obs steps pop_sum grass_gain flesh_gain corpse_gain m_grass m_corpse m_res "
            "tear fight fight_draw killed starve age births birth_fail spawned "
            "hurt hurt_biteback hurt_move calm calm_move calm_biteres n_rest n_move n_repro "
            "res_accident res_aimed kill_accident kill_aimed kill_age_sum kill_newborn kill_ratio_sum kill_onebite "
            "redo redo_biteback redo_move redo_was_move redo_changed esc_try esc_ok n_run run_extra n_bite n_turn resting"
        ).split()
        self.c = {k: 0.0 for k in keys}

    def _append(self, x, y, energy, gen, genome):
        super()._append(x, y, energy, gen, genome)
        self.pain = np.concatenate([self.pain, np.zeros((len(x), 8), dtype=np.float32)])
        self.hp = np.concatenate([self.hp, BODY * np.maximum(genome[:, G_SIZE].astype(np.float64), S_MIN)])

    def _spawn_random(self, k: int) -> int:
        n0 = self.n
        k = super()._spawn_random(k)
        if k:
            self.genome[n0:, G_DIET] = self.rng.uniform(size=k) if self.init_diet is None else self.init_diet
            self.genome[n0:, G_SIZE] = 1.0
            if self.speed_mode:
                self.genome[n0:, G_SPEED] = 1.0
            if self.heading_mode:
                self.genome[n0:, G_HEAD] = self.rng.integers(0, 8, size=k)
                self.genome[n0:, G_PARENT] = -1
                self.genome[n0:, G_REST] = 0
            self.hp[n0:] = BODY
        return k

    def _sense(self, occ):
        cfg = self.cfg
        if self.heading_mode:
            h = self.genome[:, G_HEAD].astype(np.int64) % 8
            j1 = (h[:, None] + np.arange(8)) % 8  # 0 = 내 앞, 시계 방향
            j2 = (2 * h[:, None] + np.arange(16)) % 16
            x0, y0 = self.x[:, None], self.y[:, None]
            xs = np.concatenate([x0, x0 + DIRS[j1, 0], x0 + RING2[j2, 0]], axis=1) % cfg.width
            ys = np.concatenate([y0, y0 + DIRS[j1, 1], y0 + RING2[j2, 1]], axis=1) % cfg.height
            sgrid = np.zeros((cfg.height, cfg.width), dtype=np.float32)
            sgrid[self.y, self.x] = self.body()
            return np.concatenate(
                [
                    self.grass[ys, xs] / cfg.grass_max,
                    sgrid[ys, xs][:, 1:] / 2.0,
                    self.corpse[ys, xs] / (cfg.bite * MEAT),
                    (self.energy / (cfg.max_energy * self.body()))[:, None],
                    self.pain[np.arange(self.n)[:, None], j1],
                ],
                axis=1,
            ).astype(np.float32)
        xs = (self.x[:, None] + OX) % cfg.width
        ys = (self.y[:, None] + OY) % cfg.height
        sgrid = np.zeros((cfg.height, cfg.width), dtype=np.float32)
        sgrid[self.y, self.x] = self.body()
        return np.concatenate(
            [
                self.grass[ys, xs] / cfg.grass_max,
                sgrid[ys, xs][:, OTHERS_COLS] / 2.0,
                self.corpse[ys, xs] / (cfg.bite * MEAT),
                (self.energy / (cfg.max_energy * self.body()))[:, None],
                self.pain,
            ],
            axis=1,
        ).astype(np.float32)

    def _think(self, inp):
        n, g = self.n, self.genome
        a = N_IN * N_HID
        b = a + N_HID
        c = b + N_HID * N_ACT
        w1 = g[:, :a].reshape(n, N_HID, N_IN)
        w2 = g[:, b:c].reshape(n, N_ACT, N_HID)
        h = np.tanh(np.matmul(w1, inp[:, :, None])[:, :, 0] + g[:, a:b])
        logits = np.matmul(w2, h[:, :, None])[:, :, 0] + g[:, c:c + N_ACT]
        if not self.heading_mode:
            return np.argmax(logits + self.rng.gumbel(size=logits.shape), axis=1)
        noisy = logits + self.rng.gumbel(size=logits.shape)
        turn = np.argmax(noisy[:, :5], axis=1)
        act = np.argmax(noisy[:, 5:11], axis=1)
        again = getattr(self, "_think_step", -1) == self.step_count  # 같은 스텝의 두 번째 결정 (물리게 된 주민의 반응)
        if not again:
            self._think_step = self.step_count
            self._h0 = g[:, G_HEAD].astype(np.int64) % 8
        h = (self._h0 + TURNS[turn]) % 8
        absolute = np.select(
            [act == 0, act == 1, act == 2, act == 3, act == 4],
            [h, A_RUN0 + h, 9, A_MOUTH, A_DIR0 + h],
            default=A_REPRO,
        )
        if self.script is not None:
            h, absolute = self._scripted(h, absolute)
        if self.recov > 0:  # 출산 후 회복 중이면 아무것도 못 한다 (돌지도 못한다)
            if not again:
                g[:, G_REST] = np.maximum(g[:, G_REST] - 1, 0)
                self.c["resting"] += int((g[:, G_REST] > 0).sum())
            weak = g[:, G_REST] > 0
            h = np.where(weak, self._h0, h)
            absolute = np.where(weak, 9, absolute)
        if again:  # 물리게 된 주민만 새 결정을 쓰고, 나머지는 첫 결정을 그대로 둔다
            threat = self.pain.sum(axis=1) > 0
            h = np.where(threat, h, self._h1)
            absolute = np.where(threat, absolute, self._a1)
        else:
            self._h1, self._a1 = h, absolute
            self.c["n_bite"] += int((act == 4).sum())
            self.c["n_turn"] += int((turn != 2).sum())
        g[:, G_HEAD] = h
        return absolute

    def _scripted(self, h_brain, a_brain):
        """식성 0.5 초과 주민의 결정을 손으로 짠 사냥 규칙으로 바꾼다. (돌고 난 방향, 행동 번호)를 돌려준다."""
        hunter = self.diet > 0.5
        if not hunter.any():
            return h_brain, a_brain
        cfg, n = self.cfg, self.n
        W, H = cfg.width, cfg.height
        h0 = self._h0
        occ = self._occupancy()
        j1 = (h0[:, None] + np.arange(8)) % 8
        j2 = (2 * h0[:, None] + np.arange(16)) % 16
        x0, y0 = self.x[:, None], self.y[:, None]
        x1, y1 = (x0 + DIRS[j1, 0]) % W, (y0 + DIRS[j1, 1]) % H
        nb1 = occ[y1, x1]
        nb2 = occ[(y0 + RING2[j2, 1]) % H, (x0 + RING2[j2, 0]) % W]

        def prey(nb):
            ok = nb >= 0
            m = np.maximum(nb, 0)
            if self.script == "carn":
                ok &= ~(self.diet[m] > 0.5)
            elif self.script == "kin":
                pid = self.genome[:, G_PARENT].astype(np.int64)
                me, mine = self.ids[:, None], pid[:, None]
                family = (pid[m] == me) | (self.ids[m] == mine) | ((pid[m] == mine) & (mine >= 0))
                ok &= ~family
            return ok

        a1 = np.where(np.arange(8) <= 4, np.arange(8), np.arange(8) - 8)  # 앞 기준 각도 (45도 단위, -3~4)
        a2 = np.where(np.arange(16) <= 8, np.arange(16), np.arange(16) - 16) / 2.0
        big = 99.0
        t1 = np.where(prey(nb1), np.abs(a1)[None, :], big)
        c1 = np.where(self.corpse[y1, x1] > 0, np.abs(a1)[None, :], big)
        t2 = np.where(prey(nb2), np.abs(a2)[None, :], big)
        k1, kc, k2 = t1.argmin(axis=1), c1.argmin(axis=1), t2.argmin(axis=1)
        has1, hasc, has2 = t1.min(axis=1) < big, c1.min(axis=1) < big, t2.min(axis=1) < big
        rows = np.arange(n)
        wander = self.rng.integers(-1, 2, size=n)
        full = self.energy > 0.7 * cfg.max_energy * self.body()
        under = self.corpse[self.y, self.x] > 0
        # 우선순위: 배부르면 번식 → 옆 칸 먹잇감 → 발밑 시체 → 옆 칸 시체 → 두 칸 밖 먹잇감 → 돌아다니기
        ang = np.select([full, has1, under, hasc, has2], [0, a1[k1], 0, a1[kc], np.round(a2[k2])], default=wander)
        turn = np.clip(ang, -2, 2).astype(np.int64)
        hh = (h0 + turn) % 8
        reach = np.abs(ang) <= 2  # 돌고 나면 정면에 온다
        act = np.select(
            [full, has1, under, hasc, has2],
            [A_REPRO, np.where(reach, A_DIR0 + hh, 9), A_MOUTH, np.where(reach, A_DIR0 + hh, 9), hh],
            default=hh,
        )
        return np.where(hunter, hh, h_brain), np.where(hunter, act, a_brain)

    def step(self) -> dict:
        cfg = self.cfg
        W, H = cfg.width, cfg.height
        c = self.c
        if self.n > 0:
            n = self.n
            occ = self._occupancy()
            action = self._think(self._sense(occ))
            self.last_action = np.minimum(action, 255).astype(np.uint8)
            c["obs"] += n
            c["n_rest"] += int((action == 9).sum())
            c["n_move"] += int((action < 8).sum())
            c["n_run"] += int((action >= A_RUN0).sum())
            c["n_repro"] += int((action == A_REPRO).sum())
            size = self.body()
            grown = self.size.astype(np.float64)  # 다 자란 크기 (유전자)
            led = self.ledger
            grp = (self.diet > 0.5).astype(np.int64) if led is not None else None
            everyone_idx = np.arange(n)

            def L(key, idx, amt):
                if led is not None:
                    np.add.at(led[key], grp[idx], amt)

            L("n", everyone_idx, 1)
            L("body", everyone_idx, size)
            speed = self.genome[:, G_SPEED].astype(np.float64) if self.speed_mode else np.ones(n)
            pain_unit = cfg.bite * (self.flesh_bite if self.pain_fix else MEAT)
            diet = self.diet.astype(np.float64)
            if self.diet_curve == "bell":
                eff_grass = np.exp(-(diet**2) / (2 * self.bell_var))
                eff_meat = np.exp(-((1.0 - diet) ** 2) / (2 * self.bell_var))
            elif self.diet_curve == "convex":
                eff_grass, eff_meat = 1.0 - diet**2, 1.0 - (1.0 - diet) ** 2
            else:
                eff_grass, eff_meat = 1.0 - diet, diet

            # 물린 직후의 반응 기록
            hurt = self.pain.sum(axis=1) > 0
            if hurt.any():
                src = np.argmax(self.pain[hurt], axis=1)
                ah = action[hurt]
                c["hurt"] += int(hurt.sum())
                c["hurt_biteback"] += int((ah == A_DIR0 + src).sum())
                c["hurt_move"] += int((ah < 8).sum())
            c["calm"] += int((~hurt).sum())
            c["calm_move"] += int((action[~hurt] < 8).sum())
            self.pain_prev = self.pain.sum(axis=1)
            self.pain = np.zeros((n, 8), dtype=np.float32)

            self.age += 1
            keep = 1.0 + SPEED_KEEP * (speed - 1.0) if self.sprint_mode else 1.0
            self.energy -= cfg.cost_base * size**self.metab_exp * keep
            L("out_upkeep", everyone_idx, cfg.cost_base * size**self.metab_exp * keep)

            eaten = np.zeros(n, dtype=bool)
            bitten_before = np.zeros(n, dtype=bool)

            def do_moves():
                is_run = action >= A_RUN0
                movers = np.flatnonzero(((action < 8) | is_run) & ((self.energy > 0) | (not self.bite_first)))
                if len(movers):
                    d = np.where(is_run[movers], action[movers] - A_RUN0, action[movers])
                    effort = np.where(is_run[movers], speed[movers] ** 2, 1.0) if self.sprint_mode else speed[movers] ** 2
                    mv_cost = cfg.cost_move * size[movers] * effort * np.where(DIAGONAL[d], cfg.diag_factor, 1.0)
                    self.energy[movers] -= mv_cost
                    L("out_walk", movers[~is_run[movers]], mv_cost[~is_run[movers]])
                    L("out_run", movers[is_run[movers]], mv_cost[is_run[movers]])
                    tx = (self.x[movers] + DIRS[d, 0]) % W
                    ty = (self.y[movers] + DIRS[d, 1]) % H
                    ok = occ[ty, tx] < 0
                    if ok.any():
                        winners, cells = self._resolve(movers[ok], (ty * W + tx)[ok])
                        self.x[winners] = cells % W
                        self.y[winners] = cells // W
                        if self.sprint_mode and is_run.any():
                            # 달리는 주민은 최고 속도만큼 더 간다 (소수 부분은 확률). 막히면 거기서 멈춘다.
                            runners = np.sort(winners[is_run[winners]])
                            more = speed[runners] - 1.0
                            extra = np.floor(more).astype(np.int64) + (self.rng.random(len(runners)) < more - np.floor(more))
                            og = self._occupancy()
                            for r, k in zip(runners, extra):
                                dx, dy = DIRS[action[r] - A_RUN0]
                                for _ in range(k):
                                    nx, ny = (self.x[r] + dx) % W, (self.y[r] + dy) % H
                                    if og[ny, nx] >= 0:
                                        break
                                    og[self.y[r], self.x[r]] = -1
                                    og[ny, nx] = r
                                    self.x[r], self.y[r] = nx, ny
                                    c["run_extra"] += 1

            def do_mouth(mask):
                is_mouth = mask & ((action == A_MOUTH) | ((action >= A_DIR0) & (action < A_RUN0)))
                mouthers = np.flatnonzero(is_mouth)
                if len(mouthers):
                    self.energy[mouthers] -= cfg.cost_mouth
                    L("out_mouth", mouthers, cfg.cost_mouth)
                    occ2 = self._occupancy()
                    mdir = np.where((action >= A_DIR0) & (action < A_RUN0), action - A_DIR0, -1)
                    dd = np.maximum(mdir, 0)
                    tx = np.where(mdir >= 0, (self.x + DIRS[dd, 0]) % W, self.x)
                    ty = np.where(mdir >= 0, (self.y + DIRS[dd, 1]) % H, self.y)
                    vic = np.where(is_mouth & (mdir >= 0), occ2[ty, tx], -1)
                    c["calm_biteres"] += int(((vic >= 0) & ~hurt).sum())
                    done = np.zeros(n, dtype=bool)
                    # 고를 때(이동 전)에는 그 칸이 비어 있었는데, 이동이 끝나고 보니 누가 들어와 있던 경우 = 우연
                    accident = occ[ty, tx] < 0
                    en, grass, corpse = self.energy, self.grass, self.corpse
                    mouthful = cfg.bite * size

                    hp = self.hp

                    def tear(a, v):
                        if en[v] <= 0 or (self.hp_mode and hp[v] <= 0):
                            return
                        if self.hp_mode:  # 살점을 뜯는다: 몸이 깎이고, 뜯긴 만큼이 문 쪽의 먹이가 된다
                            amt = min(hp[v], mouthful[a] * self.flesh_bite * min(1.0, size[a] / size[v]))
                        else:
                            amt = min(en[v], mouthful[a] * MEAT * min(1.0, size[a] / size[v]))
                            if self.tear_frac < 1.0 and en[v] >= 1.0:  # 거의 바닥난 상대는 한 입에 죽는다
                                amt = min(amt, en[v] * self.tear_frac)
                        c["res_accident" if accident[a] else "res_aimed"] += 1
                        first = not bitten_before[v]
                        bitten_before[v] = True
                        if self.hp_mode:
                            hp[v] -= amt
                        else:
                            en[v] -= amt
                        got = amt * eff_meat[a] * (self.flesh_k if self.hp_mode else 1.0)
                        en[a] += got
                        c["flesh_gain"] += got; L("in_flesh", a, got); L("tears", a, 1); L("lost_flesh", v, amt * (self.flesh_k if self.hp_mode else 1.0)); L("bitten", v, 1)
                        c["tear"] += 1
                        self.pain[v, (mdir[a] + 4) % 8] += amt / pain_unit
                        if en[v] <= 0 or (self.hp_mode and hp[v] <= 0):
                            eaten[v] = True
                            c["kill_accident" if accident[a] else "kill_aimed"] += 1
                            c["kill_age_sum"] += int(self.age[v])
                            c["kill_newborn"] += int(self.age[v] <= 20)
                            c["kill_ratio_sum"] += size[a] / size[v]
                            c["kill_onebite"] += int(first and self.pain_prev[v] == 0)

                    order = mouthers[np.lexsort((self.ids[mouthers], -en[mouthers]))]
                    for i in order:
                        if done[i] or en[i] <= 0:
                            continue
                        v = vic[i]
                        if v >= 0:
                            c["m_res"] += 1; L("try_res", i, 1)
                            if not self.bite_residents:
                                continue
                            if vic[v] == i and not done[v] and en[v] > 0:  # 서로 물었다
                                done[v] = True
                                c["m_res"] += 1; L("try_res", i, 1)
                                c["fight"] += 1
                                en[i] -= FIGHT; L("out_fight", i, FIGHT); L("out_fight", v, FIGHT)
                                en[v] -= FIGHT
                                if size[i] > size[v]:
                                    tear(i, v)
                                elif size[v] > size[i]:
                                    tear(v, i)
                                else:
                                    c["fight_draw"] += 1
                            elif self.speed_mode and (action[v] < 8 or action[v] >= A_RUN0):
                                # 물린 쪽이 움직이기를 골랐다: 속도에 따라 확률로 빠져나간다
                                c["esc_try"] += 1; L("esc_against", i, 1)
                                if self.sprint_mode:  # 덮치는 쪽도 도망치는 쪽도 전력을 쓴다
                                    en[i] -= cfg.cost_move * size[i] * speed[i] ** 2; L("out_lunge", i, cfg.cost_move * size[i] * speed[i] ** 2)
                                    if action[v] < 8:
                                        action[v] += A_RUN0
                                if self.rng.random() < speed[v] / (speed[i] + speed[v]):
                                    c["esc_ok"] += 1; L("esc_lost", i, 1)
                                else:
                                    tear(i, v)
                            else:
                                tear(i, v)
                        elif corpse[ty[i], tx[i]] > 0:
                            c["m_corpse"] += 1; L("try_corpse", i, 1)
                            take = min(corpse[ty[i], tx[i]], mouthful[i] * MEAT)
                            corpse[ty[i], tx[i]] -= take
                            en[i] += take * eff_meat[i]
                            c["corpse_gain"] += take * eff_meat[i]; L("in_corpse", i, take * eff_meat[i])
                        else:
                            c["m_grass"] += 1; L("try_grass", i, 1)
                            take = min(grass[ty[i], tx[i]], mouthful[i])
                            grass[ty[i], tx[i]] -= take
                            en[i] += take * eff_grass[i]
                            c["grass_gain"] += take * eff_grass[i]; L("in_grass", i, take * eff_grass[i])

            everyone = np.ones(n, dtype=bool)
            if self.speed_mode:
                # 무는 쪽이 문다 → 물리게 된 주민(아직 행동 안 한 주민)이 아픔을 느끼고 반응을 고른다 → 결과 판정 → 이동
                first_mouth = (action == A_MOUTH) | ((action >= A_DIR0) & (action < A_RUN0))
                biters = np.flatnonzero((action >= A_DIR0) & (action < A_RUN0))
                if len(biters) and self.bite_residents:
                    bd = action[biters] - A_DIR0
                    bv = occ[(self.y[biters] + DIRS[bd, 1]) % H, (self.x[biters] + DIRS[bd, 0]) % W]
                    hit = (bv >= 0) & ~first_mouth[np.maximum(bv, 0)]
                    a_, v_, d_ = biters[hit], bv[hit], bd[hit]
                    if len(a_):
                        est = np.minimum(self.hp[v_], cfg.bite * size[a_] * self.flesh_bite * np.minimum(1.0, size[a_] / size[v_]))
                        np.add.at(self.pain, (v_, (d_ + 4) % 8), est / pain_unit)
                        redo = np.zeros(n, dtype=bool)
                        redo[v_] = True
                        again = self._think(self._sense(occ))
                        src = np.argmax(self.pain[redo], axis=1)
                        was, now = action[redo], again[redo]
                        c["redo"] += int(redo.sum())
                        c["redo_biteback"] += int((now == A_DIR0 + src).sum())
                        c["redo_move"] += int(((now < 8) | (now >= A_RUN0)).sum())
                        c["redo_was_move"] += int((was < 8).sum())
                        c["redo_changed"] += int((now != was).sum())
                        action[redo] = now
                        self.last_action = np.minimum(action, 255).astype(np.uint8)
                        self.pain[:] = 0.0  # 예고된 아픔은 지우고, 실제로 뜯긴 만큼만 다시 쌓는다
                do_mouth(everyone)
                self.last_action = np.minimum(action, 255).astype(np.uint8)
                do_moves()
            elif self.bite_first:
                # 무는 쪽이 먼저 행동한다. 아직 행동하지 않은 주민이 물리면, 아픔을 느끼고 다시 결정한다.
                first_mouth = (action == A_MOUTH) | ((action >= A_DIR0) & (action < A_RUN0))
                do_mouth(everyone)
                redo = (self.pain.sum(axis=1) > 0) & ~first_mouth & (self.energy > 0)
                if redo.any():
                    again = self._think(self._sense(occ))
                    src = np.argmax(self.pain[redo], axis=1)
                    was, now = action[redo], again[redo]
                    c["redo"] += int(redo.sum())
                    c["redo_biteback"] += int((now == A_DIR0 + src).sum())
                    c["redo_move"] += int(((now < 8) | (now >= A_RUN0)).sum())
                    c["redo_was_move"] += int((was < 8).sum())
                    c["redo_changed"] += int((now != was).sum())
                    action[redo] = now
                    self.last_action = np.minimum(action, 255).astype(np.uint8)
                    do_mouth(redo)
                do_moves()
            else:
                do_moves()
                do_mouth(everyone)
            L("out_overflow", everyone_idx, np.maximum(self.energy - cfg.max_energy * size, 0.0))
            np.minimum(self.energy, cfg.max_energy * size, out=self.energy)
            if self.hp_mode:  # 회복·성장: 에너지에 여유가 있으면 조금씩 몸으로 바꾼다
                spare = self.energy - 0.3 * cfg.max_energy * size
                heal = np.clip(np.minimum(self.heal * size, HP_MAX * grown - self.hp), 0.0, None)
                heal = np.where((self.hp > 0) & (spare > 0), np.minimum(heal, spare / self.flesh_k), 0.0)
                self.hp += heal
                self.energy -= heal * self.flesh_k
                L("out_grow", everyone_idx, heal * self.flesh_k)

            # 번식: 자식의 몸값을 부모가 낸다.
            parents = np.flatnonzero((action == A_REPRO) & (self.energy > cfg.cost_repro))
            if len(parents):
                self.energy[parents] -= cfg.cost_repro
                L("out_repro_try", parents, cfg.cost_repro)
                L("repro_try", parents, 1)
                d = self.rng.integers(0, 8, size=len(parents))
                tx = (self.x[parents] + DIRS[d, 0]) % W
                ty = (self.y[parents] + DIRS[d, 1]) % H
                occ = self._occupancy()
                ok = occ[ty, tx] < 0
                if ok.any():
                    winners, cells = self._resolve(parents[ok], (ty * W + tx)[ok])
                    noise = self.rng.standard_normal((len(winners), core.N_PARAMS)) * cfg.mut_sigma
                    child = self.genome[winners] + noise.astype(np.float32)
                    child[:, G_DIET] = np.clip(child[:, G_DIET], 0.0, 1.0)
                    child[:, G_SIZE] = np.maximum(child[:, G_SIZE], S_MIN)
                    if self.speed_mode:
                        child[:, G_SPEED] = np.maximum(child[:, G_SPEED], 1.0 if self.sprint_mode else V_MIN)
                    if self.heading_mode:
                        child[:, G_HEAD] = self.genome[winners, G_HEAD]
                        child[:, G_PARENT] = self.ids[winners]
                        child[:, G_REST] = 0
                    body = BODY * child[:, G_SIZE].astype(np.float64) * (self.flesh_k if self.hp_mode else 1.0)
                    can = self.energy[winners] > body
                    c["birth_fail"] += int((~can).sum())
                    if can.any():
                        winners, cells, child, body = winners[can], cells[can], child[can], body[can]
                        self.energy[winners] -= body
                        give = self.energy[winners] * cfg.child_frac
                        self.energy[winners] -= give
                        L("out_child", winners, body + give)
                        if self.recov > 0 and self.heading_mode:
                            self.genome[winners, G_REST] = np.ceil(self.recov * (body + give) / (cfg.max_energy * size[winners]))
                        L("births", winners, 1)
                        self._append(cells % W, cells // W, give, self.gen[winners] + 1, child)
                        c["births"] += len(winners)
                        eaten = np.concatenate([eaten, np.zeros(len(winners), dtype=bool)])

            # 죽음: 몸은 시체로 남는다.
            dead = (self.energy <= 0) | (self.hp_mode & (self.hp <= 0))
            old = (self.age >= cfg.max_age) & ~dead
            c["killed"] += int((dead & eaten).sum())
            c["starve"] += int((dead & ~eaten).sum())
            c["age"] += int(old.sum())
            if led is not None:
                for name, mask in (("d_killed", dead & eaten), ("d_starve", dead & ~eaten), ("d_age", old)):
                    np.add.at(led[name], grp[np.flatnonzero(mask[:n])], 1)
            gone = dead | old
            if gone.any():
                gx, gy = self.x[gone], self.y[gone]
                body = np.maximum(self.hp[gone], 0.0) * self.flesh_k if self.hp_mode else BODY * self.size[gone].astype(np.float64)
                left = body + np.maximum(self.energy[gone], 0.0)
                np.add.at(self.corpse, (gy, gx), left)
                self.corpse_age[gy, gx] = 0
                keep = ~gone
                for key in ("ids", "x", "y", "energy", "age", "gen", "genome", "last_action", "pain", "hp"):
                    setattr(self, key, getattr(self, key)[keep])

        # 시체 부패, 풀 재생
        has = self.corpse > 0
        if has.any():
            self.corpse[has] *= 1.0 - ROT
            self.corpse_age[has] += 1
            self.corpse[(self.corpse_age > CORPSE_LIFE) | (self.corpse < 0.01)] = 0.0
        regrow = cfg.grass_regrow * (self.winter_regrow if self.is_winter() else 1.0)
        np.minimum(self.grass + (regrow if self.fertile is None else regrow * self.fertile), cfg.grass_max, out=self.grass)
        if cfg.min_pop > 0 and self.n < cfg.min_pop:
            c["spawned"] += self._spawn_random(cfg.min_pop - self.n)
        self.step_count += 1
        c["pop_sum"] += self.n
        c["steps"] += 1
        return {"pop": self.n}

    def _speed_report(self) -> dict:
        if not self.speed_mode:
            return {}
        v = self.genome[:, G_SPEED].astype(np.float64)
        s, b = self.size.astype(np.float64), self.body()
        cc = lambda a, b_: float(np.corrcoef(a, b_)[0, 1]) if self.n > 2 and a.std() > 0 and b_.std() > 0 else None  # noqa: E731
        return {
            "speed_mean": float(v.mean()), "speed_p05": float(np.percentile(v, 5)), "speed_p95": float(np.percentile(v, 95)),
            "corr_speed_size": cc(v, s), "corr_speed_body": cc(v, b),
        }

    def report(self) -> dict:
        c = self.c
        div = lambda a, b: a / b if b else 0.0  # noqa: E731
        d, s = self.diet.astype(np.float64), self.size.astype(np.float64)
        food = c["grass_gain"] + c["flesh_gain"] + c["corpse_gain"]
        deaths = c["killed"] + c["starve"] + c["age"]
        mouths = c["m_grass"] + c["m_corpse"] + c["m_res"]
        carn, herb = d > 0.5, d <= 0.5
        return {
            "pop": div(c["pop_sum"], c["steps"]),
            "share_rest": div(c["n_rest"], c["obs"]),
            "share_move": div(c["n_move"], c["obs"]),
            "share_repro": div(c["n_repro"], c["obs"]),
            "share_mouth": div(mouths, c["obs"]),
            "mean_energy_frac": float((self.energy / (self.cfg.max_energy * s)).mean()),
            "diet_mean": float(d.mean()),
            "diet_herb": float((d < 0.2).mean()),
            "diet_mid": float(((d >= 0.2) & (d <= 0.8)).mean()),
            "diet_carn": float((d > 0.8).mean()),
            "size_mean": float(s.mean()),
            "size_p05": float(np.percentile(s, 5)),
            "size_p95": float(np.percentile(s, 95)),
            "size_of_carn": float(s[carn].mean()) if carn.any() else None,
            "size_of_herb": float(s[herb].mean()) if herb.any() else None,
            "corr_diet_size": float(np.corrcoef(d, s)[0, 1]) if self.n > 2 and d.std() > 0 and s.std() > 0 else None,
            "food_grass": div(c["grass_gain"], food),
            "food_flesh": div(c["flesh_gain"], food),
            "food_corpse": div(c["corpse_gain"], food),
            "mouth_grass": div(c["m_grass"], mouths),
            "mouth_corpse": div(c["m_corpse"], mouths),
            "mouth_resident": div(c["m_res"], mouths),
            "killed_share": div(c["killed"], deaths),
            "fights_per_1000": div(c["fight"] * 1000, c["obs"]),
            "fight_draw_share": div(c["fight_draw"], c["fight"]),
            "hurt_biteback": div(c["hurt_biteback"], c["hurt"]),
            "hurt_move": div(c["hurt_move"], c["hurt"]),
            "calm_move": div(c["calm_move"], c["calm"]),
            "killed": c["killed"], "starve": c["starve"], "age": c["age"],
            "bite_accident_share": div(c["res_accident"], c["res_accident"] + c["res_aimed"]),
            "kill_accident_share": div(c["kill_accident"], c["kill_accident"] + c["kill_aimed"]),
            "kill_victim_age": div(c["kill_age_sum"], c["kill_accident"] + c["kill_aimed"]),
            "kill_newborn_share": div(c["kill_newborn"], c["kill_accident"] + c["kill_aimed"]),
            "kill_size_ratio": div(c["kill_ratio_sum"], c["kill_accident"] + c["kill_aimed"]),
            "kill_onebite_share": div(c["kill_onebite"], c["kill_accident"] + c["kill_aimed"]),
            "redo_per_1000": div(c["redo"] * 1000, c["obs"]),
            "redo_biteback": div(c["redo_biteback"], c["redo"]),
            "redo_move": div(c["redo_move"], c["redo"]),
            "redo_was_move": div(c["redo_was_move"], c["redo"]),
            "redo_changed": div(c["redo_changed"], c["redo"]),
            "flesh_gain": c["flesh_gain"], "tears": c["tear"],
            "hp_frac": float((self.hp / (HP_MAX * s)).mean()),
            "body_mean": float(self.body().mean()),
            "adult_share": float((self.hp >= 0.9 * HP_MAX * s).mean()),
            "share_run": div(c["n_run"], c["obs"]), "run_extra_per_run": div(c["run_extra"], c["n_run"]),
            "bite_front_share": div(c["n_bite"], c["obs"]), "bite_hit": div(c["m_res"], c["n_bite"]), "turn_share": div(c["n_turn"], c["obs"]),
            "resting_share": div(c["resting"], c["obs"]),
            "esc_try": c["esc_try"], "esc_ok": c["esc_ok"],
            **self._speed_report(),
            "on_barren": float((~self.fertile[self.y, self.x]).mean()) if self.fertile is not None and self.n else 0.0,
            "births": c["births"], "birth_fail": c["birth_fail"], "spawned": c["spawned"],
            "max_gen": int(self.gen.max()),
        }


def run_phase(w: PredWorld3, steps: int, window: int) -> dict:
    w.reset_counters()
    for i in range(steps):
        if i == steps - window:
            w.reset_counters()
        w.step()
        if w.n == 0:
            return {"extinct_at": i + 1}
    return w.report()


def fmt(r: dict) -> str:
    if "extinct_at" in r:
        return f"멸종 ({r['extinct_at']}스텝째)"
    return (
        f"인구 {r['pop']:4.0f} | 식성 {r['diet_mean']:.2f} (초식 {r['diet_herb']*100:3.0f}% 중간 {r['diet_mid']*100:3.0f}% "
        f"육식 {r['diet_carn']*100:3.0f}%) | 덩치 {r['size_mean']:.2f} ({r['size_p05']:.2f}~{r['size_p95']:.2f}) | "
        f"먹은 것: 풀 {r['food_grass']*100:3.0f} 산 주민 {r['food_flesh']*100:3.0f} 시체 {r['food_corpse']*100:3.0f} | "
        f"물려 죽음 {r['killed_share']*100:3.0f}% | 힘겨루기 {r['fights_per_1000']:.2f}/천 | "
        f"물린 뒤 되물기 {r['hurt_biteback']*100:2.0f}% 이동 {r['hurt_move']*100:2.0f}% (평소 {r['calm_move']*100:2.0f}%) | 보충 {r['spawned']:.0f}"
    )


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", nargs="*", type=int, default=[1, 2, 3])
    p.add_argument("--rich-steps", type=int, default=40000)
    p.add_argument("--famine-steps", type=int, default=15000)
    p.add_argument("--regrow", nargs="*", type=float, default=[0.04, 0.01])
    p.add_argument("--window", type=int, default=5000)
    p.add_argument("--init-diet", default="0", help="처음 식성 (0~1 숫자, 또는 random)")
    p.add_argument("--out", default="runs/predation3")
    p.add_argument("--diet-curve", default="linear", choices=["linear", "convex", "bell"])
    p.add_argument("--size", type=int, default=0, help="맵 한 변 (0이면 기본)")
    p.add_argument("--blocks", type=int, default=0, help="풀밭을 blocks x blocks개 놓는다 (0이면 전부 풀밭)")
    p.add_argument("--patch", type=int, default=16, help="풀밭 한 변")
    p.add_argument("--flesh-k", type=float, default=1.0, help="살 1의 에너지 값")
    p.add_argument("--speed", action="store_true", help="속도 유전자 + 물린 쪽 반응 선택 + 도망 확률")
    p.add_argument("--pain-fix", action="store_true")
    p.add_argument("--grow", action="store_true", help="성장: 작게 태어나 자란다 (몸 = 체력). --hp 포함")
    p.add_argument("--heal", type=float, default=HEAL)
    p.add_argument("--flesh-bite", type=float, default=1.0, help="체력 모드: 살점 한 입 = 풀 한 입 x 이 값")
    p.add_argument("--hp", action="store_true", help="물기가 에너지 대신 몸(체력)을 깎는다")
    p.add_argument("--tear-frac", type=float, default=1.0, help="한 입에 상대 에너지의 이 비율까지만")
    p.add_argument("--bite-first", action="store_true", help="무는 쪽 먼저, 물린 쪽은 다시 결정")
    p.add_argument("--no-bite", action="store_true", help="주민을 물어도 아무 일도 없게 (비교용)")
    args = p.parse_args()
    PredWorld3.init_diet = None if args.init_diet == "random" else float(args.init_diet)
    PredWorld3.bite_residents = not args.no_bite
    PredWorld3.diet_curve = args.diet_curve
    PredWorld3.bite_first = args.bite_first
    PredWorld3.tear_frac = args.tear_frac
    PredWorld3.hp_mode = args.hp or args.grow
    PredWorld3.grow_mode = args.grow
    PredWorld3.speed_mode = args.speed
    PredWorld3.pain_fix = args.pain_fix
    PredWorld3.flesh_k = args.flesh_k
    if SPRINT:
        PredWorld3.speed_mode = PredWorld3.sprint_mode = True
    elif args.speed:
        core.N_PARAMS = N_BRAIN + 3
    PredWorld3.heading_mode = HEADING
    PredWorld3.heal = args.heal
    PredWorld3.flesh_bite = args.flesh_bite

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    result = {}
    t0 = time.perf_counter()
    for seed in args.seeds:
        cfg = Config(seed=seed)
        if args.size:
            cfg.width = cfg.height = args.size
        w = PredWorld3(cfg)
        if args.blocks:
            cell = cfg.width // args.blocks
            off = (cell - args.patch) // 2
            ax = (np.arange(cfg.width) % cell >= off) & (np.arange(cfg.width) % cell < off + args.patch)
            w.fertile = ax[:, None] & ax[None, :]
            w.grass[~w.fertile] = 0.0
        r = run_phase(w, args.rich_steps, args.window)
        result[f"seed{seed}"] = {"rich": r, "famine": {}}
        print(f"seed {seed} 풍요 {args.rich_steps}스텝: {fmt(r)}", flush=True)
        if "extinct_at" not in r:
            for g in args.regrow:
                w2 = copy.deepcopy(w)
                w2.cfg.grass_regrow = g
                w2.cfg.min_pop = 0
                r2 = run_phase(w2, args.famine_steps, args.window)
                result[f"seed{seed}"]["famine"][str(g)] = r2
                print(f"  재생 {g:<5}: {fmt(r2)}", flush=True)
        (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"저장: {out / 'result.json'}  ({time.perf_counter() - t0:.0f}초)")


if __name__ == "__main__":
    main()
