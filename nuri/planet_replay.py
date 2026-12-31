"""세계의 기록 파일 (.nurw). Unity의 WorldViewer.cs가 읽는다.

형식 v18 (모두 리틀 엔디언):
  머리: "NURW", 버전, 너비, 높이, 그림 간격(스텝), 한 해의 스텝 수, 하루의 스텝 수 (v18부터), 한밤의 밝기 (v18부터, 1000을 1로)   (4바이트 + int32 7개. v17까지는 5개)
  고정: 지형 그림 1장
  프레임 반복:
    스텝 (int32), 계절 (float32, 북반구 기준 -1~1), 이 프레임의 나머지 길이 (int32, 바이트), 깃발 (int32, 1 = 그림 있음)
    [그림이 있으면] 그림 3장: 모습, 기온, 식물 종류
    주민 수 (int32), 주민마다 20바이트 (v3은 앞의 16바이트만):
      id (int32), x (uint16), y (uint16, 위가 0), 몸 크기 (float32), 직전 행동 (uint8, 255 = 방금 태어남),
      에너지 (uint8, 통에 찬 정도 0~255), 세대 (uint16, 65535에서 멈춤),
      물기 (uint8, 0~255), 헤엄 능력 (uint8, 0~255), 물속 (uint8: 0 = 땅, 1 = 걸어서 건너는 중, 2 = 헤엄치는 중), 속도 유전자 (uint8, 3을 255로. 0이면 없음)
  그림 1장 = 압축한 길이 (int32) + 압축한 바이트 (머리 없는 deflate). 풀면 너비×높이×3 바이트 (RGB).
그림은 Unity가 그대로 읽도록 아래 줄부터 적는다 (남쪽이 먼저). 주민의 y는 위가 0이다.
주민 프레임은 그림보다 훨씬 자주 남긴다 (움직임을 보려고). 뷰어는 가장 가까운 앞쪽 그림을 쓴다.
v2 (주민 없음, 프레임마다 그림, 깃발 없음)도 뷰어가 읽는다.
"""

from __future__ import annotations

import os
import struct
import zlib
from pathlib import Path

import numpy as np

from nuri import life as life_mod
from nuri import picture as pic

MAGIC = b"NURW"
VERSION = 23  # v23: 머리말 끝에 주민을 올린 턴 (세계의 턴으로. 주민이 없는 기록은 -1). 뷰어가 누리력 (주민을 올린 때부터 센 해)을 여기서 센다


def _bytes(img) -> bytes:
    c = zlib.compressobj(6, zlib.DEFLATED, -15)
    data = c.compress(pic.to_u8(img)[::-1].tobytes()) + c.flush()
    return struct.pack("<i", len(data)) + data


CREATURE = np.dtype([("id", "<i4"), ("x", "<u2"), ("y", "<u2"), ("body", "<f4"), ("action", "u1"), ("energy", "u1"), ("gen", "<u2"), ("wet", "u1"), ("swim", "u1"), ("water", "u1"), ("speed", "u1"), ("face", "u1"), ("fov", "u1"), ("nose", "u1"), ("scent", "u1"), ("meat", "u1"), ("fur", "u1"), ("feel", "i1"), ("diet", "u1"), ("tox", "u1", (3,)), ("tol", "u1", (3,)), ("memo", "u1"), ("hid", "u1"), ("night", "u1"), ("absorb", "u1"), ("grown", "u1"), ("weak", "u1"), ("hold", "u1"), ("hold_kind", "u1"), ("swallow", "u1"), ("mind", "u1", (life_mod.N_MIND,))])
# v22: 행동 9개 (8 = 뱉기). 주민마다 입에 든 양(uint8, 255 = 한 입 가득), 입에 든 것의 종류(0 없음, 1 풀, 2 산 주민의 살, 3 주검), 이번 턴에 삼킴을 골랐나(0/1)가 더해짐 (주민 머리 43바이트).
#      mind = 본 것 229 + 가운데 층 32 + 확률 9 = 270바이트 (뇌의 230번째 입력인 '입에 든 것'은 mind에 넣지 않고 머리에 적는다).
# v21: 주민마다 자란 정도(uint8, 255 = 다 자란 크기)와 낳은 뒤 약해진 정도(uint8, 255 = 방금 낳음)가 더해짐 (주민 머리 40바이트). 머리 끝에 낳을 수 있는 크기의 선(1000을 곱한 정수)이 더해짐.
# v20: 주민마다 흡수(uint8, 0 = 먹어서만 사는 몸, 255 = 빨아들여 사는 몸)가 더해짐 (주민 머리 38바이트).
# v19: 주민마다 눈(uint8, 0 = 낮눈, 255 = 밤눈)이 더해짐 (주민 머리 37바이트). 군락(한 입이 한 칸의 5%)과 뿌리는 기록 형식을 바꾸지 않는다.
# v18: 밤낮. 머리에 하루의 스텝 수와 한밤의 밝기가 더해짐. 주민과 프레임은 v17과 같다. 눈으로 본 것(식물·주민·높낮이·물·색·주검)은 밤에 흐려진 값이 적힌다.
# v17: 행동 8개 (7 = 킁킁). mind의 확률이 8개: 본 것 229 + 가운데 층 32 + 확률 8 = 269바이트. 발밑 식물의 냄새(144~146)와 발밑 주검의 썩은 정도(140)는 지난 턴에 킁킁을 했을 때만 들어온다.
# v16: 본 것 229개: v15의 180개 뒤에 눈에 보이는 주검 25개, 8방향 × 식물의 냄새 셋 24개 (종류 0의 8방향, 종류 1, 종류 2 순). 주민 머리는 v15와 같다.
# v15: 주민마다 쓸 수 있는 가운데 층의 칸 수(uint8, 1~32)가 더해짐 (주민 머리 36바이트). mind의 가운데 층이 32개: 본 것 180 + 가운데 층 32 + 확률 7 = 219바이트.
# v14: 주민마다 쓸 수 있는 메모 칸의 수(uint8, 0~8)가 더해짐 (주민 머리 35바이트). 본 것 180개: v13의 172개 뒤에 메모 칸에서 읽은 것 8개.
# v13: 본 것 172개: v12의 147개 뒤에 눈에 보이는 식물의 색 25개 (-1 = 누런빛, +1 = 푸른빛). 그림의 풀 색도 색 유전자대로 칠한다.
# v12: 본 것 147개: v11의 144개 뒤에 발밑 식물의 냄새 3개 (독의 종류마다 하나. 독이 내는 냄새 + 식물이 타고난 냄새). 주민 머리는 v11과 같다.
# v11: 주민마다 식성(uint8, 0 = 풀만, 255 = 고기만), 몸에 든 독의 진하기 3개(uint8, 1을 255로: 살을 깎는 독, 굼뜨게 하는 독, 말리는 독), 독 내성 3개(uint8)가 더해짐 (주민 머리 34바이트).
#      본 것 144개: v10의 131개 뒤에 썩는 냄새 8방향, 발밑 주검의 양, 발밑 주검이 썩은 정도, 몸에 든 독 3개. 주검은 그림에 그려진다.
# v10: 주민마다 털의 두께(uint8, 2를 255로)와 춥다/덥다(int8, -127 = 띠보다 10도 넘게 춥다, +127 = 10도 넘게 덥다)가 더해짐 (주민 머리 27바이트). 본 것 131개 (맨 끝 = 춥다/덥다).
# v9: 주민마다 후각 지수(uint8, 3을 255로), 냄새의 세기(uint8, 3을 255로), 살 냄새(uint8, 0~255)가 더해짐 (주민 머리 25바이트).
#     mind의 본 것이 130개: v8의 106개 뒤에 코 24개 (향한 쪽 기준 8방향 × 냄새의 세기, 낯선 냄새, 살 냄새). 130 + 16 + 7 = 153바이트.
# v8: 주민마다 향한 쪽(uint8, 0 = 북, 시계 방향 8방향)과 시야각(uint8, 360도를 255로)이 더해짐. 행동 7개(앞으로, 왼쪽·오른쪽으로 돌기, 입에 넣기, 쉬기, 번식, 물기).
#     mind = 본 것 106개(눈 25자리 × 식물·다른 주민·높낮이·물, 발밑 식물·물, 자기 에너지·몸 크기·물기·살집) + 가운데 층 16 + 확률 7 = 129바이트.
# v7: 행동이 12개(물기)라 mind가 131바이트. 물속 칸의 4의 자리 = 지난 턴에 물렸다.
# mind (v5: 129바이트, 본 것 102개 / v6: 130바이트, 본 것 103개 = 살집이 더해짐): 본 것(int8, ±127 = ±1. 다른 주민과 자기 몸 크기는 2를 127로) + 가운데 층 16개(int8) + 행동별 확률 11개(uint8)


class PlanetRecorder:
    """every 스텝마다 그림을, life가 있으면 life_every 스텝마다 주민을 남긴다."""

    def __init__(self, path: str | Path, planet, every: int, start: int = 0, life=None, life_every: int = 2, append: bool = False, first: bool = True, offset: int | None = None, life_start: int = -1):
        self.every, self.start, self.life, self.life_every = every, start, life, life_every
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        if append:  # 멈춰 둔 실행을 이을 때: 있던 기록의 뒤에 붙인다 (머리는 다시 쓰지 않는다)
            self.f = open(path, "r+b")
            if offset is not None:
                self.f.truncate(offset)  # 저장한 뒤에 더 적힌 것 (꺼지기 직전의 것)은 버린다. 이으면서 다시 적는다
            self.f.seek(0, 2)
            self.first = first
            return
        self.f = open(path, "wb")
        cfg = planet.cfg
        self.f.write(MAGIC + struct.pack("<iiiiiii", VERSION, cfg.width, cfg.height, every, cfg.year, getattr(cfg, "day", 0), int(round(1000 * getattr(cfg, "night_light", 1.0)))))
        self.f.write(struct.pack("<i", int(round(1000 * getattr(getattr(life, "cfg", None), "repro_grown", 0.0)))))  # v21
        self.f.write(struct.pack("<i", int(life_start)))  # v23
        self.f.write(_bytes(pic.terrain(planet)))
        self.first = True

    def _creatures(self) -> bytes:
        life = self.life
        if life is None or life.n == 0:
            return struct.pack("<i", 0)
        rec = np.zeros(life.n, dtype=CREATURE)
        body = life.body()
        rec["id"], rec["x"], rec["y"], rec["body"] = life.ids, life.x, life.y, body
        rec["action"] = life.last_action
        rec["mind"] = life.last_mind
        rec["energy"] = np.clip(255.0 * life.energy / (life.cfg.max_energy * np.maximum(body, 1e-6)), 0, 255)
        rec["gen"] = np.minimum(life.gen, 65535)
        rec["wet"] = np.clip(255.0 * life.wet, 0, 255)
        rec["speed"] = np.clip(255.0 * life.genome[:, life_mod.G_SPEED] / 3.0, 1, 255)
        rec["face"] = life.face
        rec["hid"] = np.floor(life.genome[:, life_mod.G_HID])
        rec["night"] = np.clip(255.0 * life.genome[:, life_mod.G_NIGHT], 0, 255)
        rec["absorb"] = np.clip(255.0 * life.genome[:, life_mod.G_ABSORB], 0, 255)
        rec["grown"] = np.clip(255.0 * life.hp / (life_mod.FLESH * life.genome[:, life_mod.G_SIZE]), 0, 255)
        rec["weak"] = np.ceil(np.clip(255.0 * life.weak, 0, 255))
        rec["hold"] = np.ceil(np.clip(255.0 * np.abs(life.mouth_feel(body)), 0, 255))
        rec["hold_kind"] = life.hold_kind
        rec["swallow"] = life.swallow
        rec["memo"] = np.floor(life.genome[:, life_mod.G_MEMO])
        rec["diet"] = np.clip(255.0 * life.genome[:, life_mod.G_DIET], 0, 255)
        rec["tox"] = np.clip(255.0 * life.tox / np.maximum(body, 1e-9)[:, None], 0, 255)
        rec["tol"] = np.clip(255.0 * life.genome[:, life_mod.G_TOL : life_mod.G_TOL + 3], 0, 255)
        cold, heat = life.feel(body)
        rec["fur"] = np.clip(255.0 * life.genome[:, life_mod.G_FUR] / 2.0, 0, 255)
        rec["feel"] = np.round(np.clip(heat - cold, -1.0, 1.0) * 127)
        rec["nose"] = np.clip(255.0 * life.genome[:, life_mod.G_NOSE] / 3.0, 0, 255)
        rec["scent"] = np.clip(255.0 * life.genome[:, life_mod.G_SCENT] * life.reek / 3.0, 0, 255)  # 지금 나는 세기 (유전자 × 몸에 밴 정도)
        rec["meat"] = np.clip(255.0 * life.meat_smell(body), 0, 255)
        rec["fov"] = np.clip(255.0 * life.genome[:, life_mod.G_FOV] / 360.0, 0, 255)
        rec["swim"] = np.clip(255.0 * life.genome[:, life_mod.G_SWIM], 0, 255)
        here = life.depth()[life.y, life.x]
        rec["water"] = np.where(here > life.cfg.wade_depth * body ** (1.0 / 3.0), 2, np.where(here > 0.05, 1, 0)) + 4 * life.bitten
        return struct.pack("<i", life.n) + rec.tobytes()

    def maybe_write(self, planet) -> None:
        if planet.t < self.start:
            return
        images = self.first or planet.t % self.every == 0
        if not images and (self.life is None or planet.t % self.life_every != 0):
            return
        self.first = False
        body = b""
        if images:
            if getattr(self, "painter", None) is not None:  # 그래픽카드로 그린다 (nuri/picture_gpu.py, 그림은 같다)
                body = b"".join(_bytes(im) for im in self.painter.frames(planet))
            else:
                body = _bytes(pic.view(planet)) + _bytes(pic.heat(planet)) + _bytes(pic.kinds(planet))
        body += self._creatures()
        self.f.write(struct.pack("<ifii", planet.t, planet.season(), len(body), 1 if images else 0) + body)
        if images:
            self.f.flush()

    def close(self) -> None:
        self.f.close()

    def state(self) -> dict:
        """여기까지 적은 자리 (멈췄다 이을 때 쓴다)."""
        self.f.flush()
        os.fsync(self.f.fileno())
        return {"start": self.start, "first": self.first, "offset": self.f.tell()}


class PieceRecorder:
    """기록을 조각 파일로 나눠 쌓는다 (끝없이 도는 본편용). 조각 하나는 piece_steps 스텝 (반 해)이고, 혼자서도 열리는 .nurw 파일이다.

    pieces/y000100.5.nurw   이름의 숫자는 그 조각이 시작하는 해 (주민을 올린 뒤). 이름으로 차례를 세우니 바꾸지 않는다.
    samples/100year/...     sample_every 해마다 sample_years 해치는 여기로 옮겨 두고 지우지 않는다 (표본).
    pieces/ 가 recent_gb 를 넘으면 오래된 조각부터 지운다.
    """

    def __init__(self, folder, planet, every: int, life, piece_steps: int, recent_gb: float = 300.0, sample_every: int = 100, sample_years: int = 1, resume: dict | None = None, life_start: int = -1):
        self.every, self.life, self.piece_steps, self.year = every, life, piece_steps, planet.cfg.year
        self.life_start = int(life_start)
        self.recent, self.sample_every, self.sample_years = int(recent_gb * 1e9), int(sample_every), int(sample_years)  # 폴더 이름에 쓰이니 정수로
        self.pieces, self.samples = Path(folder) / "pieces", Path(folder) / "samples"
        self.pieces.mkdir(parents=True, exist_ok=True)
        self.rec, self.index, self.painter = None, -1, None
        self.lapse = Path(folder) / "timelapse.nurw"  # 조각마다 맨 앞 장면 하나를 여기에 붙여 둔다 (반 해에 한 장. 조각이 지워져도 남는다)
        if not resume:
            self.lapse.unlink(missing_ok=True)
        elif resume.get("lapse") is not None and self.lapse.exists():
            with open(self.lapse, "r+b") as f:
                f.truncate(resume["lapse"])  # 저장한 뒤에 붙은 장면은 버린다. 이으면서 다시 붙는다
        last = resume["piece"] if resume else -1
        for f in list(self.pieces.glob("y*.nurw")) + list(self.samples.glob("*/y*.nurw")):
            if self._index(f) > last:
                f.unlink()  # 저장한 뒤에 생긴 조각 (꺼지기 직전의 것)은 버린다. 이으면서 다시 적는다
        if resume:
            self.index = last
            if resume["offset"] is not None:  # 조각의 한가운데에서 멈췄다: 그 조각의 뒤에 붙인다
                self.rec = PlanetRecorder(self.pieces / self._name(last), planet, every=every, life=life, append=True, first=resume["first"], offset=resume["offset"])

    def _name(self, k: int) -> str:
        return f"y{k * self.piece_steps / self.year:08.1f}.nurw"

    def _index(self, f: Path) -> int:
        return round(float(f.stem[1:]) * self.year / self.piece_steps)

    def maybe_write(self, planet, step: int) -> None:
        k = (step - 1) // self.piece_steps
        if self.rec is None or k != self.index:
            self.end_piece()
            self.index = k
            self.rec = PlanetRecorder(self.pieces / self._name(k), planet, every=self.every, life=self.life, life_start=self.life_start)
            self.rec.painter = self.painter
            head = self.rec.f.tell()
            self.rec.maybe_write(planet)  # 새 조각의 첫 장면 (그림이 든 장면이다)
            self.rec.f.flush()
            with open(self.pieces / self._name(k), "rb") as f:
                got = f.read()
            new = not self.lapse.exists() or self.lapse.stat().st_size == 0
            with open(self.lapse, "ab") as f:
                f.write(got if new else got[head:])  # 처음에는 머리 (지형)까지, 그 뒤로는 장면만
            return
        self.rec.painter = self.painter
        self.rec.maybe_write(planet)

    def end_piece(self) -> None:
        """지금 조각을 닫고 제자리에 둔다: 표본이면 samples/ 로, 아니면 pieces/ 에 두고 넘치면 오래된 것부터 지운다."""
        if self.rec is None:
            return
        self.rec.close()
        self.rec = None
        files = sorted(self.pieces.glob("y*.nurw"))
        rest = []
        for f in files:  # 표본은 samples/ 로 옮긴다. 다른 프로그램이 잡고 있어 못 옮기면 두었다가 다음에 다시 해 본다
            y = self._index(f) * self.piece_steps // self.year  # 이 조각이 든 해
            if self.sample_every > 0 and y % self.sample_every < self.sample_years:
                to = self.samples / f"{y - y % self.sample_every}year"
                to.mkdir(parents=True, exist_ok=True)
                try:
                    os.replace(f, to / f.name)
                except OSError:
                    pass
            else:
                rest.append(f)
        total = sum(f.stat().st_size for f in rest)
        while total > self.recent and len(rest) > 1:  # 표본은 여기서 지우지 않는다
            size = rest[0].stat().st_size
            try:
                rest[0].unlink()
            except OSError:
                break  # 잡혀 있어 못 지우면 다음 차례에
            total -= size
            rest.pop(0)

    def state(self) -> dict:
        if self.rec is None:
            return {"piece": self.index, "offset": None, "first": True, "lapse": self._lapse_size()}
        got = self.rec.state()
        return {"piece": self.index, "offset": got["offset"], "first": got["first"], "lapse": self._lapse_size()}

    def _lapse_size(self) -> int:
        return self.lapse.stat().st_size if self.lapse.exists() else 0

    def close(self) -> None:
        """조각의 한가운데에서 멈출 때: 닫기만 한다 (이으면 그 뒤에 붙는다)."""
        if self.rec is not None:
            self.rec.close()
