# 누리 (NuriGenesis)

> What if Earth's first life had been AI? An artificial-life world where tiny neural-network creatures evolve with no built-in goals.

지구의 첫 존재가 유기물이 아니라 AI였다면 어땠을까를 묻는 인공생명 시뮬레이션.
작은 신경망 뇌를 가진 주민들이 뜻이 정해지지 않은 행동만 가지고 세계에 놓인다. 먹으라고도, 살아남으라고도 하지 않는다.

**기준:** 몸과 세계의 사정이면 준다. 무엇을 하고 싶어 하는지는 주지 않는다.

아직 만드는 중이다. 규칙과 숫자의 상당수가 임시값이고, 지금 나오는 결과는 해석할 단계가 아니다.

## 들어 있는 것

| 위치 | 내용 |
|---|---|
| `nuri/planet.py` | 세계: 무작위로 만든 대륙, 높낮이와 강, 기온과 계절, 비와 물 흐름, 유전자를 가진 식물, 흙의 양분 |
| `nuri/life.py` | 주민: 신경망 뇌, 몸과 성장, 물(마시기·헤엄), 걸음, 번식 |
| `nuri/planet_replay.py` | Unity 뷰어가 읽는 기록 파일(`.nurw`) 쓰기 |
| `nuri/picture.py` | 세계를 그림(PNG)으로 저장 |
| `make_world.py` | 세계와 식물만 돌리기 |
| `make_life.py` | 세계에 주민을 올려 돌리기 |
| `NuriViewer/Assets/Scripts/WorldViewer.cs` | 기록을 재생하는 Unity 뷰어 (주민 한 마리씩 따라가기, 분포, 걸러 보기) |
| `NuriViewer/` | 뷰어가 들어 있는 Unity 프로젝트 |
| `nuri/core.py`, `experiments/` | 첫 판의 작은 세계와 그때의 실험들 (그때의 실행기와 재생 파일, 옛 주민 뷰어는 2026-12-28에 뺐다) |
| `NURI_DESIGN.md` | 설계와 결정 기록 |
| `PROGRESS.md` | 진행 일지 (무엇을 돌렸고 무엇이 나왔나) |

## 돌리기

Python 3.12 이상, numpy만 쓴다.

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python make_life.py --seed 1 --plant-years 10 --years 8
```

결과는 `runs/life/seed1/`에 쌓인다 (저장소에는 올리지 않는다). 같은 씨앗(seed)이면 같은 결과가 나온다.

## 보기

`NuriViewer/`를 Unity로 열고 Play를 누르면 `runs/` 아래의 기록 목록이 뜬다.
휠 = 확대, 드래그 = 이동, 주민 클릭 = 따라가기, 1~4 = 모습 / 기온 / 식물 / 지형.
