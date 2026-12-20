"""재생 파일(.nuri) 기록.

뷰어(Unity)가 읽는 파일. 압축하지 않고 프레임을 이어 붙이므로,
시뮬레이션이 도는 중에도 뷰어가 뒤따라 읽을 수 있다.

형식 (전부 little-endian)
  헤더 (28바이트)
    char[4]  "NURI"
    int32    version (=2)
    int32    width
    int32    height
    int32    record_every
    float32  grass_max
    float32  max_energy
  프레임 (반복)
    int32    step
    int32    n                주민 수
    uint16   x[n]
    uint16   y[n]
    uint8    energy[n]        0~255 (max_energy 기준)
    int32    gen[n]           세대
    int32    id[n]            주민 고유 번호 (프레임 사이에 같은 주민을 잇는 데 씀)
    uint8    action[n]        직전 스텝에 한 행동. 0~7 이동(북부터 시계 방향), 8 입에 넣기,
                              9 쉬기, 10 번식, 255 방금 태어남
    uint8    grass[h*w]       0~255 (grass_max 기준), 행 우선
"""
from __future__ import annotations

import struct
from pathlib import Path

import numpy as np

MAGIC = b"NURI"
VERSION = 2
HEADER = struct.Struct("<4siiiiff")


class Recorder:
    def __init__(self, path: str | Path, world, record_every: int, append: bool = False):
        self.record_every = record_every
        path = Path(path)
        append = append and path.exists() and path.stat().st_size >= HEADER.size
        self.f = path.open("ab" if append else "wb")
        if not append:
            cfg = world.cfg
            self.f.write(
                HEADER.pack(MAGIC, VERSION, cfg.width, cfg.height, record_every, cfg.grass_max, cfg.max_energy)
            )
            self.write(world)  # 태초 상태 (step 0)

    def maybe_write(self, world) -> None:
        if world.step_count % self.record_every == 0:
            self.write(world)

    def write(self, world) -> None:
        cfg = world.cfg
        e = np.clip(world.energy / cfg.max_energy * 255.0, 0, 255).astype(np.uint8)
        g = np.clip(world.grass / cfg.grass_max * 255.0, 0, 255).astype(np.uint8)
        self.f.write(struct.pack("<ii", world.step_count, world.n))
        self.f.write(world.x.astype("<u2").tobytes())
        self.f.write(world.y.astype("<u2").tobytes())
        self.f.write(e.tobytes())
        self.f.write(world.gen.astype("<i4").tobytes())
        self.f.write(world.ids.astype("<i4").tobytes())
        self.f.write(world.last_action.astype(np.uint8).tobytes())
        self.f.write(g.tobytes())
        self.f.flush()

    def close(self) -> None:
        self.f.close()


def read_frames(path: str | Path):
    """검증용 읽기. (header dict, [frame dict, ...])를 돌려준다."""
    data = Path(path).read_bytes()
    magic, version, w, h, every, grass_max, max_energy = HEADER.unpack_from(data, 0)
    assert magic == MAGIC and version == VERSION
    header = dict(width=w, height=h, record_every=every, grass_max=grass_max, max_energy=max_energy)
    frames = []
    pos = HEADER.size
    while pos + 8 <= len(data):
        step, n = struct.unpack_from("<ii", data, pos)
        size = 8 + n * 14 + w * h
        if pos + size > len(data):
            break  # 쓰는 중인 마지막 프레임
        p = pos + 8
        x = np.frombuffer(data, "<u2", n, p); p += 2 * n
        y = np.frombuffer(data, "<u2", n, p); p += 2 * n
        e = np.frombuffer(data, np.uint8, n, p); p += n
        gen = np.frombuffer(data, "<i4", n, p); p += 4 * n
        ids = np.frombuffer(data, "<i4", n, p); p += 4 * n
        act = np.frombuffer(data, np.uint8, n, p); p += n
        grass = np.frombuffer(data, np.uint8, w * h, p).reshape(h, w)
        frames.append(dict(step=step, n=n, x=x, y=y, energy=e, gen=gen, id=ids, action=act, grass=grass))
        pos += size
    return header, frames
