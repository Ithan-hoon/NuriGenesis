"""누리 프로토타입 코어.

화면 없이 도는 결정론적 시뮬레이션. 같은 seed면 같은 결과가 나온다.
여기 있는 수치는 전부 프로토타입용 잠정값이다 (NURI_DESIGN.md, PROGRESS.md 참고).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

# 8방향 (dx, dy). 0=북, 시계 방향.
DIRS = np.array(
    [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)],
    dtype=np.int64,
)
DIAGONAL = np.array([False, True, False, True, False, True, False, True])

A_MOUTH = 8  # 무언가를 입에 넣기
A_REST = 9
A_REPRO = 10
N_ACTIONS = 11
ACTION_NAMES = [
    "move_n", "move_ne", "move_e", "move_se", "move_s", "move_sw", "move_w", "move_nw",
    "mouth", "rest", "reproduce",
]

# 감각: 주변 5x5
_OFFS = [(dx, dy) for dy in range(-2, 3) for dx in range(-2, 3)]
OX = np.array([o[0] for o in _OFFS], dtype=np.int64)
OY = np.array([o[1] for o in _OFFS], dtype=np.int64)
CENTER = 12
OTHERS_COLS = np.array([i for i in range(25) if i != CENTER])

N_IN = 25 + 24 + 1  # 풀 25칸 + 다른 주민 24칸 + 자기 에너지
N_HID = 16
N_PARAMS = N_IN * N_HID + N_HID + N_HID * N_ACTIONS + N_ACTIONS


@dataclass
class Config:
    seed: int = 0
    width: int = 64
    height: int = 64
    init_pop: int = 100
    # 창세 보충: 인구가 이 값 밑으로 떨어지면 무작위 뇌를 가진 주민을 채워 넣는다.
    # 0이면 끄기. 자립했는지는 "보충이 더 이상 일어나지 않는가"로 판단한다.
    min_pop: int = 100

    grass_max: float = 8.0
    grass_regrow: float = 0.04  # 칸당 스텝당
    bite: float = 8.0  # 한 번에 입에 넣는 최대량

    init_energy: float = 30.0
    max_energy: float = 100.0
    cost_base: float = 0.2  # 살아 있기만 해도 드는 비용
    cost_move: float = 0.3
    diag_factor: float = 1.4142135623730951  # 대각선은 거리가 길어서 더 든다
    cost_mouth: float = 0.1
    cost_repro: float = 2.0
    child_frac: float = 0.5  # 번식 시 남은 에너지 중 자식에게 넘기는 비율
    max_age: int = 1000

    init_weight_sigma: float = 1.0
    mut_sigma: float = 0.05


class World:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.rng = np.random.Generator(np.random.PCG64(cfg.seed))
        self.step_count = 0
        self.next_id = 0
        self.grass = self.rng.uniform(0.0, cfg.grass_max, size=(cfg.height, cfg.width))

        self.ids = np.zeros(0, dtype=np.int64)
        self.x = np.zeros(0, dtype=np.int64)
        self.y = np.zeros(0, dtype=np.int64)
        self.energy = np.zeros(0, dtype=np.float64)
        self.age = np.zeros(0, dtype=np.int64)
        self.gen = np.zeros(0, dtype=np.int64)
        self.genome = np.zeros((0, N_PARAMS), dtype=np.float32)
        # 직전 스텝에 한 행동 (기록·뷰어용, 시뮬레이션 결과에는 영향 없음). 255 = 방금 태어남.
        self.last_action = np.zeros(0, dtype=np.uint8)

        self._spawn_random(cfg.init_pop)

    # ------------------------------------------------------------------ 보조
    @property
    def n(self) -> int:
        return int(self.ids.shape[0])

    def _occupancy(self) -> np.ndarray:
        occ = np.full((self.cfg.height, self.cfg.width), -1, dtype=np.int64)
        occ[self.y, self.x] = np.arange(self.n)
        return occ

    def _append(self, x, y, energy, gen, genome) -> None:
        k = len(x)
        new_ids = np.arange(self.next_id, self.next_id + k, dtype=np.int64)
        self.next_id += k
        self.ids = np.concatenate([self.ids, new_ids])
        self.x = np.concatenate([self.x, x])
        self.y = np.concatenate([self.y, y])
        self.energy = np.concatenate([self.energy, energy])
        self.age = np.concatenate([self.age, np.zeros(k, dtype=np.int64)])
        self.gen = np.concatenate([self.gen, gen])
        self.genome = np.concatenate([self.genome, genome])
        self.last_action = np.concatenate([self.last_action, np.full(k, 255, dtype=np.uint8)])

    def _spawn_random(self, k: int) -> int:
        """무작위 뇌를 가진 주민 k마리를 빈칸에 놓는다. 실제로 놓은 수를 돌려준다."""
        cfg = self.cfg
        occ = self._occupancy()
        free = np.flatnonzero(occ.ravel() < 0)
        k = min(k, len(free))
        if k <= 0:
            return 0
        cells = self.rng.choice(free, size=k, replace=False)
        genome = (self.rng.standard_normal((k, N_PARAMS)) * cfg.init_weight_sigma).astype(np.float32)
        self._append(
            x=cells % cfg.width,
            y=cells // cfg.width,
            energy=np.full(k, cfg.init_energy),
            gen=np.zeros(k, dtype=np.int64),
            genome=genome,
        )
        return k

    def _resolve(self, idx: np.ndarray, cells: np.ndarray):
        """같은 칸을 여럿이 노리면 에너지가 많은 쪽, 같으면 id가 작은 쪽이 이긴다."""
        order = np.lexsort((self.ids[idx], -self.energy[idx]))
        sorted_cells = cells[order]
        _, first = np.unique(sorted_cells, return_index=True)
        return idx[order[first]], sorted_cells[first]

    # ------------------------------------------------------------------ 뇌
    def _sense(self, occ: np.ndarray) -> np.ndarray:
        cfg = self.cfg
        xs = (self.x[:, None] + OX) % cfg.width
        ys = (self.y[:, None] + OY) % cfg.height
        grass = self.grass[ys, xs] / cfg.grass_max
        others = (occ[ys, xs] >= 0)[:, OTHERS_COLS]
        me = (self.energy / cfg.max_energy)[:, None]
        return np.concatenate([grass, others, me], axis=1).astype(np.float32)

    def _think(self, inp: np.ndarray) -> np.ndarray:
        n = self.n
        g = self.genome
        a = N_IN * N_HID
        b = a + N_HID
        c = b + N_HID * N_ACTIONS
        w1 = g[:, :a].reshape(n, N_HID, N_IN)
        b1 = g[:, a:b]
        w2 = g[:, b:c].reshape(n, N_ACTIONS, N_HID)
        b2 = g[:, c:]
        h = np.tanh(np.matmul(w1, inp[:, :, None])[:, :, 0] + b1)
        logits = np.matmul(w2, h[:, :, None])[:, :, 0] + b2
        # 확률적 선택 (Gumbel-max). 난수는 seed에서만 나오므로 결정론은 유지된다.
        noise = self.rng.gumbel(size=logits.shape)
        return np.argmax(logits + noise, axis=1)

    # ------------------------------------------------------------------ 한 스텝
    def step(self) -> dict:
        cfg = self.cfg
        W, H = cfg.width, cfg.height
        stats = {"births": 0, "deaths_starve": 0, "deaths_age": 0, "spawned": 0}
        counts = np.zeros(N_ACTIONS, dtype=np.int64)

        if self.n > 0:
            occ = self._occupancy()
            action = self._think(self._sense(occ))
            counts = np.bincount(action, minlength=N_ACTIONS)
            self.last_action = action.astype(np.uint8)

            self.age += 1
            self.energy -= cfg.cost_base

            # 이동: 성공하든 실패하든 힘은 든다. 이미 누가 있는 칸으로는 못 간다.
            movers = np.flatnonzero(action < 8)
            if len(movers):
                d = action[movers]
                self.energy[movers] -= cfg.cost_move * np.where(DIAGONAL[d], cfg.diag_factor, 1.0)
                tx = (self.x[movers] + DIRS[d, 0]) % W
                ty = (self.y[movers] + DIRS[d, 1]) % H
                ok = occ[ty, tx] < 0
                if ok.any():
                    winners, cells = self._resolve(movers[ok], (ty * W + tx)[ok])
                    self.x[winners] = cells % W
                    self.y[winners] = cells // W

            # 입에 넣기: 자기 칸에 있는 것을 넣는다. 풀이면 에너지가 된다.
            eaters = np.flatnonzero(action == A_MOUTH)
            if len(eaters):
                ex, ey = self.x[eaters], self.y[eaters]
                gain = np.minimum(self.grass[ey, ex], cfg.bite)
                self.grass[ey, ex] -= gain
                self.energy[eaters] += gain - cfg.cost_mouth
            np.minimum(self.energy, cfg.max_energy, out=self.energy)

            # 번식: 무성. 무작위 이웃 칸이 비어 있어야 태어난다. 실패해도 비용은 든다.
            parents = np.flatnonzero((action == A_REPRO) & (self.energy > cfg.cost_repro))
            if len(parents):
                self.energy[parents] -= cfg.cost_repro
                d = self.rng.integers(0, 8, size=len(parents))
                tx = (self.x[parents] + DIRS[d, 0]) % W
                ty = (self.y[parents] + DIRS[d, 1]) % H
                occ = self._occupancy()
                ok = occ[ty, tx] < 0
                if ok.any():
                    winners, cells = self._resolve(parents[ok], (ty * W + tx)[ok])
                    give = self.energy[winners] * cfg.child_frac
                    self.energy[winners] -= give
                    noise = self.rng.standard_normal((len(winners), N_PARAMS)) * cfg.mut_sigma
                    child_genome = self.genome[winners] + noise.astype(np.float32)
                    child_gen = self.gen[winners] + 1
                    self._append(cells % W, cells // W, give, child_gen, child_genome)
                    stats["births"] = len(winners)

            # 죽음
            starved = self.energy <= 0
            old = (self.age >= cfg.max_age) & ~starved
            stats["deaths_starve"] = int(starved.sum())
            stats["deaths_age"] = int(old.sum())
            keep = ~(starved | old)
            if not keep.all():
                self.ids = self.ids[keep]
                self.x = self.x[keep]
                self.y = self.y[keep]
                self.energy = self.energy[keep]
                self.age = self.age[keep]
                self.gen = self.gen[keep]
                self.genome = self.genome[keep]
                self.last_action = self.last_action[keep]

        # 풀 재생
        np.minimum(self.grass + cfg.grass_regrow, cfg.grass_max, out=self.grass)

        # 창세 보충
        if cfg.min_pop > 0 and self.n < cfg.min_pop:
            stats["spawned"] = self._spawn_random(cfg.min_pop - self.n)

        self.step_count += 1
        stats.update(
            step=self.step_count,
            pop=self.n,
            mean_energy=float(self.energy.mean()) if self.n else 0.0,
            grass_total=float(self.grass.sum()),
            max_gen=int(self.gen.max()) if self.n else 0,
            mean_gen=float(self.gen.mean()) if self.n else 0.0,
        )
        for name, c in zip(ACTION_NAMES, counts):
            stats[name] = int(c)
        return stats

    # ------------------------------------------------------------------ 기록
    def state_hash(self) -> str:
        h = hashlib.sha256()
        for arr in (self.grass, self.ids, self.x, self.y, self.energy, self.age, self.gen, self.genome):
            h.update(np.ascontiguousarray(arr).tobytes())
        h.update(str(self.step_count).encode())
        return h.hexdigest()

    def save(self, path: str | Path) -> None:
        meta = {
            "cfg": asdict(self.cfg),
            "step_count": self.step_count,
            "next_id": self.next_id,
            "rng": self.rng.bit_generator.state,
        }
        np.savez_compressed(
            path,
            meta=np.array(json.dumps(meta)),
            grass=self.grass, ids=self.ids, x=self.x, y=self.y,
            energy=self.energy, age=self.age, gen=self.gen, genome=self.genome,
        )

    @classmethod
    def load(cls, path: str | Path) -> "World":
        data = np.load(path, allow_pickle=False)
        meta = json.loads(str(data["meta"]))
        w = cls.__new__(cls)
        w.cfg = Config(**meta["cfg"])
        w.rng = np.random.Generator(np.random.PCG64())
        w.rng.bit_generator.state = meta["rng"]
        w.step_count = meta["step_count"]
        w.next_id = meta["next_id"]
        for key in ("grass", "ids", "x", "y", "energy", "age", "gen", "genome"):
            setattr(w, key, data[key])
        w.last_action = np.full(len(w.ids), 255, dtype=np.uint8)
        return w
