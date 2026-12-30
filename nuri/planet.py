"""누리의 세계 (주민 없이 혼자 굴러가는 땅·기온·물·풀).

만드는 순서는 세계 → 식물 → 동물이고, 이 파일은 첫 단계다.
- 땅: 씨앗 숫자로 만든 높낮이 한 장. 바다에 둘러싸인 한 덩어리 땅.
- 기온: 위도 + 계절 + 고도에서 계산. 지역마다 계절을 따로 정하지 않는다.
- 물: 비가 오고, 낮은 데로 흐르고, 고이고, 마르고, 추우면 눈으로 쌓인다.
- 식물: 움직이지 않고 뇌가 없으며 유전자만 가진다. 한 곳에 심은 한 종류에서 시작해 씨로 퍼지며 달라진다.

세계는 직사각형이고 사방이 이어진다. 맨 위와 맨 아래는 둘 다 극이라 추운 곳끼리 만난다.
모든 수치는 임시값이다 (PROGRESS.md의 "세계 단계 임시 수치" 참고).
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass

import numpy as np

N4 = ((0, 1), (0, -1), (1, 0), (-1, 0))
N8 = N4 + ((1, 1), (1, -1), (-1, 1), (-1, -1))


@dataclass
class PlanetConfig:
    seed: int = 1
    width: int = 256
    height: int = 256
    land_frac: float = 0.36  # 땅의 비율
    island: float = 0.0  # 본토 반대편 바다에 두는 섬의 반지름 (세계 너비에 대한 비율, 0이면 없음). 본토와 같은 위도.
    land_shift: float = 0.0  # 땅과 바다를 모양 그대로 남쪽으로 옮기는 거리 (세계 높이에 대한 비율, 0이면 그대로. 음수면 북쪽). 위도만 달라진다.
    plant_seed: int = 0  # 식물의 번호: 씨가 퍼지고 변이하는 난수를 정한다. 0이면 세계의 번호에서 이어 쓴다 (전과 같다). 땅과 날씨는 달라지지 않는다.
    year: int = 4000  # 한 해의 스텝 수 (하루의 20배)
    day: int = 200  # 하루의 스텝 수 (낮과 밤이 반반). 0이면 밤낮이 없다
    night_light: float = 0.2  # 한밤의 밝기 (한낮이 1)
    night_cool: float = 8.0  # 한낮과 한밤의 기온 차 (땅). 바다는 여기에 sea_damp를 곱한다
    # 기온 (도)
    t_equator: float = 29.0
    t_pole: float = -22.0
    season_amp: float = 16.0  # 극에서의 계절 폭 (적도는 0)
    sea_damp: float = 0.4  # 바다 위는 계절 폭이 이만큼만
    lapse: float = 34.0  # 가장 높은 봉우리에서 내려가는 기온
    weather_temp: float = 3.0  # 날씨에 따른 기온 흔들림
    # 비
    rain: float = 0.010  # 스텝당 기본 강수량 (물 깊이 단위)
    coast_reach: float = 28.0  # 바다에서 이만큼 멀어지면 비가 뚜렷이 준다 (칸)
    # 물
    relief: float = 120.0  # 가장 높은 봉우리의 높이 (물 깊이 단위)
    evap: float = 0.0030  # 25도에서 고인 물이 스텝당 마르는 양
    seep: float = 0.0010  # 고인 물이 땅으로 스미는 양
    melt: float = 0.0040  # 1도당 스텝당 녹는 눈
    # 흙의 물기 (0~1)
    soil_gain: float = 12.0  # 비 1이 올리는 물기
    soil_dry: float = 0.0016  # 25도에서 스텝당 마르는 물기
    # 식물 (유전자: 좋아하는 기온, 견디는 폭, 물 욕심, 씨 버티기)
    plant_every: int = 4  # 식물은 이만큼의 스텝마다 한 번 계산한다
    plant_grow: float = 0.004  # 군락: 한 칸에 든 먹이가 5배이고 자라는 속도는 5분의 1 (2026-12-25 전에는 0.020)
    plant_die: float = 0.0012  # 자라는 속도와 같이 5분의 1 (전에는 0.006)
    root_grow: float = 0.002  # 뿌리가 깊어지는 빠르기 (잎이 뿌리보다 무성할 때, 스텝당)
    root_die: float = 0.001  # 뿌리가 마르는 빠르기 (잎이 뿌리보다 적을 때, 스텝당)
    seed_rate: float = 0.080  # 다 자란 식물이 스텝당 옆 칸에 씨를 보낼 확률
    seed_far: float = 0.04  # 씨가 멀리 날아갈 확률
    invade: float = 0.6  # 이미 식물이 있는 칸에 들어설 확률 (그 자리에서 더 잘 자라는 만큼)
    mut_temp: float = 0.6  # 돌연변이 크기: 좋아하는 기온 (도)
    mut_width: float = 0.25  # 견디는 폭 (도)
    mut_thirst: float = 0.02  # 물 욕심
    mut_dorm: float = 0.03  # 씨 버티기
    first_plant: tuple = (22.0, 9.0, 0.5, 0.2, 0.0, 0.0, 1.5, 0.0, 0.0, 0.0, 0.5)  # 첫 식물: 22도를 좋아하고, 폭 9도, 물 욕심 중간, 씨는 조금 남김, 땅에서 산다
    first_weed: tuple = (22.0, 9.0, 0.5, 0.2, 1.0, 0.0, 1.5, 0.0, 0.0, 0.0, 0.5)  # 첫 해초: 같은 식물인데 물에서 산다
    weed_depth: float = 0.15  # 해초가 자랄 수 있는 바다의 깊이 (바다의 가장 깊은 곳이 1). 얕을수록 빛이 많다
    sea_nutr: float = 0.5  # 얕은 바다의 양분의 처음 값. 2026-12-25부터 바다도 칸마다 양분을 갖는다 (전에는 늘 이 값으로 고정)
    leak_root: float = 0.05  # 뿌리가 꽉 찬 땅에서 풀이 죽을 때 씻겨 나가는 양분의 비율 (뿌리가 흙을 붙잡는다)
    leak_bare: float = 0.20  # 뿌리가 없는 땅에서 씻겨 나가는 비율. 그 사이는 뿌리에 따라 곧게 잇는다 (2026-12-26 전에는 어디서나 1 - nutr_back = 0.2)
    uplift: float = 0.005  # 바다 밑이 다시 땅이 된다: 스텝마다 깊은 바다의 통 × 이 값이 땅의 흙으로 간다 (메마른 칸일수록 많이). 2026-12-26 전에는 nutr_new만큼 그냥 생겼다
    up_rate: float = 0.0005  # 겨울 뒤집힘: 물이 가장 찬 얕은 바다 칸이 스텝마다 받는 양 = 깊은 바다의 통 × 이 값 ÷ 얕은 바다의 칸 수
    up_warm: float = 12.0  # 물이 이보다 따뜻하면 위아래가 섞이지 않는다 (도)
    up_cold: float = 2.0  # 이보다 차면 가장 세게 섞인다
    sea_mix: float = 0.05  # 바닷물이 섞이는 빠르기: 스텝마다 옆 얕은 바다 칸들과의 차이가 이만큼 줄어든다
    mut_aqua: float = 0.03  # 물살이 유전자의 변이
    mut_tox: float = 0.02  # 독의 양의 변이 (0~1)
    mut_toxkind: float = 0.05  # 독의 종류의 변이 (0~3: 0대 = 살을 깎는 독, 1대 = 굼뜨게 하는 독, 2대 = 말리는 독)
    mut_scent: float = 0.02  # 식물이 타고난 냄새의 변이 (냄새 셋, 각각 0~1)
    mut_color: float = 0.02  # 식물의 색의 변이 (0~1, 기능 없음)
    tox_cost: float = 0.5  # 독을 가득 만들면 자라는 힘이 이만큼 준다
    width_cost: float = 0.5  # 견디는 폭이 넓을수록 덜 자라는 정도
    plant_drink: float = 0.0012  # 다 자란 물 욕심 1짜리 식물이 스텝당 흙에서 빨아들이는 물기
    dorm_cost: float = 0.4  # 씨에 다 쏟으면 자라는 힘이 이만큼 준다
    seed_make: float = 0.010  # 씨가 쌓이는 빠르기
    seed_rot: float = 0.0003  # 땅속 씨가 스텝당 사라지는 비율
    # 흙의 양분 (0~1)
    nutr_start: float = 0.5
    nutr_body: float = 0.6  # 다 자란 식물 한 무리의 몸에 든 양분
    nutr_back: float = 0.2  # 바다에서 해초가 죽을 때 그 자리 물로 돌아가는 비율 (나머지는 깊은 바다로 가라앉는다). 땅은 leak_root, leak_bare를 쓴다. 2026-12-26 전에는 0.8
    nutr_new: float = 0.00005  # 바위가 삭아 스텝당 새로 생기는 양분 (모자란 만큼에 비례)


def fractal(rng: np.random.Generator, h: int, w: int, beta: float, fmin: float = 0.0) -> np.ndarray:
    """사방이 이어지는 잡음. beta가 클수록 큰 덩어리 위주. 평균 0, 표준편차 1."""
    fy = np.fft.fftfreq(h)[:, None] * h
    fx = np.fft.fftfreq(w)[None, :] * w
    f = np.sqrt(fx * fx + fy * fy)
    amp = np.where(f > fmin, 1.0 / np.maximum(f, 1.0) ** beta, 0.0)
    amp[0, 0] = 0.0
    spec = np.fft.fft2(rng.standard_normal((h, w))) * amp
    out = np.fft.ifft2(spec).real
    return (out - out.mean()) / out.std()


def nbr_mean(a: np.ndarray, nb=N8) -> np.ndarray:
    return sum(np.roll(a, s, (0, 1)) for s in nb) / len(nb)


class Planet:
    def __init__(self, cfg: PlanetConfig | None = None):
        self.cfg = cfg = cfg or PlanetConfig()
        H, W = cfg.height, cfg.width
        rng = np.random.default_rng(np.random.PCG64(cfg.seed))
        self.t = 0
        self.rng = rng
        k = self.scale = W / 256.0  # 256을 기준으로 한 배율. 칸 수로 정한 값들은 여기에 맞춰 늘린다

        # ── 땅 ──────────────────────────────────────────
        yy = (np.arange(H)[:, None] + 0.5) / H
        xx = (np.arange(W)[None, :] + 0.5) / W
        warp_x = fractal(rng, H, W, 2.2) * 0.045
        warp_y = fractal(rng, H, W, 2.2) * 0.045
        dx = (xx + warp_x - 0.5) / 0.36
        dy = (yy + warp_y - 0.5) / 0.40  # 남북으로 길게: 여러 기후에 걸치도록
        blob = 1.0 - np.sqrt(dx * dx + dy * dy)  # 가운데가 높고 가장자리가 낮다
        raw = 1.5 * blob + 0.55 * fractal(rng, H, W, 2.0)
        sea = np.quantile(raw, 1.0 - cfg.land_frac)
        land = self._largest(raw > sea)  # 한 덩어리만 남긴다
        self.island = np.zeros((H, W), dtype=bool)
        if cfg.island > 0:
            # 섬: 본토의 동서 반대편(세계의 왼쪽·오른쪽 끝이 만나는 곳), 적도에. 본토의 모양이 바뀌지 않게 난수를 따로 쓴다.
            rng2 = np.random.default_rng(np.random.PCG64(cfg.seed + 7919))
            ix = np.minimum(xx, 1.0 - xx) / cfg.island
            iy = (yy - 0.5) / (cfg.island * 1.3)
            isl = 1.0 - np.sqrt(ix * ix + iy * iy) + 0.3 * fractal(rng2, H, W, 2.0)
            self.island = self._largest((isl > 0) & ~land & (np.sqrt(ix * ix + iy * iy) < 1.6))
            raw = np.where(isl > -1.0, np.maximum(raw, sea + 0.25 * (raw.max() - sea) * isl), raw)  # 섬 둘레는 얕은 바다
            land = land | self.island
        self.land = land

        # 바다에서의 거리 (칸)
        d = np.where(land, 1e9, 0.0)
        for _ in range(max(H, W)):
            nd = d
            for s in N4:
                nd = np.minimum(nd, np.roll(d, s, (0, 1)) + 1.0)
            if np.array_equal(nd, d):
                break
            d = nd
        for _ in range(8):  # 모난 데를 둥글린다
            d = np.where(land, nbr_mean(d), 0.0)
        self.coast = d

        # 높낮이: 낮은 들판 + 띠 모양으로 모인 산줄기. 바닷가는 낮다.
        def unit(a):
            return (a - a.min()) / (a.max() - a.min())

        plain = 0.02 + 0.14 * unit(fractal(rng, H, W, 2.1)) + 0.0022 * np.minimum(d / k, 80.0)  # 안쪽일수록 조금 높아 물이 바다로 빠진다
        belt = np.clip(fractal(rng, H, W, 2.6) * 0.9 + 0.45, 0.0, 1.0)  # 산이 모이는 곳
        ridge = np.clip(1.0 - np.abs(fractal(rng, H, W, 2.1)) * 1.3, 0.0, 1.0) ** 2
        up = np.clip(d / (7.0 * k), 0.0, 1.0)
        e = (plain + belt * ridge + 0.028 * fractal(rng, H, W, 1.9, 6.0) + 0.004 * fractal(rng, H, W, 1.2)) * up
        e = np.clip(e / e[land].max(), 0.002, 1.0)
        # 물길 파기: 빗물이 모여 흐를 자리를 따라 땅을 조금 깎는다 (오랜 침식을 흉내 낸 것)
        # 먼저 웅덩이를 대부분 메워 물이 바다까지 빠지게 한다 (조금 남긴 것이 호수가 된다)
        e = np.where(land, e + 0.93 * (self._fill(e, land) - e), e)
        for _ in range(5):
            route = self._fill(e + 0.003 * fractal(rng, H, W, 0.8), land)
            acc = self._gather(np.where(land, route, -1.0))
            cut = (np.log1p(acc) / np.log1p(acc[land].max())) ** 2
            cut = 0.5 * cut + 0.5 * nbr_mean(cut)
            e = np.where(land, np.maximum(e - 0.05 * cut * up, 0.002), e)
        self.gather = np.where(land, acc, 0.0)
        depth = np.clip((sea - raw) / (sea - raw.min()), 0.0, 1.0)
        self.elev = np.where(land, e, -np.maximum(depth, 0.02))  # 땅은 0~1, 바다는 -1~0
        self.ground = np.where(land, e, 0.0) * cfg.relief  # 물 흐름 계산용 높이
        self.flow_steps = max(1, round(k))  # 칸이 잘아진 만큼 한 스텝에 여러 칸을 흐른다 (맵 크기와 상관없이 같은 빠르기로 빠지도록)
        e = self.elev
        self.lat = np.broadcast_to(1.0 - 2.0 * yy, (H, W)).copy()  # 위가 북극(+1), 아래가 남극(-1)

        # 걷기 어려움: 옆 칸과의 높이 차 가운데 가장 큰 것
        self.slope = np.max([np.abs(e - np.roll(e, s, (0, 1))) for s in N8], axis=0) * land * k

        # 땅 옮기기: 다 만든 땅과 바다를 통째로 남북으로 민다 (세계는 위아래로 이어져 있다). 위도는 그대로 두니 땅이 놓인 위도만 달라진다.
        rows = int(round(getattr(cfg, "land_shift", 0.0) * H))
        if rows:
            for name in ("land", "island", "coast", "gather", "elev", "ground", "slope"):
                setattr(self, name, np.roll(getattr(self, name), rows, 0))
            land, e = self.land, self.elev

        # ── 날씨 (천천히 흘러가는 구름 두 겹) ──────────────
        self._cloud_a = fractal(rng, H, W, 1.9)
        self._cloud_b = fractal(rng, H, W, 1.7)
        self._temp_noise = fractal(rng, H, W, 2.3)
        if getattr(cfg, "plant_seed", 0):  # 여기부터의 난수는 식물만 쓴다. 번호를 따로 주면 같은 땅과 날씨에서 식물의 운만 달라진다.
            self.rng = np.random.default_rng(np.random.PCG64(cfg.plant_seed))

        # ── 상태 ────────────────────────────────────────
        self.water = np.zeros((H, W))  # 땅 위에 고이거나 흐르는 물
        self.snow = np.zeros((H, W))
        self.soil = np.where(land, 0.3, 0.0)  # 흙의 물기
        self.plant = np.zeros((H, W))  # 식물의 양 (0~1). 처음엔 아무것도 없다
        self.gene = np.zeros((H, W, 11))  # (맨 끝 = 색) 칸마다 그 자리 식물의 유전자 (좋아하는 기온, 견디는 폭, 물 욕심, 씨, 물살이, 독의 양, 독의 종류, 타고난 냄새 셋)
        self.shallow = ~land & (self.elev > -cfg.weed_depth)  # 해초가 자랄 수 있는 얕은 바다
        self.grow = land | self.shallow  # 식물이 자랄 수 있는 곳
        self.light = np.where(self.shallow, 1.0 + self.elev / cfg.weed_depth, 1.0)  # 물속의 빛 (얕을수록 1에 가깝다)
        self.seed = np.zeros((H, W))  # 땅속에서 버티는 씨 (그 칸 식물의 것)
        self.root = np.zeros((H, W))  # 뿌리 (0~1): 우거진 채로 오래 있으면 깊어지고, 계속 뜯기면 마른다. 다시 자라는 힘은 여기서 나온다
        self.nutr = np.where(land, cfg.nutr_start, np.where(self.shallow, cfg.sea_nutr, 0.0))  # 흙의 양분, 얕은 바다에서는 물에 든 양분
        self.sea_nutr_live = True
        self.temp = np.zeros((H, W))
        self.rain = np.zeros((H, W))
        self._climate()

    @staticmethod
    def _fill(e: np.ndarray, land: np.ndarray, eps: float = 2e-5) -> np.ndarray:
        """웅덩이 메우기: 어느 칸에서든 내리막만 따라 바다에 닿도록 낮은 곳을 채운 높이."""
        H, W = e.shape
        out = e.copy()
        seen = ~land
        heap = []
        ys, xs = np.nonzero(land & (nbr_mean((~land).astype(float)) > 0))  # 바닷가
        for y, x in zip(ys.tolist(), xs.tolist()):
            heap.append((out[y, x], y, x))
            seen[y, x] = True
        heapq.heapify(heap)
        while heap:
            h, y, x = heapq.heappop(heap)
            for dy, dx in N8:
                ny, nx = (y + dy) % H, (x + dx) % W
                if not seen[ny, nx]:
                    seen[ny, nx] = True
                    nh = max(out[ny, nx], h + eps)
                    out[ny, nx] = nh
                    heapq.heappush(heap, (nh, ny, nx))
        return out

    @staticmethod
    def _gather(g: np.ndarray) -> np.ndarray:
        """칸마다 "여기로 모여드는 윗물의 칸 수". 물은 가장 낮은 이웃으로 간다고 본다."""
        H, W = g.shape
        idx = np.arange(H * W).reshape(H, W)
        best_h, best_i = g.copy(), np.full((H, W), -1)
        for s in N8:
            nh, ni = np.roll(g, s, (0, 1)), np.roll(idx, s, (0, 1))
            lower = nh < best_h
            best_h, best_i = np.where(lower, nh, best_h), np.where(lower, ni, best_i)
        to = best_i.ravel()
        acc = np.ones(H * W)
        for i in np.argsort(-g.ravel(), kind="stable"):
            j = to[i]
            if j >= 0:
                acc[j] += acc[i]
        return acc.reshape(H, W)

    @staticmethod
    def _largest(land: np.ndarray) -> np.ndarray:
        lab = np.where(land, np.arange(land.size).reshape(land.shape) + 1, 0)
        while True:
            new = lab
            for s in N4:
                new = np.maximum(new, np.roll(lab, s, (0, 1)))
            new = np.where(land, new, 0)
            if np.array_equal(new, lab):
                break
            lab = new
        ids, counts = np.unique(lab[lab > 0], return_counts=True)
        return lab == ids[np.argmax(counts)]

    # 계절: 북반구 기준 -1(한겨울) ~ +1(한여름). 남반구는 반대.
    def season(self) -> float:
        return float(np.sin(2 * np.pi * self.t / self.cfg.year))

    # 해: +1(한낮) ~ -1(한밤). 하루는 해 뜰 녘에 시작한다.
    def sun(self) -> float:
        d = getattr(self.cfg, "day", 0)
        return float(np.sin(2 * np.pi * self.t / d)) if d > 0 else 1.0

    # 밝기: 한낮 1 ~ 한밤 night_light. 해 뜰 녘과 질 녘에 서서히 바뀐다.
    def daylight(self) -> float:
        dark = getattr(self.cfg, "night_light", 1.0)
        return dark + (1.0 - dark) * float(np.clip(0.5 + 1.5 * self.sun(), 0.0, 1.0))

    def _climate(self) -> None:
        cfg = self.cfg
        s = self.season()
        lat = self.lat
        # 구름: 한 겹은 동쪽으로, 한 겹은 서북쪽으로 천천히 흐른다
        k = self.scale
        a = np.roll(self._cloud_a, (int(self.t * k / 23), int(self.t * k / 6)), (0, 1))
        b = np.roll(self._cloud_b, (-int(self.t * k / 17), -int(self.t * k / 11)), (0, 1))
        cloud = (a + b) / 1.414
        self.cloud = cloud

        base = cfg.t_equator - (cfg.t_equator - cfg.t_pole) * np.abs(lat) ** 1.5
        amp = cfg.season_amp * lat * np.where(self.land, 1.0, cfg.sea_damp)  # 남반구는 부호가 반대
        tn = np.roll(self._temp_noise, int(self.t * k / 9), 1)
        self.temp = base + amp * s - cfg.lapse * np.maximum(self.elev, 0.0) + cfg.weather_temp * tn - 1.5 * np.clip(cloud, 0, 2)
        self.temp = self.temp + 0.5 * getattr(cfg, "night_cool", 0.0) * self.sun() * np.where(self.land, 1.0, cfg.sea_damp)  # 낮에는 덥고 밤에는 춥다 (평균은 그대로)

        # 비: 적도와 중간 위도가 축축하고 그 사이와 극이 메마르다. 비 오는 띠는 여름인 쪽으로 옮겨 간다.
        ls = lat - 0.12 * s
        band = 0.07 + 1.0 * np.exp(-((ls / 0.17) ** 2)) + 0.6 * np.exp(-(((np.abs(ls) - 0.58) / 0.15) ** 2))
        near_sea = 0.25 + 0.75 * np.exp(-self.coast / (cfg.coast_reach * k))
        mount = 1.0 + 1.2 * np.maximum(self.elev, 0.0)
        storm = np.clip((cloud - 0.35) * 2.2, 0.0, 3.0)
        self.rain = cfg.rain * band * near_sea * mount * storm

    def wake_sea(self) -> None:
        """옛 세계 (바다의 양분이 고정이던 때의 것)를 읽었으면 얕은 바다에 처음 양분을 채운다."""
        if not getattr(self, "sea_nutr_live", False):
            self.nutr = np.where(self.shallow, self.cfg.sea_nutr, self.nutr)
            self.sea_nutr_live = True

    def step(self) -> None:
        cfg = self.cfg
        self.wake_sea()
        self.t += 1
        self._climate()
        land, T = self.land, self.temp
        warm = np.clip(T, 0.0, None) / 25.0

        # 비와 눈
        rain = self.rain * land
        cold = T < 0.0
        self.snow += np.where(cold, rain, 0.0)
        self.water += np.where(cold, 0.0, rain)
        melt = np.minimum(self.snow, cfg.melt * np.clip(T, 0.0, None))
        self.snow -= melt
        self.water += melt

        # 물은 낮은 데로: 가장 낮은 이웃과 수면을 절반쯤 맞추고, 낮은 이웃들에게 차이만큼 나눠 준다
        for _ in range(self.flow_steps):
            surf = self.ground + self.water
            diffs = [np.clip(surf - np.roll(surf, s, (0, 1)), 0.0, None) for s in N8]
            steep = [df**3 for df in diffs]  # 가파른 쪽으로 몰아 준다 (얇게 퍼지지 않고 물길이 되도록)
            total = sum(steep)
            out = np.minimum(self.water, 0.5 * np.maximum.reduce(diffs))
            share = np.divide(out, total, out=np.zeros_like(out), where=total > 0)
            self.water -= out
            for s, df in zip(N8, steep):
                self.water += np.roll(share * df, (-s[0], -s[1]), (0, 1))
            self.water *= land  # 바다에 닿은 물은 바다가 된다

        # 마르고 스민다
        wet = self.water > 0.02
        loss = np.minimum(self.water, cfg.evap * warm + cfg.seep)
        self.water -= loss

        # 흙의 물기: 비, 고인 물, 옆 칸에서 번지는 것
        soil = self.soil + cfg.soil_gain * np.where(cold, 0.0, rain) + cfg.soil_gain * melt * 0.5
        soil = np.where(wet, np.maximum(soil, 0.9), soil)
        soil += 0.05 * (nbr_mean(soil) - soil)
        soil -= cfg.soil_dry * (0.35 + warm)
        self.soil = np.clip(soil, 0.0, 1.0) * land

        if self.t % cfg.plant_every == 0:
            self._plants(cfg.plant_every)

    # ── 식물 ─────────────────────────────────────────────
    # 움직이지 않고 뇌가 없다. 칸 하나에 한 무리. 유전자 셋:
    #   좋아하는 기온 / 견디는 폭 (넓으면 어디서나 조금, 좁으면 제자리에서 많이)
    #   물 욕심 (크면 빨리 자라지만 흙을 말리고 메마르면 죽는다) / 씨 버티기 (크면 덜 자라지만 죽어도 땅속 씨에서 다시 난다)
    @property
    def grass(self) -> np.ndarray:  # 예전 이름
        return self.plant

    def _need(self, thirst):
        return 0.06 + 0.55 * thirst

    def vigor(self, gene, T=None, soil=None):
        """이 유전자가 이 기온과 물기에서 자라는 힘 (0~1.5쯤)."""
        T = self.temp if T is None else T
        soil = np.where(self.shallow, 1.0, self.soil if soil is None else soil)  # 바다에서는 물이 모자랄 일이 없다
        topt, wid, th = gene[..., 0], np.maximum(gene[..., 1], 1.0), gene[..., 2]
        f_t = np.exp(-(((T - topt) / wid) ** 2)) * (9.0 / wid) ** self.cfg.width_cost
        f_m = np.clip((soil - self._need(th)) / 0.25, 0.0, 1.0)
        f_n = np.clip((self.nutr - (0.05 + 0.45 * th)) / 0.2, 0.0, 1.0)  # 빨리 자라는 식물일수록 기름진 흙이 필요하다
        aqua = np.clip(gene[..., 4], 0.0, 1.0)  # 물살이: 0 = 땅의 식물, 1 = 해초. 어중간하면 어디서도 잘 못 자란다
        f_w = np.where(self.shallow, aqua * self.light, 1.0 - aqua)
        return f_w * f_t * f_m * f_n * (0.45 + 1.1 * th) * (1.0 - self.cfg.dorm_cost * gene[..., 3]) * (1.0 - self.cfg.tox_cost * np.clip(gene[..., 5], 0.0, 1.0))

    def plant_smell(self, y, x) -> np.ndarray:
        """그 칸의 식물에서 나는 냄새 셋 (0~1). 독은 제 종류의 냄새를 내고, 거기에 식물이 타고난 냄새가 더해진다."""
        g = self.gene[y, x]
        s = g[..., 7:10].copy()
        kind = np.clip(g[..., 6].astype(np.int64), 0, 2)
        s += (np.arange(3) == kind[..., None]) * np.clip(g[..., 5], 0.0, 1.0)[..., None]
        return np.clip(s, 0.0, 1.0) * (self.plant[y, x] > 0.02)[..., None]

    def sow(self, n: int = 2) -> tuple[int, int]:
        """첫 식물을 한 곳에 심는다 (그 식물이 가장 잘 자랄 자리)."""
        g = np.broadcast_to(np.array(self.cfg.first_plant), self.gene.shape)
        island = getattr(self, "island", np.zeros_like(self.land))
        H, W = self.land.shape
        for part in ([self.land & ~island, island] if island.any() else [self.land]):  # 땅덩이마다 한 곳씩
            v = np.where(part, self.vigor(g), -1.0)
            y, x = np.unravel_index(np.argmax(v), v.shape)
            for dy in range(-n, n + 1):
                for dx in range(-n, n + 1):
                    yy, xx = (y + dy) % H, (x + dx) % W
                    if self.land[yy, xx]:
                        self.plant[yy, xx] = 0.3
                        self.gene[yy, xx] = self.cfg.first_plant
        # 첫 해초도 한 곳에 (얕은 바다 가운데 가장 잘 자랄 자리)
        gw = np.broadcast_to(np.array(self.cfg.first_weed), self.gene.shape)
        v = np.where(self.shallow, self.vigor(gw), -1.0)
        wy, wx = np.unravel_index(np.argmax(v), v.shape)
        for dy in range(-n, n + 1):
            for dx in range(-n, n + 1):
                yy, xx = (wy + dy) % H, (wx + dx) % W
                if self.shallow[yy, xx]:
                    self.plant[yy, xx] = 0.3
                    self.gene[yy, xx] = self.cfg.first_weed
        return int(y), int(x)

    def _plants(self, dt: int) -> None:
        cfg, rng = self.cfg, self.rng
        H, W = self.land.shape
        T, soil, b, g = self.temp, self.soil, self.plant, self.gene
        topt, wid, th = g[..., 0], g[..., 1], g[..., 2]
        if not hasattr(self, "root"):
            self.root = np.zeros((H, W))
        root = self.root
        have = (b > 0) | (root > 0.02)  # 잎이 다 뜯겨도 뿌리가 살아 있으면 다시 난다
        r = np.where(have, self.vigor(g), 0.0)
        need = self._need(th)
        stress = (
            (1.0 - np.exp(-(((T - topt) / (1.7 * np.maximum(wid, 1.0))) ** 2)))  # 견디는 폭을 벗어난 더위·추위
            + np.clip(1.0 - np.where(self.shallow, 1.0, soil) / (0.6 * need), 0.0, 1.0)  # 가뭄
            + np.where(self.shallow, 1.0 - np.clip(g[..., 4], 0.0, 1.0), 0.0)  # 물살이가 아닌 식물은 바다에서 못 버틴다
            + (self.snow > 0.3)
            + (self.water > 0.6) * 2.0
        )
        old = b
        b = b + dt * (cfg.plant_grow * r * np.maximum(b, root) * (1.0 - b) - cfg.plant_die * b * np.clip(stress, 0.0, 3.0))  # 자라는 힘 = 뿌리(와 잎) × 그 자리의 기온·물기·흙의 양분
        b = np.where(b < 0.004, 0.0, np.clip(b, 0.0, 1.0)) * self.grow

        # 양분: 자란 만큼 흙에서 가져가고, 죽은 만큼 (대부분) 흙으로 돌아간다. 바위가 삭아 아주 천천히 새로 생긴다.
        lb, lr = getattr(cfg, "leak_bare", 1.0 - cfg.nutr_back), getattr(cfg, "leak_root", 1.0 - cfg.nutr_back)
        leak = np.where(self.land, lb + (lr - lb) * root, 1.0 - cfg.nutr_back)  # 땅은 뿌리만큼 붙잡는다. 바다는 늘 nutr_back만큼 돌아온다
        self.root = np.clip(root + dt * np.where(b > root, getattr(cfg, "root_grow", 0.002), getattr(cfg, "root_die", 0.001)) * (b - root), 0.0, 1.0) * self.grow
        d = b - old
        take = cfg.nutr_body * np.clip(d, 0.0, None)
        give = cfg.nutr_body * (1.0 - leak) * np.clip(-d, 0.0, None)
        # 바위가 삭아 생기는 양분은 깊은 바다의 통에서 온다 (가라앉아 쌓인 것이 바위가 되고, 솟아 산이 되고, 삭아 흙이 된다)
        deep = getattr(self, "deep", 0.0)
        rock = self.land * np.clip(1.0 - self.nutr, 0.0, None) * (max(deep, 0.0) * getattr(cfg, "uplift", 0.0005) * dt / max(float(self.land.sum()), 1.0))
        deep -= float(rock.sum())
        nutr = self.nutr - take + give + rock
        # 땅에서 씻겨 나간 양분 (죽은 풀의 몸에서 흙으로 돌아가지 못한 몫)은 얕은 바다로 고르게 들어간다
        washed = (cfg.nutr_body * leak * np.clip(-d, 0.0, None) * self.land).sum()
        sh = self.shallow.astype(float)
        nutr = nutr + sh * (washed / max(float(sh.sum()), 1.0))
        # 바닷물은 섞인다: 옆 얕은 바다 칸과 주고받는다 (준 만큼 받으니 전체 양은 그대로)
        flow = np.zeros_like(nutr)
        for s in N8:
            flow += (np.roll(nutr, s, (0, 1)) - nutr) * np.roll(sh, s, (0, 1))
        nutr = nutr + sh * (getattr(cfg, "sea_mix", 0.05) * dt / 8.0) * flow
        # 깊은 바다의 통: 죽은 해초에서 가라앉은 몫, 깊은 바다 칸에 떨어진 것 (주민이 흘린 것, 죽은 몸, 썩은 주검), 얕은 바다에서 넘친 것이 모인다
        deep += float((cfg.nutr_body * leak * np.clip(-d, 0.0, None) * sh).sum()) + float((nutr * ~self.grow).sum())
        # 겨울 뒤집힘: 위쪽 물이 식으면 가라앉으며 위아래가 섞이고, 통의 양분이 찬 얕은 바다로 올라온다
        uw, uc = getattr(cfg, "up_warm", 12.0), getattr(cfg, "up_cold", 2.0)
        rise = sh * np.clip((uw - self.temp) / (uw - uc), 0.0, 1.0) * (max(deep, 0.0) * getattr(cfg, "up_rate", 0.0005) * dt / max(float(sh.sum()), 1.0))
        nutr = nutr + rise
        deep -= float(rise.sum())
        b0 = b  # 여기까지의 식물. 아래에서 싹이 트거나 자리를 뺏겨 달라지는 몫도 양분으로 셈한다

        # 물 욕심 많은 식물은 제 발밑의 흙을 말린다
        self.soil = np.clip(self.soil - dt * cfg.plant_drink * b * th, 0.0, 1.0)

        # 땅속 씨: 자라는 동안 쌓이고, 천천히 사라지고, 식물이 죽은 자리에 살 만해지면 다시 난다
        seed = self.seed + dt * cfg.seed_make * g[..., 3] * r * b
        seed = np.clip(seed * (1.0 - cfg.seed_rot * dt), 0.0, 1.0)
        sprout = (b <= 0) & (seed > 0.02) & (self.vigor(g) > 0.1)
        b = np.where(sprout, 0.03, b)
        seed = np.where(sprout, seed - 0.02, seed)
        self.sprouted = int(sprout.sum())

        # 씨: 칸마다 이웃 하나(가끔은 먼 곳)에서 씨가 올 수 있다. 씨는 어미와 조금 다르다.
        far = rng.random((H, W)) < cfg.seed_far
        reach = np.where(far, int(6 * self.scale), 1)
        dy = rng.integers(-1, 2, (H, W)) * reach
        dx = rng.integers(-1, 2, (H, W)) * reach
        sy = (np.arange(H)[:, None] + dy) % H
        sx = (np.arange(W)[None, :] + dx) % W
        src_b = b[sy, sx]
        cand = g[sy, sx] + rng.standard_normal((H, W, 11)) * (cfg.mut_temp, cfg.mut_width, cfg.mut_thirst, cfg.mut_dorm, cfg.mut_aqua, cfg.mut_tox, cfg.mut_toxkind, cfg.mut_scent, cfg.mut_scent, cfg.mut_scent, cfg.mut_color)
        cand = np.clip(cand, (-15.0, 3.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0), (42.0, 22.0, 1.0, 1.0, 1.0, 1.0, 2.999, 1.0, 1.0, 1.0, 1.0))
        r_c = self.vigor(cand)
        arrive = self.grow & (src_b > 0) & ((dy != 0) | (dx != 0)) & (rng.random((H, W)) < cfg.seed_rate * dt * src_b) & (r_c > 0.02)
        empty = (b <= 0) & (self.root <= 0.02)  # 뿌리가 살아 있는 자리는 빈 땅이 아니다
        better = rng.random((H, W)) < cfg.invade * np.clip(r_c - r, 0.0, 1.0)
        win = arrive & (empty | better)
        self.gene = np.where(win[..., None], cand, g)
        self.plant = np.where(win, np.where(empty, 0.03, np.maximum(0.03, 0.5 * b)), b)
        self.seed = np.where(win, 0.0, seed)  # 주인이 바뀌면 옛 씨는 없어진다
        self.root = np.where(win, 0.0, self.root)  # 옛 뿌리도
        # 싹이 튼 몸은 흙에서 가져오고, 자리를 뺏겨 줄어든 몸은 죽은 풀과 같이 흙으로 돌아가거나 씻겨 나간다 (전에는 그냥 생기고 사라졌다)
        d2 = self.plant - b0
        lost = cfg.nutr_body * leak * np.clip(-d2, 0.0, None)
        nutr = nutr - cfg.nutr_body * np.clip(d2, 0.0, None) + cfg.nutr_body * (1.0 - leak) * np.clip(-d2, 0.0, None) + sh * (float((lost * self.land).sum()) / max(float(sh.sum()), 1.0))
        # 셈을 맞춘다: 넘친 것 (1 초과)과 깊은 바다 칸에 떨어진 것은 통으로, 모자라서 0 아래로 내려간 것은 통에서 메운다. 양분의 합은 그대로다
        deep += float((lost * sh).sum()) + float((nutr * ~self.grow).sum())
        nutr = nutr * self.grow
        deep += float(np.clip(nutr - 1.0, 0.0, None).sum()) - float(np.clip(-nutr, 0.0, None).sum())
        self.deep = deep
        self.nutr = np.clip(nutr, 0.0, 1.0)

    def summary(self) -> dict:
        land = self.land
        n = land.sum()
        return {
            "t": self.t,
            "year": self.t / self.cfg.year,
            "season": round(self.season(), 2),
            "land_frac": float(n / land.size),
            "temp_land_mean": float(self.temp[land].mean()),
            "frozen_land": float((self.temp[land] < 0).mean()),
            "snow_land": float((self.snow[land] > 0.05).mean()),
            "lake_land": float((self.water[land] > 0.5).mean()),
            "wet_land": float((self.water[land] > 0.02).mean()),
            "soil_mean": float(self.soil[land].mean()),
            "nutr_mean": float(self.nutr[land].mean()),
            "grass_mean": float(self.grass[land].mean()),
            "green_land": float((self.grass[land] > 0.3).mean()),
            "plant_land": float((self.plant[land] > 0).mean()),
            "seed_land": float(((self.plant[land] <= 0) & (self.seed[land] > 0.02)).mean()),
            **self._gene_stats(),
            "water_total": float(self.water.sum()),
        }

    def _gene_stats(self) -> dict:
        have = self.plant > 0.05
        if not have.any():
            return {}
        g = self.gene[have]
        out = {}
        for i, name in enumerate(("temp", "width", "thirst", "dorm")):
            out[f"gene_{name}_mean"] = float(g[:, i].mean())
            out[f"gene_{name}_p05"] = float(np.quantile(g[:, i], 0.05))
            out[f"gene_{name}_p95"] = float(np.quantile(g[:, i], 0.95))
        return out
