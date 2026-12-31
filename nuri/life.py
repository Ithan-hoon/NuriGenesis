"""새 세계(nuri/planet.py) 위의 주민. 걷기, 먹기, 번식 + 몸(살)과 성장.

어제의 주민(nuri/core.py)과 같은 뼈대다: 작은 신경망 뇌, 의미가 정해지지 않은 행동, 생애 중 학습 없음,
출생 = 복사 + 잡음. 달라진 것은 사는 곳이다.
- 땅에는 높낮이가 있다. 오르막은 힘이 더 들고, 절벽·바다·깊은 물로는 못 간다.
- 먹을 것은 식물이다. 식물은 제 유전자대로 자라고 퍼진다.
- 먹은 식물의 양분은 주민의 몸을 거쳐 흙으로 돌아간다 (조금씩 흘리고, 죽으면 그 자리에 남긴다).
- 몸: 주민에게는 살(체력)이 있고, 지금 몸 크기 = 살의 양이다. 유전자는 "다 자란 크기"와 "태어날 때의 크기 비율"을 정한다.
  작게 태어나 먹으면서 자란다. 몸이 크면 한 입도 크고 에너지 통도 크지만 살아 있는 데 드는 힘도 크다.
  에너지가 바닥나면 제 살을 태워 버티고(몸이 줄어든다), 태어날 때의 절반 밑으로 줄면 죽는다.
- 새끼의 몸은 어미의 살에서 나온다. 낳고 나면 어미는 그만큼 작아지고(약해지고), 먹어서 다시 자란다.
- 물: 주민은 주변의 물 깊이를 본다. 몸에 물기가 있어서 시간이 지나면(더우면 더 빨리) 마르고, 다 마르면 살이 깎인다.
  민물이 있는 칸에서 입을 쓰면 마신다 (바닷물은 마실 수 없다). 식물을 먹어도 물기가 조금 찬다.
  얕은 물은 걸어서 건넌다 (큰 몸일수록 깊은 데까지). 그보다 깊으면 헤엄쳐야 하고, 헤엄 능력(유전자)이 낮으면
  힘이 많이 들고 물에 빠져 살이 깎인다. 헤엄 능력은 갖고만 있어도 유지비가 든다. 바다도 깊은 물이다.
- 뼈대: 지금까지 가장 컸던 몸을 기억한다 (줄지 않는다). 몸이 뼈대의 일정 비율(60%) 밑으로 마르면 죽는다.
  새끼를 낳고 남는 몸도 그 선 위여야 한다. 굶어서 살을 태우면 만들 때 쓴 에너지의 70%만 돌아온다.
  주민은 자기가 뼈대에 비해 얼마나 말랐는지 느낀다.
- 출산 후: 한동안 약해진다 (걸음이 느려지고, 자리 다툼에서 밀리고, 유지비가 더 든다). 시간이 지나면 돌아온다.
- 창세 보충: 주민 수가 하한의 두 배를 넘으면 꺼지고 다시 켜지지 않는다.
- 물기: 무는 행동을 고르면 옆 8칸에 있는 주민 가운데 하나(무작위)를 문다. 누구든 물 수 있다. 뜯어낸 살이 곧 먹이다.
  뜯는 양은 무는 쪽의 몸에 비례한다. 물린 쪽은 살이 줄고, 뼈대의 60% 밑이 되면 죽는다. 주검은 남지 않는다.
- 앞뒤: 몸에는 향한 쪽이 있다 (8방향). 걷기는 앞으로만 가고, 돌려면 왼쪽·오른쪽으로 한 칸(45도)씩 돈다. 무는 것은 바로 앞 칸의 주민이다.
- 눈: 앞쪽 부채꼴만 본다. 부채꼴의 각도(시야각)는 유전자다. 눈이 보는 넓이는 같아서, 좁게 보면 멀리 보고 넓게 보면 가까이 본다.
  눈에는 가로 5 × 세로 5 = 25개의 자리가 있다 (가로 = 왼쪽~오른쪽, 세로 = 가까이~멀리). 부채꼴 안의 칸은 빠짐없이 어느 한 자리에 들어온다.
  자리의 값: 식물·높낮이·물은 그 자리에 들어온 칸들의 평균, 다른 주민은 몸 크기의 합. 먼 자리일수록 칸이 많이 들어와 흐릿하다.
- 냄새: 몸에서는 냄새가 난다. 세기 = 몸의 겉넓이(몸 크기의 2/3 제곱) × 냄새 유전자. 거리의 제곱으로 옅어진다.
  코는 사방을 맡지만 어느 쪽에서 얼마나 나는지만 안다 (향한 쪽을 기준으로 8방향). 맡는 값 = 그 자리에 닿은 냄새 × 후각 지수(유전자).
  세 가지가 따로 들어온다: 냄새의 세기, 그 가운데 낯선 냄새(몸 냄새 표식이 나와 다른 정도), 살 냄새(최근에 남의 살을 먹은 주민에게서 난다).
  물에 들어가면 몸에 밴 냄새가 씻긴다 (살 냄새도). 뭍으로 나오면 시간이 지나며 다시 밴다.
  좋은 코는 유지비가 든다. 타고난 것보다 냄새를 죽이는 데도 유지비가 든다.
- 추위와 더위: 몸에는 견디기 편한 기온의 띠가 있다 (폭 20도). 털(유전자)이 두꺼우면 띠가 추운 쪽으로 내려가고, 몸이 크면 열이 덜 빠져서 또 내려간다.
  띠보다 추우면 몸을 데우느라 유지비가 늘고, 더우면 물기가 빨리 마른다. 띠에서 10도 넘게 벗어나면 살이 깎인다.
  물속에서는 몸의 열이 빨리 빠져서 8도 더 춥게 느낀다 (더울 때는 시원하고, 추울 때는 더 춥다).
  주민은 지금 제 몸이 추운지 더운지만 느낀다 (입력 1개). 다른 곳의 기온은 모른다.
- 해초: 얕은 바다에는 해초가 자란다 (nuri/planet.py). 주민에게는 그냥 발밑의 식물이다. 바다는 깊어서 헤엄쳐야 닿는다.
- 식성: 유전자 하나 (0 = 풀만, 1 = 고기만). 건지는 비율은 종 모양 곡선이다: 풀은 식성 0에서, 살은 식성 1에서 가장 잘 건지고, 멀어질수록 exp(−(거리/폭)²)로 준다. 폭이 넓으면 잡식이 살 만하다.
  안 맞는 먹이는 독이 아니라 건지는 것이 없을 뿐이다.
- 주검: 죽은 몸의 살은 그 칸에 남는다. 턴마다 조금씩 썩어 흙으로 돌아간다. 발밑에 주검이 있으면 입에 넣기는 주검을 먹는다 (없으면 식물).
  신선한 주검에서는 살 냄새가, 썩은 주검에서는 썩는 냄새가 난다.
- 독: 세 가지 (살을 깎는 독, 굼뜨게 하는 독, 말리는 독). 먹으면 몸에 쌓이고 턴마다 빠진다. 해는 몸에 든 독의 진하기(독 ÷ 몸 크기)에 비례한다.
  식물의 색: 식물은 기능 없는 색 유전자를 가진다. 눈의 자리마다 그 자리에 보이는 식물의 색이 들어온다 (−1 = 누런빛, 0 = 풀빛이거나 식물이 없음, +1 = 푸른빛).
  주검은 눈에 보인다 (눈의 자리마다 그 자리에 놓인 주검의 양). 식물의 냄새도 다른 냄새처럼 멀리서 8방향으로 온다 (발밑의 것은 따로 또렷이 맡는다).
  킁킁 (코를 대고 맡기): 선 자리의 식물 냄새와 주검의 썩은 정도는 평소에는 주위 냄새에 섞여 흐릿하게만 온다. 킁킁을 하면 그 턴을 쓰고, 다음 턴에 또렷하게 들어온다.
  식물의 냄새: 독은 제 종류의 냄새를 내고, 식물은 그와 별개로 타고난 냄새 셋을 가진다. 주민은 발밑 식물의 냄새 셋(둘을 합친 것)을 맡는다.
  그래서 독이 든 식물은 냄새를 감출 수 없지만, 독 없는 식물이 독 냄새를 흉내 낼 수는 있다.
  내성(독마다 유전자 하나)이 높으면 빨리 빠진다. 내성에는 유지비가 든다. 식물은 유전자에 따라 독을 만들고, 썩은 주검에는 말리는 독이 생긴다.
- 기억 (메모 칸): 뇌는 턴마다 숫자 몇 개를 적고 (−1~1), 다음 턴에 그것을 입력으로 읽는다. 무엇을 적을지는 뇌가 정한다.
  칸은 많아야 8개. 쓸 수 있는 칸 수는 유전자이고 칸마다 유지비가 든다. 뇌의 연결은 사는 동안 바뀌지 않는다 (배우는 것은 진화뿐).
- 뇌의 크기: 가운데 층은 많아야 32칸. 쓸 수 있는 칸 수는 유전자이고 칸마다 유지비가 든다.
- 바다의 깊이: 바닷가는 얕고 멀어질수록 깊다. 바닷가 바로 앞은 걸어 들어갈 수 있고, 그 너머는 헤엄쳐야 한다.
- 걸음: 한 턴에 가는 거리(보폭) = 속도 유전자 × 몸 크기의 세제곱근 (다리 길이). 보폭이 1칸에 못 미치면 여러 턴을 걸어야 한 칸을 간다.
  한 턴에 한 칸보다 멀리는 못 간다. 빨리 걸으면 턴마다 드는 힘이 속도의 제곱으로 는다.
- 힘은 몸에서 나온다: 같은 칸을 두고 맞붙으면 몸이 큰 쪽이 차지한다. 절벽은 작은 몸이 오르기 쉽다.
아직 없는 것: 냄새, 앞뒤가 있는 몸, 물기(서로 무는 것)와 사냥, 추위와 더위, 숨과 아가미, 물살에 떠내려가기.
수치는 전부 임시값이다.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from nuri.lang import T

from nuri.core import DIAGONAL, DIRS

A_FWD, A_LEFT, A_RIGHT, A_MOUTH, A_REST, A_REPRO, A_BITE, A_SNIFF, A_SPIT = range(9)  # 앞으로, 왼쪽으로 돌기, 오른쪽으로 돌기, 입에 넣기, 쉬기, 번식, 물기, 킁킁, 뱉기
N_ACTIONS = 9
ACTION_NAMES = ["forward", "turn_left", "turn_right", "mouth", "rest", "reproduce", "bite", "sniff", "spit"]

N_RING, N_SECT = 5, 5  # 눈의 자리: 가까이~멀리 5 × 왼쪽~오른쪽 5
N_EYE = N_RING * N_SECT
EYE_R = 10  # 눈이 닿을 수 있는 가장 먼 거리 (시야각 30도일 때 9.8칸)
_oy, _ox = np.mgrid[-EYE_R : EYE_R + 1, -EYE_R : EYE_R + 1]
_near = (_ox != 0) | (_oy != 0)
EYE_OX, EYE_OY = _ox[_near], _oy[_near]  # 제 자리를 뺀 둘레의 칸
EYE_DIST = np.hypot(EYE_OX, EYE_OY)
EYE_ANG = np.arctan2(EYE_OX, -EYE_OY)  # 북쪽이 0, 시계 방향
FACE_ANG = np.arange(8) * np.pi / 4.0  # 향한 쪽의 각도 (북쪽이 0, 시계 방향)
SMELL_R = 8  # 냄새가 닿는 가장 먼 거리 (칸)
_sy, _sx = np.mgrid[-SMELL_R : SMELL_R + 1, -SMELL_R : SMELL_R + 1]
_sn = ((_sx != 0) | (_sy != 0)) & (np.hypot(_sx, _sy) <= SMELL_R)
SMELL_OX, SMELL_OY = _sx[_sn], _sy[_sn]
SMELL_D2 = (SMELL_OX**2 + SMELL_OY**2).astype(np.float64)
SMELL_DIR = np.rint(np.arctan2(SMELL_OX, -SMELL_OY) / (np.pi / 4.0)).astype(np.int64) % 8  # 그 칸이 있는 쪽 (0 = 북, 시계 방향)
N_SMELL = 3 * 8  # 8방향 × (냄새의 세기, 낯선 냄새, 살 냄새)
N_MARK = 4  # 몸 냄새 표식의 숫자 개수
N_TOX = 3  # 독의 종류: 0 = 살을 깎는 독, 1 = 굼뜨게 하는 독, 2 = 말리는 독
N_IN = 4 * N_EYE + 2 + 4 + N_SMELL + 1 + 8 + 2 + N_TOX + 3 + N_EYE + 8 + N_EYE + 3 * 8 + 1  # (맨 끝 1개 = 입에 든 것: 살이면 +, 풀이면 -, 크기는 한 입에 대한 비율) (그 뒤 25개 = 눈에 보이는 주검, 맨 끝 24개 = 8방향 × 식물의 냄새 셋) # (맨 끝 8개 = 메모 칸에서 읽은 것) # (그 뒤 3개 = 발밑 식물의 냄새, 맨 끝 25개 = 눈에 보이는 식물의 색) (그 뒤: 썩는 냄새 8방향, 발밑 주검의 양과 썩은 정도, 몸에 든 독 3) # (맨 끝 1개 = 춥다/덥다) 눈(식물, 다른 주민의 몸 크기, 높낮이, 물 깊이) + 발밑(식물, 물) + 자기 에너지·몸 크기·물기·살집 + 코
N_HID = 32  # 가운데 층의 최대 칸 수 (쓸 수 있는 칸 수는 유전자)
N_MEMO = 8  # 메모 칸의 최대 개수
N_OUT = N_ACTIONS + N_MEMO + 1  # 뇌가 내놓는 것: 행동마다의 점수 + 메모 칸에 적을 것 + 삼킴 (0보다 크면 입에 든 것을 삼킨다)
N_BRAIN = N_IN * N_HID + N_HID + N_HID * N_OUT + N_OUT
G_SIZE = N_BRAIN  # 다 자란 크기 (1 = 기준)
G_BABY = N_BRAIN + 1  # 태어날 때의 크기 (다 자란 크기에 대한 비율)
G_SWIM = N_BRAIN + 2  # 헤엄 능력 (0~1)
G_SPEED = N_BRAIN + 3  # 걷는 빠르기 (1 = 기준)
G_FOV = N_BRAIN + 4  # 시야각 (도)
G_NOSE = N_BRAIN + 5  # 후각 지수 (1 = 기준)
G_SCENT = N_BRAIN + 6  # 냄새의 세기 (1 = 타고난 그대로)
G_MARK = N_BRAIN + 7  # 몸 냄새 표식 (기능 없는 숫자 N_MARK개)
G_FUR = N_BRAIN + 7 + N_MARK  # 털의 두께 (0 = 맨몸)
G_DIET = N_BRAIN + 8 + N_MARK  # 식성 (0 = 풀만, 1 = 고기만)
G_TOL = N_BRAIN + 9 + N_MARK  # 독 내성 (독마다 하나, 0~1)
G_MEMO = N_BRAIN + 9 + N_MARK + N_TOX  # 쓸 수 있는 메모 칸의 수 (0~8, 소수점 아래는 버린다)
G_HID = N_BRAIN + 10 + N_MARK + N_TOX  # 쓸 수 있는 가운데 층의 칸 수 (1~32, 소수점 아래는 버린다)
G_NIGHT = N_BRAIN + 11 + N_MARK + N_TOX  # 눈: 0 = 낮눈 (낮에 잘 보고 밤에 못 본다), 1 = 밤눈 (그 반대). 둘 다 잘 볼 수는 없다
G_ABSORB = N_BRAIN + 12 + N_MARK + N_TOX  # 흡수: 0 = 먹어서만 사는 몸 (동물), 1 = 햇빛과 흙에서 빨아들여 사는 몸 (식물, 걷지 못한다)
N_PARAMS = N_BRAIN + 13 + N_MARK + N_TOX
# 몸의 유전자: (이름, 자리, 개수, 낮은 끝, 높은 끝). 설정의 first_이름 (처음 값), spread_이름 (처음 값이 흩어진 너비), evolve_이름 (진화하는가)이 여기에 딸린다.
# 시야각의 낮은 끝은 설정 (fov_min)을 쓴다.
GENES = (
    ("size", G_SIZE, 1, 0.01, 100.0),
    ("baby", G_BABY, 1, 0.05, 0.9),
    ("swim", G_SWIM, 1, 0.0, 1.0),
    ("speed", G_SPEED, 1, 0.2, 3.0),
    ("fov", G_FOV, 1, None, 360.0),
    ("nose", G_NOSE, 1, 0.01, 3.0),
    ("scent", G_SCENT, 1, 0.05, 3.0),
    ("fur", G_FUR, 1, 0.0, 2.0),
    ("diet", G_DIET, 1, 0.0, 1.0),
    ("tol", G_TOL, N_TOX, 0.0, 1.0),
    ("memo", G_MEMO, 1, 0.0, float(N_MEMO)),
    ("hid", G_HID, 1, 1.0, float(N_HID)),
    ("night", G_NIGHT, 1, 0.0, 1.0),
    ("absorb", G_ABSORB, 1, 0.0, 1.0),
)
GONE_IS_ZERO = ("swim", "fur", "night", "absorb", "tol", "memo", "scent")  # 없애면 값이 0이 되는 유전자 (식성은 따로: 무엇이든 온전히 소화한다)
N_VIEW = N_IN - 1  # 뷰어에 보내는 입력의 수 (입에 든 것은 주민 머리에 따로 적는다)
N_MIND = N_VIEW + N_HID + N_ACTIONS  # 뷰어에 보여 줄 것: 본 것, 가운데 층, 행동별 확률
MIND_SCALE = np.ones(N_IN)
MIND_SCALE[N_EYE : 2 * N_EYE] = 2.0  # 다른 주민의 몸 크기
MIND_SCALE[4 * N_EYE + 3] = 2.0  # 자기 몸 크기
FLESH = 30.0  # 크기 1인 몸의 살


@dataclass
class LifeConfig:
    seed: int = 0
    init_pop: int = 300
    min_pop: int = 300  # 창세 보충: 이보다 줄면 무작위 뇌를 가진 주민을 채운다 (0이면 끔)

    bite: float = 0.05  # 한 입에 뜯는 식물의 양 (칸의 식물은 0~1). 군락: 스무 입이면 한 칸이 바닥난다 (2026-12-25 전에는 0.25)
    plant_energy: float = 300.0  # 식물 1이 주는 에너지. 한 입의 값은 전과 같다 (전에는 60, 한 입 0.25)
    ripe_curve: float = 1.0  # 덜 자란 풀이 싱거운 정도: 한 입의 값 ∝ (칸의 풀이 찬 정도)^이 값. 0이면 자란 정도와 상관없다
    init_energy: float = 30.0
    max_energy: float = 100.0
    cost_base: float = 0.2
    cost_move: float = 0.3
    diag_factor: float = 1.4142135623730951
    cost_mouth: float = 0.1
    cost_repro: float = 2.0
    child_frac: float = 0.3  # 새끼에게 주는 에너지의 비율 (사용자 결정, 12-23. 전에는 0.5)
    max_age: int = 4000  # 세계의 두 해
    body_mode: bool = True  # 끄면 몸이 없는 첫 판과 같다
    flesh_energy: float = 2.0  # 살 1을 만드는 데 드는 에너지 (살을 태우면 이만큼 돌아온다)
    grow: float = 0.3  # 스텝당 자랄 수 있는 살 (몸 크기 1당)
    grow_when: float = 0.3  # 에너지가 통의 이만큼을 넘을 때만 자란다
    upkeep_exp: float = 0.75  # 살아 있는 데 드는 힘은 몸 크기의 이 제곱에 비례
    mut_size: float = 0.05
    mut_baby: float = 0.02
    # 물
    wade_depth: float = 0.6  # 몸 크기 1인 주민이 걸어서 건널 수 있는 물 깊이 (다리 길이만큼: 몸 크기의 세제곱근에 비례)
    sea_depth: float = 3.0  # 바다의 가장 깊은 곳 (주민에게)
    sea_slope: float = 20.0  # 바다의 깊이 = 바닥의 깊이 × 이 값 (바닷가 0.4, 해초가 자라는 끝 3.0)
    swim_cost: float = 4.0  # 헤엄 능력 0인 주민이 깊은 물에서 움직일 때 더 드는 힘 (배)
    swim_keep: float = 0.3  # 헤엄 능력 1을 갖고 있는 데 드는 유지비 (배)
    drown: float = 0.02  # 헤엄 능력 0인 주민이 깊은 물에서 스텝마다 잃는 살의 비율
    thirst: float = 0.004  # 스텝마다 마르는 물기 (20도 이하에서. 더우면 더 빨리)
    dry: float = 0.02  # 물기가 바닥났을 때 스텝마다 잃는 살의 비율
    plant_water: float = 2.0  # 식물 1을 먹으면 차는 물기 (한 입에 차는 양은 전과 같다. 전에는 0.4)
    mut_swim: float = 0.03
    # 뼈대와 살
    lean_die: float = 0.6  # 몸이 뼈대의 이 비율 밑으로 마르면 죽는다 (사용자 결정)
    burn_back: float = 0.7  # 살을 태울 때 돌아오는 에너지의 비율 (사용자 결정)
    # 출산 후 약해짐 (모양은 사용자 결정, 수치는 잠정)
    recov: int = 100  # 다 돌아오는 데 걸리는 턴
    repro_grown: float = 0.7  # 몸이 다 자란 크기의 이만큼은 되어야 낳는다 (약해진 상태가 다 풀려야 다시 낳는다)
    weak_slow: float = 0.5  # 낳은 직후 걸음과 힘이 줄어드는 비율
    weak_cost: float = 0.5  # 낳은 직후 유지비가 느는 비율
    # 물기 (수치는 잠정)
    bite_flesh: float = 0.3  # 한 번 물어 뜯는 살 (무는 쪽 살에 대한 비율)
    meat_back: float = 0.8  # 뜯은 살이 에너지로 바뀌는 비율 (그 살을 만드는 데 든 에너지에 대해)
    cost_bite: float = 0.3  # 무는 데 드는 힘 (몸 크기 1 기준)
    # 앞뒤와 눈 (수치는 잠정)
    eye_area: float = 25.0  # 눈이 보는 부채꼴의 넓이 (칸). 시야각이 어떻든 같다
    first_fov: float = 180.0  # 창세 주민의 시야각 (도)
    fov_min: float = 30.0
    mut_fov: float = 5.0  # 시야각의 변이 (도)
    cost_sniff: float = 0.05  # 킁킁에 드는 힘 (몸 크기 1 기준, 잠정)
    cost_turn: float = 0.05  # 도는 데 드는 힘 (몸 크기 1 기준)
    # 냄새 (수치는 잠정)
    nose_keep: float = 0.1  # 후각 지수 1을 갖고 있는 데 드는 유지비 (배). 지수의 제곱에 비례해 가파르게 는다
    hide_keep: float = 0.3  # 냄새를 타고난 것보다 죽이는 데 드는 유지비 (다 죽이면 이만큼 배)
    meat_fade: float = 0.98  # 살 냄새가 턴마다 남는 비율 (35턴쯤에 절반)
    mark_far: float = 1.0  # 몸 냄새 표식이 이만큼 다르면 완전히 낯선 냄새
    wash: float = 0.2  # 물속에 있는 턴마다 몸에 밴 냄새가 이 비율만큼 씻긴다
    wash_floor: float = 0.2  # 아무리 씻겨도 남는 냄새 (타고난 것에 대한 비율)
    reek: int = 50  # 뭍에서 냄새가 다 돌아오는 데 걸리는 턴
    mut_nose: float = 0.05
    mut_scent: float = 0.05
    # 추위와 더위 (수치는 잠정)
    comfy_low: float = 10.0  # 맨몸에 몸 크기 1인 주민이 편한 가장 낮은 기온 (도)
    comfy_width: float = 20.0  # 편한 띠의 폭 (도)
    fur_warm: float = 20.0  # 털 1이 띠를 내리는 정도 (도)
    size_warm: float = 8.0  # 몸 크기가 띠를 내리는 정도 (도, 몸 크기의 세제곱근 − 1 에 곱한다)
    cold_cost: float = 1.0  # 띠보다 10도 추울 때 유지비가 느는 비율
    heat_thirst: float = 1.0  # 띠보다 10도 더울 때 물기가 더 빨리 마르는 비율
    temp_hurt: float = 0.01  # 띠에서 10도 넘게 벗어난 뒤 10도마다 턴당 잃는 살의 비율
    wet_cool: float = 8.0  # 물속에 있으면 이만큼 더 춥게 느낀다 (도)
    first_fur: float = 0.3
    mut_fur: float = 0.03
    # 식성, 주검, 독 (수치는 잠정)
    diet_width: float = 0.6  # 식성의 종 모양 곡선의 폭 (설계의 핵심 노브. 넓으면 잡식이 살 만하고 좁으면 한쪽 전문만 남는다)
    first_diet: float = 0.5  # 창세 주민의 식성 (어느 쪽도 아님)
    mut_diet: float = 0.03
    rot_time: float = 150.0  # 주검이 썩는 데 걸리는 턴 (이만큼 지나면 63% 썩음)
    rot_away: float = 0.005  # 주검이 턴마다 흙으로 돌아가는 비율
    rot_tox: float = 1.0  # 다 썩은 주검의 말리는 독 (살 한 몸치를 먹을 때 쌓이는 양)
    plant_tox: float = 2.5  # 독을 가득 만든 식물 1을 먹을 때 쌓이는 양 (한 입에 쌓이는 양은 전과 같다. 전에는 0.5)
    tox_clear: float = 0.02  # 몸에 든 독이 턴마다 빠지는 비율 (내성 0일 때)
    tol_gain: float = 4.0  # 내성 1이면 이만큼 배로 더 빨리 빠진다
    tol_keep: float = 0.15  # 내성 1을 갖고 있는 데 드는 유지비 (배, 독마다)
    tox_flesh: float = 0.02  # 살을 깎는 독: 진하기 1일 때 턴마다 잃는 살의 비율
    tox_dry: float = 0.02  # 말리는 독: 진하기 1일 때 턴마다 잃는 물기
    mut_tol: float = 0.03
    # 기억 (수치는 잠정)
    first_night: float = 0.0  # 창세 주민의 눈 (낮눈)
    first_absorb: float = 0.1  # 창세 주민의 흡수 (한낮의 기름진 빈 땅에 가만히 있으면 딱 본전인 정도)
    mut_absorb: float = 0.03
    absorb_k: float = 2.0  # (2026-12-27 전에는 10: 흡수만으로 먹고살아 식물 쪽으로 쏠렸다) 흡수 1인 몸이 가장 좋은 자리에서 턴마다 얻는 에너지 = 가만히 있을 때의 유지비 × 이 값
    mut_night: float = 0.05
    first_hid: float = 16.0  # 창세 주민의 가운데 층 칸 수
    hid_keep: float = 0.01  # 가운데 층 한 칸을 갖고 있는 데 드는 유지비 (배)
    mut_hid: float = 0.3
    first_memo: float = 2.0  # 창세 주민의 메모 칸 수
    memo_keep: float = 0.03  # 메모 칸 하나를 갖고 있는 데 드는 유지비 (배)
    mut_memo: float = 0.2
    seed_off: float = 2.0  # 주민 수가 하한의 이 배수를 넘으면 창세 보충을 끈다 (잠정)
    seed_years: float = 0.0  # 보충의 한도: 주민을 올린 뒤 이만큼의 해가 지나면 보충을 멈춘다 (0이면 한도 없음). 그 뒤 0마리가 되면 멸망 (2026-12-28)
    mut_speed: float = 0.05
    first_swim: float = 0.1

    climb: float = 40.0  # 오르막 높이 차 1당 걷는 힘이 이만큼 배로 는다
    cliff: float = 0.07  # 옆 칸과의 높이 차가 이보다 크면 못 간다
    wade: float = 0.3  # 물이 이보다 깊으면 걷는 힘이 두 배
    deep: float = 1.0  # 물이 이보다 깊으면 못 간다

    drop: float = 0.02  # 몸에 든 양분을 스텝마다 이만큼씩 발밑에 흘린다

    init_weight_sigma: float = 1.0
    mut_sigma: float = 0.05
    # 드물게 바뀌는 변이 (2026-12-27): 새끼는 대부분 부모 그대로이고, 가끔 몇 군데만 바뀐다. 0이면 옛 방식 (전부 매번 흔들림)
    mut_rate_brain: float = 0.03  # 뇌의 숫자 하나가 바뀔 확률 (8천 개 가운데 240개쯤)
    mut_brain: float = 0.22  # 바뀔 때의 크기 (뇌를 처음 만들 때의 크기는 1)
    mut_rate_body: float = 0.22  # 몸의 유전자 하나가 바뀔 확률. 바뀔 때의 크기는 전과 같다 (mut_*)
    # ---- 유전자마다: 처음 값 (first_), 처음 값이 흩어진 너비 (spread_, 0이면 모두 같은 값), 진화하는가 (evolve_, False면 새끼가 어미의 값을 그대로 받는다) (2026-12-28)
    first_size: float = 1.0  # 창세 주민의 다 자란 크기 (전에는 코드에 박혀 있었다)
    first_baby: float = 1.0 / 3.0  # 창세 주민의 태어날 때 크기 (전에는 코드에 박혀 있었다)
    first_speed: float = 1.0  # 창세 주민의 속도 (전에는 코드에 박혀 있었다)
    first_nose: float = 1.0  # 창세 주민의 후각 (전에는 코드에 박혀 있었다)
    first_scent: float = 1.0  # 창세 주민의 몸 냄새의 세기 (전에는 코드에 박혀 있었다)
    first_tol: float = 0.0  # 창세 주민의 독 내성 (전에는 코드에 박혀 있었다)
    spread_size: float = 0.0  # 창세 주민의 다 자란 크기가 흩어진 너비
    spread_baby: float = 0.0  # 창세 주민의 태어날 때 크기가 흩어진 너비
    spread_speed: float = 0.0  # 창세 주민의 속도가 흩어진 너비
    spread_fov: float = 0.0  # 창세 주민의 시야각이 흩어진 너비
    spread_nose: float = 0.0  # 창세 주민의 후각이 흩어진 너비
    spread_scent: float = 0.0  # 창세 주민의 몸 냄새의 세기가 흩어진 너비
    spread_diet: float = 0.0  # 창세 주민의 식성이 흩어진 너비
    spread_hid: float = 0.0  # 창세 주민의 가운데 층 칸 수가 흩어진 너비
    spread_swim: float = 0.0  # 창세 주민의 헤엄이 흩어진 너비
    spread_fur: float = 0.0  # 창세 주민의 털이 흩어진 너비
    spread_night: float = 0.0  # 창세 주민의 밤눈이 흩어진 너비
    spread_absorb: float = 0.0  # 창세 주민의 흡수가 흩어진 너비
    spread_tol: float = 0.0  # 창세 주민의 독 내성이 흩어진 너비
    spread_memo: float = 0.0  # 창세 주민의 메모 칸 수가 흩어진 너비
    evolve_size: bool = True  # 다 자란 크기가 진화하는가
    evolve_baby: bool = True  # 태어날 때 크기가 진화하는가
    evolve_speed: bool = True  # 속도가 진화하는가
    evolve_fov: bool = True  # 시야각이 진화하는가
    evolve_nose: bool = True  # 후각이 진화하는가
    evolve_scent: bool = True  # 몸 냄새의 세기가 진화하는가
    evolve_diet: bool = True  # 식성이 진화하는가
    evolve_hid: bool = True  # 가운데 층 칸 수가 진화하는가
    evolve_swim: bool = True  # 헤엄이 진화하는가
    evolve_fur: bool = True  # 털이 진화하는가
    evolve_night: bool = True  # 밤눈이 진화하는가
    evolve_absorb: bool = True  # 흡수가 진화하는가
    evolve_tol: bool = True  # 독 내성이 진화하는가
    evolve_memo: bool = True  # 메모 칸 수가 진화하는가
    evolve_mark: bool = True  # 무늬가 진화하는가
    # ---- 기능 유전자를 없애기: False면 그 능력이 세계에서 통째로 사라진다 (2026-12-28)
    has_swim: bool = True  # 헤엄 유전자가 있는가. 없애면 아무도 헤엄치지 못한다 (모두 0)
    has_fur: bool = True  # 털 유전자가 있는가. 없애면 모두 맨몸이다 (모두 0)
    has_night: bool = True  # 밤눈 유전자가 있는가. 없애면 모두 낮눈이다 (모두 0)
    has_absorb: bool = True  # 흡수 유전자가 있는가. 없애면 아무도 흡수하지 못한다 (모두 0)
    has_tol: bool = True  # 독 내성 유전자가 있는가. 없애면 아무도 독에 내성이 없다 (모두 0)
    has_memo: bool = True  # 메모 칸 유전자가 있는가. 없애면 아무도 기억하지 못한다 (메모 칸 0개)
    has_mark: bool = True  # 무늬 유전자가 있는가. 없애면 모두 무늬가 같아서 낯선 냄새가 나지 않는다
    has_diet: bool = True  # 식성 유전자가 있는가. 없애면 풀이든 살이든 온전히 (1로) 소화한다
    has_scent: bool = True  # 몸 냄새 유전자가 있는가. 없애면 주민의 몸에서 냄새가 나지 않고, 냄새를 죽이는 유지비도 없다


class _Genome:
    """주민들의 유전자를 한 장의 표처럼 읽게 해 주는 창 (주민 × N_PARAMS).

    실제로는 둘로 나뉘어 있다: 뇌의 연결 (`Life.brain`, 주민 × N_BRAIN)과 몸의 유전자 (`Life.traits`).
    뇌는 한 마리에 7천 개가 넘어서, 태어나고 죽을 때마다 통째로 복사하면 그것만으로 느리다. 그래서 뇌는 그래픽카드에 둘 수 있게 따로 둔다.
    읽는 법은 전과 같다: `genome[:, G_SIZE]`, `genome[누구, G_TOL : G_TOL + 3]` (몸의 유전자), `genome[누구]` (한 줄 전체).
    """

    def __init__(self, life):
        self.life = life

    @property
    def shape(self):
        return (self.life.traits.shape[0], N_PARAMS)

    def __len__(self):
        return self.life.traits.shape[0]

    def __getitem__(self, key):
        life = self.life
        if isinstance(key, tuple):
            rows, col = key
            if isinstance(col, slice):
                assert col.start is not None and col.start >= N_BRAIN, T("뇌의 연결은 Life.brain으로 읽는다", "Read the brain's connections through Life.brain")
                col = slice(col.start - N_BRAIN, None if col.stop is None else col.stop - N_BRAIN, col.step)
            else:
                assert col >= N_BRAIN, T("뇌의 연결은 Life.brain으로 읽는다", "Read the brain's connections through Life.brain")
                col = col - N_BRAIN
            return life.traits[rows, col]
        return np.concatenate([life._brain_rows(key), life.traits[key]], axis=1)  # 한 줄 전체 (뇌 + 몸의 유전자)


class Life:
    def __init__(self, planet, cfg: LifeConfig | None = None):
        self.p = planet
        self.cfg = cfg = cfg or LifeConfig()
        self.rng = np.random.Generator(np.random.PCG64(cfg.seed))
        self.H, self.W = planet.land.shape
        self.step_count = 0
        self.next_id = 0
        self.ids = np.zeros(0, dtype=np.int64)
        self.x = np.zeros(0, dtype=np.int64)
        self.y = np.zeros(0, dtype=np.int64)
        self.energy = np.zeros(0)
        self.gut = np.zeros(0)  # 몸에 든 양분
        self.hp = np.zeros(0)  # 살 (지금 몸 크기 = hp / FLESH)
        self.hp0 = np.zeros(0)  # 태어날 때의 살
        self.wet = np.zeros(0)  # 몸의 물기 (0~1)
        self.frame = np.zeros(0)  # 뼈대: 지금까지 가장 컸던 몸의 살
        self.weak = np.zeros(0)  # 출산 후 약해진 정도 (1 → 0)
        self.bitten = np.zeros(0, dtype=bool)  # 지난 턴에 물렸나
        self.meat = np.zeros(0)  # 최근에 먹은 남의 살 (에너지로. 턴마다 옅어진다)
        self.reek = np.zeros(0)  # 몸에 밴 냄새 (1 = 다 뱀, 물에 씻기면 준다)
        self.tox = np.zeros((0, N_TOX))  # 몸에 든 독
        self.memo = np.zeros((0, N_MEMO))  # 메모 칸에 적힌 것
        self.hold = np.zeros(0)  # 입에 든 것의 양 (풀이면 식물의 양, 살이면 살의 양)
        self.hold_kind = np.zeros(0, dtype=np.int64)  # 0 = 없음, 1 = 풀, 2 = 산 주민의 살, 3 = 주검
        self.hold_ripe = np.zeros(0)  # 입에 든 풀이 익은 정도 (뜯을 때 그 칸의 풀이 찬 정도)
        self.hold_rot = np.zeros(0)  # 입에 든 주검이 썩은 정도
        self.hold_tox = np.zeros((0, N_TOX))  # 삼키면 몸에 들어올 독
        self.swallow = np.zeros(0, dtype=bool)  # 이번 턴에 삼킴을 골랐나
        if not hasattr(planet, "carcass"):
            planet.carcass = np.zeros(planet.land.shape)  # 칸마다 남은 주검의 살
            planet.rot = np.zeros(planet.land.shape)  # 그 주검이 썩은 정도 (0~1)
        self.seeding = True  # 창세 보충이 켜져 있나
        self.seed_off_step = -1
        self.walk = np.zeros(0)  # 다음 칸까지 걸어온 만큼 (0~1)
        self.face = np.zeros(0, dtype=np.int64)  # 향한 쪽 (0 = 북, 시계 방향으로 8방향)
        self.age = np.zeros(0, dtype=np.int64)
        self.gen = np.zeros(0, dtype=np.int64)
        self.brain = np.zeros((0, N_BRAIN), dtype=np.float32)  # 뇌의 연결 (그래픽카드를 쓰면 거기에 둔다)
        self.traits = np.zeros((0, N_PARAMS - N_BRAIN), dtype=np.float32)  # 몸의 유전자
        self.last_action = np.zeros(0, dtype=np.uint8)
        self.last_mind = np.zeros((0, N_MIND), dtype=np.uint8)
        self._spawn_random(cfg.init_pop)

    @property
    def n(self) -> int:
        return int(self.ids.shape[0])

    # ── 유전자: 뇌와 몸의 유전자를 따로 담는다 (읽을 때는 self.genome으로 전과 같이) ──
    @property
    def genome(self):
        return _Genome(self)

    @genome.setter
    def genome(self, full) -> None:
        full = np.asarray(full, dtype=np.float32)
        self.genome_width = full.shape[1]  # 옛 기록은 유전자 수가 다를 수 있다
        if full.shape[1] < N_BRAIN:
            raise ValueError(T("저장한 주민의 뇌와 지금의 뇌는 모양이 다르다 (입력과 출력의 수가 바뀌었다). 이 저장 파일의 주민은 쓸 수 없다.", "The saved residents' brains have a different shape from the current code (the number of inputs and outputs changed). The residents in this file cannot be used."))
        self.brain = np.ascontiguousarray(full[:, :N_BRAIN])
        t = full[:, N_BRAIN:]
        self.traits = np.zeros((len(full), N_PARAMS - N_BRAIN), dtype=np.float32)
        k = min(t.shape[1], self.traits.shape[1])
        self.traits[:, :k] = t[:, :k]  # 모자란 유전자는 0

    def _on_gpu(self) -> bool:
        return not isinstance(self.brain, np.ndarray)

    def _brain_rows(self, key) -> np.ndarray:
        if not self._on_gpu():
            return self.brain[key]
        import torch

        key = torch.from_numpy(np.ascontiguousarray(key)).to(self.brain.device) if isinstance(key, np.ndarray) else key
        return self.brain[key].cpu().numpy()

    def _add_genomes(self, full: np.ndarray) -> None:
        self.traits = np.concatenate([self.traits, full[:, N_BRAIN:]])
        if self._on_gpu():
            import torch

            self.brain = torch.cat([self.brain, torch.from_numpy(np.ascontiguousarray(full[:, :N_BRAIN])).to(self.brain.device)])
        else:
            self.brain = np.concatenate([self.brain, full[:, :N_BRAIN]])

    def _keep_genomes(self, keep: np.ndarray) -> None:
        self.traits = self.traits[keep]
        if self._on_gpu():
            import torch

            self.brain = self.brain[torch.from_numpy(keep).to(self.brain.device)]
        else:
            self.brain = self.brain[keep]

    def __getstate__(self):
        d = dict(self.__dict__)
        full = np.concatenate([self._brain_rows(slice(None)), self.traits], axis=1)
        for k in ("brain", "traits", "gpu", "_depth_made"):
            d.pop(k, None)
        d["genome"] = full  # 저장하는 모양은 전과 같다 (주민 × N_PARAMS, NumPy)
        return d

    def __setstate__(self, d):
        full = d.pop("genome")
        self.__dict__.update(d)
        self.gpu = None
        self.genome = full

    def _occupancy(self) -> np.ndarray:
        occ = np.full((self.H, self.W), -1, dtype=np.int64)
        occ[self.y, self.x] = np.arange(self.n)
        return occ

    def _append(self, x, y, energy, gen, genome, hp) -> None:
        k = len(x)
        self.ids = np.concatenate([self.ids, np.arange(self.next_id, self.next_id + k, dtype=np.int64)])
        self.next_id += k
        self.x = np.concatenate([self.x, x])
        self.y = np.concatenate([self.y, y])
        self.energy = np.concatenate([self.energy, energy])
        self.gut = np.concatenate([self.gut, np.zeros(k)])
        self.hp = np.concatenate([self.hp, hp])
        self.hp0 = np.concatenate([self.hp0, hp])
        self.wet = np.concatenate([self.wet, np.full(k, 0.8)])
        self.frame = np.concatenate([self.frame, hp])
        self.weak = np.concatenate([self.weak, np.zeros(k)])
        self.bitten = np.concatenate([self.bitten, np.zeros(k, dtype=bool)])
        self.meat = np.concatenate([self.meat, np.zeros(k)])
        self.reek = np.concatenate([self.reek, np.ones(k)])
        self.tox = np.concatenate([self.tox, np.zeros((k, N_TOX))])
        self.memo = np.concatenate([self.memo, np.zeros((k, N_MEMO))])
        self.hold = np.concatenate([self.hold, np.zeros(k)])
        self.hold_kind = np.concatenate([self.hold_kind, np.zeros(k, dtype=np.int64)])
        self.hold_ripe = np.concatenate([self.hold_ripe, np.zeros(k)])
        self.hold_rot = np.concatenate([self.hold_rot, np.zeros(k)])
        self.hold_tox = np.concatenate([self.hold_tox, np.zeros((k, N_TOX))])
        self.swallow = np.concatenate([self.swallow, np.zeros(k, dtype=bool)])
        self.walk = np.concatenate([self.walk, np.zeros(k)])
        self.face = np.concatenate([self.face, self.rng.integers(0, 8, size=k)])
        self.age = np.concatenate([self.age, np.zeros(k, dtype=np.int64)])
        self.gen = np.concatenate([self.gen, gen])
        self._add_genomes(genome)
        self.last_action = np.concatenate([self.last_action, np.full(k, 255, dtype=np.uint8)])
        self.last_mind = np.concatenate([self.last_mind, np.zeros((k, N_MIND), dtype=np.uint8)])

    def settle(self, where: np.ndarray, k: int, source: np.ndarray) -> int:
        """source 위에 사는 주민 가운데 k마리를 골라 where의 빈 칸으로 옮긴다 (섬으로 이주)."""
        occ = self._occupancy()
        free = np.flatnonzero(where.ravel() & self.p.land.ravel() & (occ.ravel() < 0) & (self.p.plant.ravel() > 0.2) & (self.p.water.ravel() < self.cfg.wade))
        who = np.flatnonzero(source[self.y, self.x])
        k = min(k, len(free), len(who))
        if k <= 0:
            return 0
        who = self.rng.choice(who, size=k, replace=False)
        cells = self.rng.choice(free, size=k, replace=False)
        self.x[who], self.y[who] = cells % self.W, cells // self.W
        return k

    def _fixed_genes(self) -> list:
        """진화하지 않게 둔 유전자의 자리들"""
        cfg = self.cfg
        cols = [c for name, at, cnt, lo, hi in GENES if not (getattr(cfg, "evolve_" + name, True) and getattr(cfg, "has_" + name, True)) for c in range(at, at + cnt)]  # 없앤 유전자도 바뀌지 않는다
        if not (getattr(cfg, "evolve_mark", True) and getattr(cfg, "has_mark", True)):
            cols += list(range(G_MARK, G_MARK + N_MARK))
        return cols

    def _spawn_random(self, k: int) -> int:
        """무작위 뇌를 가진 주민을 식물이 있는 빈 땅에 놓는다."""
        cfg = self.cfg
        occ = self._occupancy()
        main = ~getattr(self.p, "island", np.zeros_like(self.p.land)).ravel()  # 창세 주민은 본토에만
        free = np.flatnonzero(main & self.p.land.ravel() & (occ.ravel() < 0) & (self.p.plant.ravel() > 0.2) & (self.p.water.ravel() < cfg.wade))
        k = min(k, len(free))
        if k <= 0:
            return 0
        cells = self.rng.choice(free, size=k, replace=False)
        genome = (self.rng.standard_normal((k, N_PARAMS)) * cfg.init_weight_sigma).astype(np.float32)
        for name, at, cnt, lo, hi in GENES:
            v = np.full((k, cnt), float(getattr(cfg, "first_" + name)))
            spread = float(getattr(cfg, "spread_" + name, 0.0))
            if spread > 0.0:  # 너비가 0이면 난수를 뽑지 않는다 (전과 같은 결과가 나오게)
                v = np.clip(v + self.rng.standard_normal((k, cnt)) * spread, cfg.fov_min if lo is None else lo, hi)
            if name in GONE_IS_ZERO and not getattr(cfg, "has_" + name, True):
                v = 0.0  # 없앤 유전자: 그 능력이 없다
            genome[:, at : at + cnt] = v
        if not getattr(cfg, "has_mark", True):
            genome[:, G_MARK : G_MARK + N_MARK] = 0.0  # 무늬가 없다: 모두 같아서 낯선 냄새가 나지 않는다
        # 창세 주민은 다 자란 몸으로 놓는다 (태어날 때의 살은 유전자대로 적어 둔다)
        self._append(cells % self.W, cells // self.W, np.full(k, cfg.init_energy), np.zeros(k, dtype=np.int64), genome, np.full(k, FLESH))
        self.hp0[-k:] = FLESH / 3.0
        return k

    def _resolve(self, idx, cells):
        power = self.hp[idx] * (1.0 - self.cfg.weak_slow * self.weak[idx])
        order = np.lexsort((self.ids[idx], -power))  # 몸이 큰 쪽이 차지한다 (낳은 직후에는 힘이 준다)
        sorted_cells = cells[order]
        _, first = np.unique(sorted_cells, return_index=True)
        return idx[order[first]], sorted_cells[first]

    def body(self) -> np.ndarray:
        return self.hp / FLESH if self.cfg.body_mode else np.ones(self.n)

    def depth(self) -> np.ndarray:
        """칸마다의 물 깊이. 바다는 바닷가에서 멀어질수록 깊다."""
        # 한 턴에 여러 번 불리는데 물은 세계의 스텝에서만 바뀐다. 세계의 시각이 같으면 만들어 둔 것을 돌려준다.
        made = getattr(self, "_depth_made", None)
        if made is None or made[0] != self.p.t or made[1] is not self.p.water:
            made = (self.p.t, self.p.water, np.where(self.p.land, self.p.water, np.clip(-self.p.elev * self.cfg.sea_slope, 0.0, self.cfg.sea_depth)))
            self._depth_made = made
        return made[2]

    def eye_bins(self):
        """주민마다, 둘레의 칸(EYE_OX, EYE_OY)이 눈의 어느 자리에 들어오는지. 안 보이는 칸은 -1. (n, 칸 수)"""
        fov = np.radians(self.genome[:, G_FOV].astype(np.float64))[:, None]
        reach = np.maximum(np.sqrt(2.0 * self.cfg.eye_area / fov), 1.0)  # 부채꼴의 넓이가 같도록: 좁게 보면 멀리
        rel = (EYE_ANG[None, :] - FACE_ANG[self.face][:, None] + np.pi) % (2.0 * np.pi) - np.pi  # 향한 쪽에서 잰 각도
        inside = (np.abs(rel) <= fov / 2.0 + 1e-9) & (EYE_DIST[None, :] <= reach + 0.5)
        sect = np.clip(np.floor((rel + fov / 2.0) / fov * N_SECT), 0, N_SECT - 1).astype(np.int64)
        ring = np.clip(np.floor((EYE_DIST[None, :] - 0.5) / reach * N_RING), 0, N_RING - 1).astype(np.int64)
        return np.where(inside, ring * N_SECT + sect, -1)

    def sight(self) -> np.ndarray:
        """지금 눈이 보이는 정도 (주민마다, 한밤의 밝기~1). 낮눈은 낮에, 밤눈은 밤에 잘 본다."""
        dark = getattr(self.p.cfg, "night_light", 1.0)
        d = (self.p.daylight() - dark) / max(1.0 - dark, 1e-9)  # 0 = 한밤, 1 = 한낮
        g = np.clip(self.genome[:, G_NIGHT].astype(np.float64), 0.0, 1.0)
        return dark + (1.0 - dark) * ((1.0 - g) * d + g * (1.0 - d))

    def _sense(self, occ) -> np.ndarray:
        cfg, p = self.cfg, self.p
        n = self.n
        body = self.body()
        sniffed = (self.last_action == A_SNIFF).astype(np.float64)[:, None]  # 지난 턴에 킁킁을 했나
        depth = self.depth()
        if getattr(self, "gpu", None) is not None:  # 눈과 코를 그래픽카드에서 (nuri/life_gpu.py, 규칙은 같다)
            plant, others, rise, water, hue, seen_dead, smell, self._rot_smell, self._plant_far = self.gpu.sense(self, body)
        else:
            bins = self.eye_bins()
            seen = bins >= 0
            row = np.broadcast_to(np.arange(n)[:, None], bins.shape)[seen]
            idx = row * N_EYE + bins[seen]
            xs = ((self.x[:, None] + EYE_OX[None, :]) % self.W)[seen]
            ys = ((self.y[:, None] + EYE_OY[None, :]) % self.H)[seen]
            count = np.maximum(np.bincount(idx, minlength=n * N_EYE), 1)

            def mean(v):  # 자리에 들어온 칸들의 평균
                return (np.bincount(idx, weights=v, minlength=n * N_EYE) / count).reshape(n, N_EYE)

            pl = p.plant[ys, xs]
            plant = mean(pl)
            hue = (np.bincount(idx, weights=pl * (2.0 * p.gene[ys, xs, 10] - 1.0), minlength=n * N_EYE) / np.maximum(np.bincount(idx, weights=pl, minlength=n * N_EYE), 1e-9)).reshape(n, N_EYE)  # 식물의 색 (많은 쪽의 색이 더 보인다)
            seen_dead = np.bincount(idx, weights=p.carcass[ys, xs] / FLESH, minlength=n * N_EYE).reshape(n, N_EYE)  # 그 자리에 보이는 주검 (몸 크기로 친 양의 합)
            o = occ[ys, xs]
            others = np.bincount(idx, weights=np.where(o >= 0, body[np.maximum(o, 0)], 0.0), minlength=n * N_EYE).reshape(n, N_EYE)  # 그 자리에 보이는 몸의 합
            # 높낮이: 내 자리보다 얼마나 높은가 (절벽 높이를 1로).
            ground = np.maximum(p.elev, 0.0)
            cliff = cfg.cliff * body ** (-1.0 / 3.0)  # 작은 몸은 더 높은 턱도 오른다
            rise = np.clip(mean((ground[ys, xs] - ground[self.y, self.x][row]) * p.scale / cliff[row]), -1.0, 1.0)
            water = mean(np.clip(depth[ys, xs] / 2.0, 0.0, 1.0))
            smell = self._smell(occ, body)

        foot = np.stack([p.plant[self.y, self.x], np.clip(depth[self.y, self.x] / 2.0, 0.0, 1.0)], axis=1)  # 발밑은 보지 않아도 안다
        me = (self.energy / (cfg.max_energy * body))[:, None]
        lean = np.clip((self.hp / np.maximum(self.frame, 1e-9) - cfg.lean_die) / (1.0 - cfg.lean_die), 0.0, 1.0)  # 살집: 1 = 뼈대만큼 참, 0 = 죽는 선
        light = self.sight()[:, None]  # 어두우면 (밤눈은 밝으면) 눈에 들어오는 것이 흐려진다. 발밑과 냄새는 그대로
        plant, others, rise, water, hue, seen_dead = plant * light, others * light, rise * light, water * light, hue * light, seen_dead * light
        return np.concatenate([plant, others, rise, water, foot, me, body[:, None], self.wet[:, None], lean[:, None], smell, np.clip(np.subtract(*self.feel(body)[::-1]), -1.0, 1.0)[:, None], self._rot_smell, np.clip(p.carcass[self.y, self.x] / FLESH, 0.0, 1.0)[:, None], p.rot[self.y, self.x][:, None] * sniffed, np.clip(self.tox / np.maximum(body, 1e-9)[:, None], 0.0, 1.0), np.tanh(self.genome[:, G_NOSE].astype(np.float64)[:, None] * p.plant_smell(self.y, self.x)) * sniffed, hue, self.memo, seen_dead, self._plant_far, self.mouth_feel(body)[:, None]], axis=1).astype(np.float32)

    def mouth_feel(self, body=None) -> np.ndarray:
        """입에 든 것: 살이면 +, 풀이면 -, 크기는 한 입에 대한 비율 (0 = 빈 입)."""
        cfg = self.cfg
        body = self.body() if body is None else body
        full = np.where(self.hold_kind == 1, cfg.bite * body, cfg.bite_flesh * self.hp)
        return np.where(self.hold_kind == 1, -1.0, 1.0) * np.clip(self.hold / np.maximum(full, 1e-9), 0.0, 1.0) * (self.hold > 0)

    def _drop_flesh(self, ys, xs, amt, rot) -> None:
        """살을 칸에 주검으로 떨어뜨린다 (이미 있던 주검과 섞이면 썩은 정도도 섞인다)."""
        if len(ys) == 0:
            return
        p = self.p
        u, inv = np.unique(ys * self.W + xs, return_inverse=True)
        a, ar = np.bincount(inv, weights=amt), np.bincount(inv, weights=amt * rot)
        uy, ux = u // self.W, u % self.W
        old = p.carcass[uy, ux]
        p.rot[uy, ux] = (old * p.rot[uy, ux] + ar) / np.maximum(old + a, 1e-9)
        p.carcass[uy, ux] = old + a

    def _drop_hold(self, who) -> None:
        """입에 든 것을 발밑에 내려놓는다: 풀은 그 칸의 양분으로, 살은 주검으로."""
        who = who[self.hold[who] > 0]
        if len(who) == 0:
            return
        pl = self.hold_kind[who] == 1
        np.add.at(self.p.nutr, (self.y[who[pl]], self.x[who[pl]]), self.hold[who[pl]] * self.p.cfg.nutr_body)
        fl = who[~pl]
        self._drop_flesh(self.y[fl], self.x[fl], self.hold[fl], self.hold_rot[fl])
        self.hold[who], self.hold_kind[who], self.hold_ripe[who], self.hold_rot[who], self.hold_tox[who] = 0.0, 0, 0.0, 0.0, 0.0

    def feel(self, body=None):
        """추위와 더위: 편한 띠에서 얼마나 벗어났나 (10도를 1로). (춥다, 덥다)"""
        cfg = self.cfg
        body = self.body() if body is None else body
        low = cfg.comfy_low - cfg.fur_warm * self.genome[:, G_FUR] - cfg.size_warm * (body ** (1.0 / 3.0) - 1.0)
        t = self.p.temp[self.y, self.x] - cfg.wet_cool * (self.depth()[self.y, self.x] > 0.05)  # 물속에서는 몸의 열이 빨리 빠진다
        return np.clip(low - t, 0.0, None) / 10.0, np.clip(t - low - cfg.comfy_width, 0.0, None) / 10.0

    def meat_smell(self, body=None) -> np.ndarray:
        """살 냄새 (0~1): 최근에 먹은 남의 살이 제 통의 얼마만큼인가."""
        body = self.body() if body is None else body
        return np.clip(self.meat / (self.cfg.max_energy * np.maximum(body, 1e-9)), 0.0, 1.0)

    def scent(self, body=None) -> np.ndarray:
        """지금 몸에서 나는 냄새: 겉넓이 × 냄새 유전자 × 몸에 밴 정도."""
        body = self.body() if body is None else body
        return self.genome[:, G_SCENT].astype(np.float64) * body ** (2.0 / 3.0) * self.reek

    def _smell(self, occ, body) -> np.ndarray:
        """코: 향한 쪽을 기준으로 8방향마다 (냄새의 세기, 낯선 냄새, 살 냄새). 후각 지수를 곱하고 1에서 포화한다."""
        n = self.n
        o = occ[(self.y[:, None] + SMELL_OY[None, :]) % self.H, (self.x[:, None] + SMELL_OX[None, :]) % self.W]
        i, c = np.nonzero(o >= 0)
        j = o[i, c]
        g = self.genome
        w = self.scent(body)[j] / SMELL_D2[c]  # 겉넓이 × 냄새 유전자, 거리의 제곱으로 옅어진다
        far = np.clip(np.abs(g[i, G_MARK : G_MARK + N_MARK] - g[j, G_MARK : G_MARK + N_MARK]).mean(axis=1) / self.cfg.mark_far, 0.0, 1.0)
        idx = i * 8 + (SMELL_DIR[c] - self.face[i]) % 8
        nose = g[:, G_NOSE].astype(np.float64)[:, None]
        out = [np.bincount(idx, weights=v, minlength=n * 8).reshape(n, 8) for v in (w, w * far, w * self.meat_smell(body)[j])]
        # 주검의 냄새: 신선한 것은 살 냄새에 더해지고, 썩은 것은 썩는 냄새로 따로 온다
        ys, xs = (self.y[:, None] + SMELL_OY[None, :]) % self.H, (self.x[:, None] + SMELL_OX[None, :]) % self.W
        s = (self.p.carcass[ys, xs] / FLESH) ** (2.0 / 3.0) / SMELL_D2[None, :]
        r = self.p.rot[ys, xs]
        di = (np.arange(n)[:, None] * 8 + (SMELL_DIR[None, :] - self.face[:, None]) % 8).ravel()
        out[2] = out[2] + np.bincount(di, weights=(s * (1.0 - r)).ravel(), minlength=n * 8).reshape(n, 8)
        # 식물의 냄새도 주검의 냄새처럼 멀리서 온다: 8방향 × 냄새 셋 (식물이 많을수록 세다)
        ps = self.p.plant_smell(ys, xs) * (self.p.plant[ys, xs] / SMELL_D2[None, :])[:, :, None]
        here = self.p.plant_smell(self.y, self.x) * self.p.plant[self.y, self.x][:, None] / 8.0  # 선 자리의 것은 방향이 없다: 한 칸 거리의 냄새로 쳐서 8방향에 고르게 섞는다
        self._plant_far = np.concatenate([np.tanh(nose * (np.bincount(di, weights=ps[:, :, q].ravel(), minlength=n * 8).reshape(n, 8) + here[:, q : q + 1])) for q in range(3)], axis=1)
        s0 = (self.p.carcass[self.y, self.x] / FLESH) ** (2.0 / 3.0) / 8.0
        r0 = self.p.rot[self.y, self.x]
        out[2] = out[2] + (s0 * (1.0 - r0))[:, None]
        self._rot_smell = np.tanh(nose * (np.bincount(di, weights=(s * r).ravel(), minlength=n * 8).reshape(n, 8) + (s0 * r0)[:, None]))
        return np.concatenate([np.tanh(nose * v) for v in out], axis=1)

    def _think(self, inp) -> np.ndarray:
        n, g = self.n, self.genome
        a = N_IN * N_HID
        b = a + N_HID
        c = b + N_HID * N_OUT
        usable = np.arange(N_HID)[None, :] < np.floor(g[:, G_HID])[:, None]  # 쓸 수 있는 칸만 일한다
        if getattr(self, "gpu", None) is not None:  # 뇌를 그래픽카드에서 (같은 계산. 32비트 끝자리의 반올림은 다를 수 있다)
            import torch

            if not self._on_gpu():
                self.brain = torch.from_numpy(self.brain).to(self.gpu.dev)
            w = self.brain
            dev = w.device
            x = torch.from_numpy(np.ascontiguousarray(inp)).to(dev)
            ht = torch.tanh(torch.bmm(w[:, :a].reshape(n, N_HID, N_IN), x[:, :, None])[:, :, 0] + w[:, a:b])
            ht = ht * torch.from_numpy(usable).to(dev)
            ot = torch.bmm(w[:, b:c].reshape(n, N_OUT, N_HID), ht[:, :, None])[:, :, 0] + w[:, c:N_BRAIN]
            h, out = ht.cpu().numpy(), ot.cpu().numpy()
        else:
            if self._on_gpu():
                self.brain = self.brain.cpu().numpy()
            w = self.brain
            h = np.tanh(np.matmul(w[:, :a].reshape(n, N_HID, N_IN), inp[:, :, None])[:, :, 0] + w[:, a:b])
            h = h * usable
            out = np.matmul(w[:, b:c].reshape(n, N_OUT, N_HID), h[:, :, None])[:, :, 0] + w[:, c:N_BRAIN]
        logits = out[:, :N_ACTIONS]
        self.swallow = out[:, N_ACTIONS + N_MEMO] > 0.0  # 삼킴: 행동과 따로, 턴마다 고른다
        self.memo = np.tanh(out[:, N_ACTIONS : N_ACTIONS + N_MEMO]) * (np.arange(N_MEMO)[None, :] < np.floor(g[:, G_MEMO])[:, None])  # 쓸 수 있는 칸에만 적힌다
        # 뷰어용: 이번 턴에 본 것, 가운데 층의 값, 행동마다의 확률 (계산에는 쓰지 않는다)
        pr = np.exp(logits - logits.max(axis=1, keepdims=True))
        pr /= pr.sum(axis=1, keepdims=True)
        m = np.empty((n, N_MIND), dtype=np.uint8)
        m[:, :N_VIEW] = np.round(np.clip(inp / MIND_SCALE, -1.0, 1.0)[:, :N_VIEW] * 127).astype(np.int8).view(np.uint8)
        m[:, N_VIEW : N_VIEW + N_HID] = np.round(h * 127).astype(np.int8).view(np.uint8)
        m[:, N_VIEW + N_HID :] = np.round(pr * 255)
        self.last_mind = m
        return np.argmax(logits + self.rng.gumbel(size=logits.shape), axis=1)

    def step(self) -> dict:
        cfg, p = self.cfg, self.p
        W, H = self.W, self.H
        st = {"births": 0, "deaths_starve": 0, "deaths_age": 0, "spawned": 0, "ate": 0.0, "mouth_hit": 0, "blocked_moves": 0, "age_at_death": 0, "repro_weak": 0, "repro_small": 0, "repro_tired": 0, "deaths_thirst": 0, "deaths_drown": 0, "drinks": 0, "in_deep": 0, "in_water": 0, "steps_ready": 0, "bite_hits": 0, "flesh_eaten": 0.0, "deaths_bitten": 0, "deaths_temp": 0, "deaths_tox": 0, "carrion": 0.0, "torn": 0.0, "spat": 0, "swallowed": 0, "holding": 0}
        counts = np.zeros(N_ACTIONS, dtype=np.int64)

        if self.n > 0:
            occ = self._occupancy()
            action = self._think(self._sense(occ))
            counts = np.bincount(action, minlength=N_ACTIONS)
            self.last_action = action.astype(np.uint8)
            self.age += 1
            body = self.body()
            swim = self.genome[:, G_SWIM].astype(np.float64)
            self.weak = np.maximum(self.weak - 1.0 / cfg.recov, 0.0)
            cold, heat = self.feel(body)
            diet = np.clip(self.genome[:, G_DIET].astype(np.float64), 0.0, 1.0)
            eff_plant, eff_meat = np.exp(-((diet / cfg.diet_width) ** 2)), np.exp(-(((1.0 - diet) / cfg.diet_width) ** 2))
            if not getattr(cfg, "has_diet", True):  # 식성 유전자를 없앴다: 풀이든 살이든 온전히 소화한다
                eff_plant, eff_meat = np.ones_like(diet), np.ones_like(diet)
            tol = self.genome[:, G_TOL : G_TOL + N_TOX].astype(np.float64)
            conc = self.tox / np.maximum(body, 1e-9)[:, None]  # 몸에 든 독의 진하기
            numb = 1.0 - np.clip(conc[:, 1], 0.0, 0.9)  # 굼뜨게 하는 독: 걸음과 무는 힘이 준다
            self.meat *= cfg.meat_fade
            self.energy -= cfg.cost_base * body**cfg.upkeep_exp * (1.0 + cfg.swim_keep * swim) * (1.0 + cfg.cold_cost * cold) * (1.0 + cfg.tol_keep * tol.sum(axis=1)) * (1.0 + cfg.memo_keep * np.floor(self.genome[:, G_MEMO]) + cfg.hid_keep * np.floor(self.genome[:, G_HID])) * (1.0 + cfg.weak_cost * self.weak) * (1.0 + cfg.nose_keep * self.genome[:, G_NOSE].astype(np.float64) ** 2 + (cfg.hide_keep if getattr(cfg, "has_scent", True) else 0.0) * np.clip(1.0 - self.genome[:, G_SCENT], 0.0, None))
            # 흡수: 입을 쓰지 않아도 햇빛과 발밑의 흙 (얕은 바다에서는 물)에서 조금 빨아들인다. 식물이 사는 방식이다.
            # 해가 있어야 하고, 흙에 양분과 물기가 있어야 하고, 얼지 않아야 하고, 그 칸의 풀에 가려진 만큼 덜 받는다. 얻은 만큼 흙의 양분이 몸으로 들어온다.
            absorb = np.clip(self.genome[:, G_ABSORB].astype(np.float64), 0.0, 1.0)
            if self.n and absorb.any():
                dark = getattr(p.cfg, "night_light", 1.0)
                sun = (p.daylight() - dark) / max(1.0 - dark, 1e-9)  # 0 = 한밤, 1 = 한낮
                nut = p.nutr[self.y, self.x]
                moist = np.where(p.land[self.y, self.x], np.clip(p.soil[self.y, self.x] / 0.2, 0.0, 1.0), 1.0)
                spot = sun * np.clip(nut / 0.2, 0.0, 1.0) * moist * (p.temp[self.y, self.x] > 0.0) * (1.0 - np.clip(p.plant[self.y, self.x], 0.0, 1.0))
                got = absorb * cfg.absorb_k * cfg.cost_base * body**cfg.upkeep_exp * spot
                took = np.minimum(got / cfg.plant_energy * p.cfg.nutr_body, nut)  # 식물과 같은 값으로 친다: 에너지 plant_energy에 양분 nutr_body
                p.nutr[self.y, self.x] = nut - took  # 한 칸에 주민은 하나다
                self.gut += took
                self.energy += got
                self.wet = np.minimum(1.0, self.wet + got / cfg.plant_energy * cfg.plant_water)
                st["absorbed"] = float(got.sum())
            depth = self.depth()
            legs = cfg.wade_depth * body ** (1.0 / 3.0)  # 걸어서 건널 수 있는 깊이
            ground = np.maximum(p.elev, 0.0)

            # 걷기: 오르막은 힘이 더 든다. 절벽과 남이 있는 칸으로는 못 간다 (힘은 든다).
            # 물: 다리가 닿는 깊이까지는 걷고(힘 두 배), 그보다 깊으면 헤엄친다 (헤엄 능력이 낮을수록 힘이 많이 든다).
            turn = (action == A_RIGHT).astype(np.int64) - (action == A_LEFT)
            self.face = (self.face + turn) % 8
            self.energy -= cfg.cost_turn * body * (turn != 0)
            self.energy -= cfg.cost_sniff * body * (action == A_SNIFF)
            movers = np.flatnonzero(action == A_FWD)  # 걷기는 앞으로만
            if len(movers):
                d = self.face[movers]
                tx = (self.x[movers] + DIRS[d, 0]) % W
                ty = (self.y[movers] + DIRS[d, 1]) % H
                dh = (ground[ty, tx] - ground[self.y[movers], self.x[movers]]) * p.scale
                wall = np.abs(dh) > cfg.cliff * body[movers] ** (-1.0 / 3.0)
                dt = depth[ty, tx]
                in_water = np.where(dt < 0.05, 1.0, np.where(dt <= legs[movers], 2.0, 1.0 + cfg.swim_cost * (1.0 - swim[movers])))
                effort = (1.0 + cfg.climb * np.clip(dh, 0.0, None)) * in_water
                effort = np.where(wall, 1.0, effort)
                speed = self.genome[movers, G_SPEED].astype(np.float64)
                self.energy[movers] -= cfg.cost_move * np.where(DIAGONAL[d], cfg.diag_factor, 1.0) * effort * body[movers] * speed**2
                # 보폭만큼 걸어 나간다. 한 칸을 다 걸어야 옮겨 간다.
                self.walk[movers] = np.minimum(self.walk[movers] + speed * body[movers] ** (1.0 / 3.0) * (1.0 - cfg.weak_slow * self.weak[movers]) * numb[movers] * (1.0 - absorb[movers]), 1.0)  # 흡수하는 몸은 그만큼 걸음이 느리다 (1이면 못 걷는다)
                ready = self.walk[movers] >= 1.0
                st["blocked_moves"] = int((wall & ready).sum())
                st["steps_ready"] = int(ready.sum())
                ok = ready & ~wall & (occ[ty, tx] < 0)
                if ok.any():
                    winners, cells = self._resolve(movers[ok], (ty * W + tx)[ok])
                    self.walk[winners] = 0.0
                    self.x[winners] = cells % W
                    self.y[winners] = cells // W

            # 입에 넣기: 발밑의 것을 입에 넣는다. 식물이면 뜯고, 민물이면 마신다 (둘 다 있으면 둘 다).
            # 뜯은 것은 입에 든다. 삼킴을 같이 골랐으면 이 턴에 삼키고, 아니면 물고 있는다. 입이 차 있으면 더 넣지 못한다 (물은 마신다).
            eaters = np.flatnonzero(action == A_MOUTH)
            if len(eaters):
                ex, ey = self.x[eaters], self.y[eaters]
                fresh = p.land[ey, ex] & (p.water[ey, ex] > 0.02)
                self.wet[eaters] = np.where(fresh, 1.0, self.wet[eaters])
                st["drinks"] = int(fresh.sum())
                # 발밑에 주검이 있으면 주검을 먹는다 (식물은 그대로 둔다)
                on_carc = p.carcass[ey, ex] > 0.05
                free = self.hold[eaters] <= 0.0
                take = np.where(on_carc & free, np.minimum(p.carcass[ey, ex], cfg.bite_flesh * self.hp[eaters]), 0.0)
                p.carcass[ey, ex] -= take
                amt = np.where(on_carc | ~free, 0.0, np.minimum(p.plant[ey, ex], cfg.bite * body[eaters]))  # 몸이 크면 한 입도 크다
                pg = p.gene[ey, ex]
                kind = np.clip(pg[:, 6].astype(np.int64), 0, N_TOX - 1)
                ripe = np.clip(p.plant[ey, ex], 0.0, 1.0) ** cfg.ripe_curve  # 덜 자란 풀은 싱겁다: 한 입의 값이 그 칸의 풀이 찬 정도에 비례한다 (뜯기 전의 양)
                p.plant[ey, ex] -= amt
                self.energy[eaters] -= cfg.cost_mouth
                gc, gp = take > 0.0, amt > 0.0
                c = eaters[gc]  # 주검을 문 주민: 썩은 만큼 말리는 독이 따라온다
                self.hold[c], self.hold_kind[c], self.hold_rot[c] = take[gc], 3, p.rot[ey, ex][gc]
                self.hold_tox[c, 2] = take[gc] / FLESH * p.rot[ey, ex][gc] * cfg.rot_tox
                g = eaters[gp]  # 풀을 뜯은 주민: 그 풀의 독이 따라온다
                self.hold[g], self.hold_kind[g], self.hold_ripe[g] = amt[gp], 1, ripe[gp]
                self.hold_tox[g, kind[gp]] = amt[gp] * np.clip(pg[:, 5], 0.0, 1.0)[gp] * cfg.plant_tox
                st["mouth_hit"] = int((amt > 0.01).sum())
            # 물기: 바로 앞 칸의 주민을 문다. 뜯어낸 살이 곧 먹이다.
            hurt_bite = np.zeros(self.n)
            biters = np.flatnonzero(action == A_BITE)
            if len(biters):
                self.energy[biters] -= cfg.cost_bite * body[biters]
                occ2 = self._occupancy()
                f = self.face[biters]
                target = occ2[(self.y[biters] + DIRS[f, 1]) % H, (self.x[biters] + DIRS[f, 0]) % W]
                hit = target >= 0
                bi, tg = biters[hit], target[hit]
                if len(bi):
                    tear = cfg.bite_flesh * self.hp[bi] * (1.0 - cfg.weak_slow * self.weak[bi]) * numb[bi]
                    np.add.at(hurt_bite, tg, tear)
                    got = tear * np.minimum(1.0, self.hp[tg] / hurt_bite[tg])  # 여럿이 물면 있는 살을 나눠 갖는다
                    hurt_bite = np.minimum(hurt_bite, self.hp)
                    # 뜯긴 살에는 물린 몸의 독이 그만큼 딸려 나온다. 빈 입이면 입에 들고, 입이 차 있으면 물린 주민의 칸에 떨어진다.
                    gone = hurt_bite / np.maximum(self.hp, 1e-9)
                    free = self.hold[bi] <= 0.0
                    h = bi[free]
                    self.hold[h], self.hold_kind[h], self.hold_rot[h] = got[free], 2, 0.0
                    self.hold_tox[h] = self.tox[tg[free]] * (got[free] / np.maximum(self.hp[tg[free]], 1e-9))[:, None]
                    self._drop_flesh(self.y[tg[~free]], self.x[tg[~free]], got[~free], np.zeros(int((~free).sum())))
                    self.tox *= (1.0 - gone)[:, None]
                    self.hp -= hurt_bite
                    st["bite_hits"] = len(bi)
                    st["torn"] = float(got.sum())
            self.bitten = hurt_bite > 0
            # 뱉기: 입에 든 것을 발밑에 내려놓는다
            spit = np.flatnonzero((action == A_SPIT) & (self.hold > 0.0))
            st["spat"] = len(spit)
            self._drop_hold(spit)
            # 삼킴: 입에 든 것이 몸으로 들어온다 (이 턴에 문 것도). 따라온 독도 같이 들어온다.
            sw = np.flatnonzero(self.swallow & (self.hold > 0.0))
            if len(sw):
                amt, k = self.hold[sw], self.hold_kind[sw]
                pl = k == 1
                e_pl = amt * self.hold_ripe[sw] * cfg.plant_energy * eff_plant[sw]
                e_fl = amt * cfg.flesh_energy * cfg.meat_back * eff_meat[sw]
                self.energy[sw] += np.where(pl, e_pl, e_fl)
                self.meat[sw] += np.where(pl, 0.0, e_fl)
                self.gut[sw] += np.where(pl, amt * p.cfg.nutr_body, 0.0)
                self.wet[sw] = np.minimum(1.0, self.wet[sw] + np.where(pl, amt * self.hold_ripe[sw] * cfg.plant_water, 0.0))  # 물기도 같은 곡선
                self.tox[sw] += self.hold_tox[sw]
                st["ate"], st["flesh_eaten"], st["carrion"] = float(amt[pl].sum()), float(amt[k == 2].sum()), float(amt[k == 3].sum())
                st["swallowed"] = len(sw)
                self.hold[sw], self.hold_kind[sw], self.hold_ripe[sw], self.hold_rot[sw], self.hold_tox[sw] = 0.0, 0, 0.0, 0.0, 0.0
            st["holding"] = int((self.hold > 0.0).sum())
            np.minimum(self.energy, cfg.max_energy * body, out=self.energy)

            # 목마름과 물에 빠짐: 살이 깎인다
            hot = 1.0 + np.clip(p.temp[self.y, self.x] - 20.0, 0.0, None) / 15.0
            # 독: 몸에 든 만큼 해를 입고, 턴마다 빠진다 (내성이 높을수록 빨리)
            conc = self.tox / np.maximum(body, 1e-9)[:, None]
            hurt_tox = cfg.tox_flesh * self.hp * np.clip(conc[:, 0], 0.0, 5.0)
            self.hp -= hurt_tox
            self.tox *= 1.0 - np.clip(cfg.tox_clear * (1.0 + cfg.tol_gain * tol), 0.0, 1.0)
            self.wet = np.clip(self.wet - cfg.thirst * hot * (1.0 + cfg.heat_thirst * heat) - cfg.tox_dry * conc[:, 2], 0.0, 1.0)
            hurt_temp = cfg.temp_hurt * self.hp * (np.clip(cold - 1.0, 0.0, None) + np.clip(heat - 1.0, 0.0, None))
            self.hp -= hurt_temp
            hurt_dry = np.where(self.wet <= 0.0, cfg.dry * self.hp, 0.0)
            here = depth[self.y, self.x]
            deep = here > legs
            hurt_drown = np.where(deep, cfg.drown * self.hp * (1.0 - swim) ** 2, 0.0)
            self.hp -= hurt_dry + hurt_drown
            # 물속에서는 몸에 밴 냄새가 씻기고 (살 냄새도), 뭍에서는 다시 밴다
            wet_now = here > 0.05
            self.reek = np.where(wet_now, self.reek - cfg.wash * (self.reek - cfg.wash_floor), np.minimum(self.reek + 1.0 / cfg.reek, 1.0))
            self.meat = np.where(wet_now, self.meat * (1.0 - cfg.wash), self.meat)
            st["in_deep"] = int(deep.sum())
            st["in_water"] = int((here > 0.05).sum())

            # 성장: 에너지에 여유가 있으면 살을 만든다 (다 자란 크기까지)
            if cfg.body_mode:
                full = FLESH * self.genome[:, G_SIZE]
                spare = np.clip(self.energy - cfg.grow_when * cfg.max_energy * body, 0.0, None)
                add = np.minimum(np.minimum(cfg.grow * body, np.clip(full - self.hp, 0.0, None)), spare / cfg.flesh_energy)
                self.hp += add
                self.frame = np.maximum(self.frame, self.hp)
                self.energy -= add * cfg.flesh_energy

            # 번식 (혼자, 옆의 빈 땅에)
            parents = np.flatnonzero((action == A_REPRO) & (self.energy > cfg.cost_repro))
            if len(parents):
                self.energy[parents] -= cfg.cost_repro
                d = self.rng.integers(0, 8, size=len(parents))
                tx = (self.x[parents] + DIRS[d, 0]) % W
                ty = (self.y[parents] + DIRS[d, 1]) % H
                occ = self._occupancy()
                ok = occ[ty, tx] < 0  # 빈 칸이면 어디든 낳는다. 바다와 깊은 물에도 (헤엄 못 치는 새끼는 몸의 규칙대로 빠진다)
                if ok.any():
                    winners, cells = self._resolve(parents[ok], (ty * W + tx)[ok])
                    parent = self.genome[winners]
                    rare = getattr(cfg, "mut_rate_brain", 0.0) > 0.0
                    noise = self.rng.standard_normal((len(winners), N_PARAMS)) * cfg.mut_sigma
                    if rare:  # 뇌: 숫자 몇 개만 크게 바뀐다. 몸의 유전자는 아래에서 고른다
                        noise[:, :N_BRAIN] = (self.rng.random((len(winners), N_BRAIN)) < cfg.mut_rate_brain) * self.rng.standard_normal((len(winners), N_BRAIN)) * cfg.mut_brain
                    child = parent + noise.astype(np.float32)
                    if cfg.body_mode:
                        # 유전자 둘은 따로 변한다: 다 자란 크기는 비율로, 태어날 때의 크기는 더하기로
                        k = len(winners)
                        child[:, G_SIZE] = np.clip(self.genome[winners, G_SIZE] * np.exp(self.rng.standard_normal(k) * cfg.mut_size), 0.01, 100.0)
                        child[:, G_BABY] = np.clip(self.genome[winners, G_BABY] + self.rng.standard_normal(k) * cfg.mut_baby, 0.05, 0.9)
                        child[:, G_SPEED] = np.clip(self.genome[winners, G_SPEED] * np.exp(self.rng.standard_normal(k) * cfg.mut_speed), 0.2, 3.0)
                        child[:, G_NIGHT] = np.clip(self.genome[winners, G_NIGHT] + self.rng.standard_normal(k) * cfg.mut_night, 0.0, 1.0)
                        child[:, G_ABSORB] = np.clip(self.genome[winners, G_ABSORB] + self.rng.standard_normal(k) * cfg.mut_absorb, 0.0, 1.0)
                        child[:, G_HID] = np.clip(self.genome[winners, G_HID] + self.rng.standard_normal(k) * cfg.mut_hid, 1.0, float(N_HID))
                        child[:, G_MEMO] = np.clip(self.genome[winners, G_MEMO] + self.rng.standard_normal(k) * cfg.mut_memo, 0.0, float(N_MEMO))
                        child[:, G_DIET] = np.clip(self.genome[winners, G_DIET] + self.rng.standard_normal(k) * cfg.mut_diet, 0.0, 1.0)
                        child[:, G_TOL : G_TOL + N_TOX] = np.clip(self.genome[winners, G_TOL : G_TOL + N_TOX] + self.rng.standard_normal((k, N_TOX)) * cfg.mut_tol, 0.0, 1.0)
                        child[:, G_FUR] = np.clip(self.genome[winners, G_FUR] + self.rng.standard_normal(k) * cfg.mut_fur, 0.0, 2.0)
                        child[:, G_NOSE] = np.clip(self.genome[winners, G_NOSE] * np.exp(self.rng.standard_normal(k) * cfg.mut_nose), 0.01, 3.0)
                        child[:, G_SCENT] = np.clip(self.genome[winners, G_SCENT] * np.exp(self.rng.standard_normal(k) * cfg.mut_scent), 0.05, 3.0)
                        child[:, G_FOV] = np.clip(self.genome[winners, G_FOV] + self.rng.standard_normal(k) * cfg.mut_fov, cfg.fov_min, 360.0)
                        child[:, G_SWIM] = np.clip(self.genome[winners, G_SWIM] + self.rng.standard_normal(k) * cfg.mut_swim, 0.0, 1.0)
                    if rare:  # 몸의 유전자: 뽑힌 것만 바뀌고 나머지는 부모 그대로
                        hit = self.rng.random((len(winners), N_PARAMS - N_BRAIN)) < cfg.mut_rate_body
                        child[:, N_BRAIN:] = np.where(hit, child[:, N_BRAIN:], parent[:, N_BRAIN:])
                    fixed = self._fixed_genes()
                    if fixed:  # 진화하지 않게 둔 유전자는 어미의 값을 그대로 받는다 (난수는 전과 똑같이 뽑은 뒤라 다른 유전자의 결과는 달라지지 않는다)
                        child[:, fixed] = parent[:, fixed]
                    if cfg.body_mode:
                        flesh = FLESH * child[:, G_SIZE] * child[:, G_BABY]  # 새끼의 몸은 어미의 살에서 나온다
                        can = self.hp[winners] - flesh >= cfg.lean_die * self.frame[winners]  # 낳고 남는 몸이 죽는 선 위여야 한다
                        st["repro_weak"] = int((~can).sum())
                        # 덜 자란 몸과 낳고 아직 약한 몸은 낳지 못한다 (골랐으면 에너지는 든다)
                        small = self.hp[winners] < getattr(cfg, "repro_grown", 0.0) * FLESH * self.genome[winners, G_SIZE]
                        tired = self.weak[winners] > 1e-9
                        st["repro_small"], st["repro_tired"] = int((can & small).sum()), int((can & ~small & tired).sum())
                        can &= ~small & ~tired
                        winners, cells, child, flesh = winners[can], cells[can], child[can], flesh[can]
                        self.hp[winners] -= flesh
                        self.weak[winners] = 1.0
                        tank = cfg.max_energy * flesh / FLESH
                        give = np.minimum(self.energy[winners] * cfg.child_frac, tank)
                    else:
                        flesh = np.full(len(winners), FLESH)
                        give = self.energy[winners] * cfg.child_frac
                    self.energy[winners] -= give
                    if len(winners):
                        self._append(cells % W, cells // W, give, self.gen[winners] + 1, child, flesh)
                    st["births"] = len(winners)

            # 양분을 발밑에 조금씩 흘린다
            out = self.gut * cfg.drop
            self.gut -= out
            np.add.at(p.nutr, (self.y, self.x), out)

            # 죽음: 몸에 남은 양분은 그 자리의 흙으로
            if cfg.body_mode:
                # 에너지가 바닥나면 제 살을 태워 버틴다. 태어날 때의 절반 밑으로 줄면 죽는다.
                short = np.clip(-self.energy, 0.0, None)
                burn = short / (cfg.flesh_energy * cfg.burn_back)  # 태운 살은 만들 때 쓴 에너지를 다 돌려주지 않는다
                self.hp -= burn
                self.energy = np.maximum(self.energy, 0.0)
                starved = self.hp < cfg.lean_die * self.frame
                # 무엇 때문에 죽었나: 이번 스텝에 살을 가장 많이 깎은 것
                pad = self.n - len(hurt_dry)  # 이번 스텝에 태어난 새끼의 몫
                hurt_dry, hurt_drown, hurt_bite = np.pad(hurt_dry, (0, pad)), np.pad(hurt_drown, (0, pad)), np.pad(hurt_bite, (0, pad))
                hurt_temp = np.pad(hurt_temp, (0, pad))
                st["deaths_temp"] = int((starved & (hurt_temp > 0) & (hurt_temp >= hurt_bite) & (hurt_temp >= hurt_drown) & (hurt_temp >= hurt_dry) & (hurt_temp >= burn)).sum())
                hurt_tox = np.pad(hurt_tox, (0, pad))
                st["deaths_tox"] = int((starved & (hurt_tox > 0) & (hurt_tox >= hurt_bite) & (hurt_tox >= hurt_drown) & (hurt_tox >= hurt_dry) & (hurt_tox >= burn)).sum())
                why_bite = starved & (hurt_bite > 0) & (hurt_bite >= hurt_drown) & (hurt_bite >= hurt_dry) & (hurt_bite >= burn)
                st["deaths_bitten"] = int(why_bite.sum())
                why_drown = starved & (hurt_drown > 0) & (hurt_drown >= hurt_dry) & (hurt_drown >= burn)
                why_dry = starved & ~why_drown & (hurt_dry > 0) & (hurt_dry >= burn)
                st["deaths_drown"] = int((why_drown & ~why_bite).sum())
                st["deaths_thirst"] = int((why_dry & ~why_bite).sum())
            else:
                starved = self.energy <= 0
            old = (self.age >= cfg.max_age) & ~starved
            st["deaths_starve"] = int(starved.sum())
            st["deaths_age"] = int(old.sum())
            dead = starved | old
            if dead.any():
                st["age_at_death"] = int(self.age[dead].sum())
                np.add.at(p.nutr, (self.y[dead], self.x[dead]), self.gut[dead])
                self._drop_hold(np.flatnonzero(dead))  # 입에 물고 있던 것도 그 자리에 떨어진다
                # 죽은 몸의 살은 그 칸에 주검으로 남는다 (이미 있던 주검과 섞이면 그만큼 덜 썩은 것이 된다)
                left = np.clip(self.hp[dead], 0.0, None)
                before = p.carcass[self.y[dead], self.x[dead]] * p.rot[self.y[dead], self.x[dead]]
                np.add.at(p.carcass, (self.y[dead], self.x[dead]), left)
                p.rot[self.y[dead], self.x[dead]] = before / np.maximum(p.carcass[self.y[dead], self.x[dead]], 1e-9)
                keep = ~dead
                for name in ("ids", "x", "y", "energy", "gut", "hp", "hp0", "wet", "frame", "weak", "bitten", "meat", "reek", "tox", "memo", "hold", "hold_kind", "hold_ripe", "hold_rot", "hold_tox", "swallow", "walk", "face", "age", "gen", "last_action", "last_mind"):
                    setattr(self, name, getattr(self, name)[keep])
                self._keep_genomes(keep)
            # (1을 넘는 양분은 세계 쪽이 깊은 바다의 통으로 걷어 간다. 여기서 자르면 사라진다)

        # 주검은 썩으면서 조금씩 흙으로 돌아간다
        # 주검이 있는 칸만 계산한다 (없는 칸은 계산해도 값이 그대로다: 주검 0, 썩은 정도 0, 양분 그대로).
        # 주검을 다 먹어 치운 칸에는 썩은 정도가 남아 있으니 그 칸도 넣는다 (여기서 0이 된다).
        ys, xs = np.nonzero((p.carcass != 0) | (p.rot != 0))
        if len(ys):
            left = p.carcass[ys, xs]
            gone = left * cfg.rot_away
            left = left - gone
            p.nutr[ys, xs] = p.nutr[ys, xs] + gone / FLESH * 0.05  # 그 칸의 양분으로 돌아간다 (깊은 바다 칸에 떨어진 것은 세계 쪽에서 깊은 바다의 통으로 모은다)
            r = p.rot[ys, xs]
            r = r + (1.0 - r) / cfg.rot_time
            tiny = left < 0.05
            left[tiny] = 0.0
            r[tiny] = 0.0
            p.carcass[ys, xs] = left
            p.rot[ys, xs] = r

        if self.seeding and self.n >= cfg.seed_off * cfg.min_pop:
            self.seeding = False  # 자립했다. 이제부터는 멸종하면 멸종이다.
            self.seed_off_step = self.step_count
        cap = getattr(cfg, "seed_years", 0.0)
        if self.seeding and cap > 0 and self.step_count >= cap * p.cfg.year:
            self.seeding = False  # 한도에 닿았다. 붙지 못한 세계는 이제 채워주지 않는다
            self.seed_cap_step = self.step_count
        if cfg.min_pop > 0 and self.seeding and self.n < cfg.min_pop:
            st["spawned"] = self._spawn_random(cfg.min_pop - self.n)

        self.step_count += 1
        st.update(pop=self.n, mean_gen=float(self.gen.mean()) if self.n else 0.0, max_gen=int(self.gen.max()) if self.n else 0)
        for name, c in zip(ACTION_NAMES, counts):
            st[name] = int(c)
        return st
