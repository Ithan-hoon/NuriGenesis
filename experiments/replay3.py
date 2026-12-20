"""실험 세계(experiments/predation3.py)용 재생 파일 기록. 형식 v3.

코어의 v2(nuri/replay.py)에 덩치·식성·시체·계절을 더한 것. 뷰어(unity/NuriViewer.cs)는 v2와 v3을 모두 읽는다.

형식 (전부 little-endian)
  헤더 (28바이트): v2와 같고 version = 3
  프레임 (반복)
    int32    step
    int32    n
    uint16   x[n], uint16 y[n]
    uint8    energy[n]        0~255 (그 주민의 에너지 상한 기준)
    int32    gen[n]
    int32    id[n]
    uint8    action[n]        0~7 이동, 8 발밑의 것을 입에 넣기, 9 쉬기, 10 번식,
                              11~18 옆 칸(북부터 시계 방향)의 것을 입에 넣기, 255 방금 태어남
    uint8    size[n]          덩치 x 64 (255에서 자름)
    uint8    diet[n]          식성 x 255 (0 초식 ~ 255 육식)
    uint8    grass[h*w]       0~255 (grass_max 기준)
    uint8    corpse[h*w]      0~255 (시체 에너지 20 이상이면 255)
    uint8    winter           겨울이면 1
"""
from __future__ import annotations

import struct
from pathlib import Path

import numpy as np

from nuri.replay import HEADER, MAGIC

VERSION = 3
CORPSE_FULL = 20.0


class Recorder3:
    def __init__(self, path: str | Path, world, record_every: int = 1):
        self.record_every = record_every
        self.f = Path(path).open("wb")
        cfg = world.cfg
        self.f.write(HEADER.pack(MAGIC, VERSION, cfg.width, cfg.height, record_every, cfg.grass_max, cfg.max_energy))
        self.write(world)

    def maybe_write(self, world) -> None:
        if world.step_count % self.record_every == 0:
            self.write(world)

    def write(self, world) -> None:
        cfg = world.cfg
        size = world.size.astype(np.float64)
        u8 = lambda a: np.clip(a, 0, 255).astype(np.uint8).tobytes()  # noqa: E731
        f = self.f
        f.write(struct.pack("<ii", world.step_count, world.n))
        f.write(world.x.astype("<u2").tobytes())
        f.write(world.y.astype("<u2").tobytes())
        f.write(u8(world.energy / (cfg.max_energy * size) * 255.0))
        f.write(world.gen.astype("<i4").tobytes())
        f.write(world.ids.astype("<i4").tobytes())
        f.write(world.last_action.astype(np.uint8).tobytes())
        f.write(u8(size * 64.0))
        f.write(u8(world.diet.astype(np.float64) * 255.0))
        f.write(u8(world.grass / cfg.grass_max * 255.0))
        f.write(u8(world.corpse / CORPSE_FULL * 255.0))
        f.write(struct.pack("<B", 1 if world.is_winter() else 0))
        f.flush()

    def close(self) -> None:
        self.f.close()
