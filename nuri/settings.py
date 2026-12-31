"""설정 파일 (TOML). 판 하나에 파일 하나.

맨 위 묶음은 넷이다.

    run     make_life.py의 옵션 (케이스, 세계의 크기, 주민 수, 햇수 ...)
    world   nuri/planet.py의 PlanetConfig
    life    nuri/life.py의 LifeConfig
    genes   이것도 LifeConfig. 유전자마다 딸린 숫자를 따로 모은 것

2026-12-30 전에는 맨 위 묶음의 이름이 한글이었다 ("실행", "세계", "주민", "유전자"). 그때 적힌 파일도 읽는다.

그 아래 묶음의 이름 (eating, mutation ...)은 사람이 보기 좋게 나눈 것일 뿐이라 읽을 때는 보지 않는다.
파일에 없는 값은 코드의 기본값을 쓴다. 모르는 이름이 있으면 멈춘다.
"""

import dataclasses
import inspect
import json
import re
import tomllib
from pathlib import Path

from nuri import lang
from nuri.lang import T

NAMES = {"run": "run", "world": "planet", "life": "life", "genes": "life"}
OLD_NAMES = {"실행": "run", "세계": "world", "주민": "life", "유전자": "genes"}  # 옛 파일과 docs/설정_목록.md의 제목
TOPS = {**NAMES, **{k: NAMES[v] for k, v in OLD_NAMES.items()}}
CATALOG = Path(__file__).resolve().parent.parent / "docs" / "설정_목록.md"

# 아래 묶음의 이름: docs/설정_목록.md의 제목 → 파일에 적는 이름 (읽을 때는 보지 않는다. 여기 없는 제목은 그대로 적는다)
GROUP_NAMES = {
    "세계의 크기와 시간": "size_and_time",
    "기온": "temperature",
    "비와 물": "rain_and_water",
    "식물이 자라고 죽기": "plant_growth_and_death",
    "식물의 씨와 퍼지기": "plant_seeds_and_spread",
    "처음 식물과 식물의 변이": "first_plants_and_plant_mutation",
    "바다와 양분의 고리": "sea_and_nutrient_cycle",
    "주민 전반과 창세 보충": "general_and_genesis_refill",
    "행동에 드는 에너지": "action_costs",
    "먹기": "eating",
    "주검과 독": "carcass_and_poison",
    "몸과 성장": "body_and_growth",
    "번식": "reproduction",
    "변이": "mutation",
    "물과 지형": "water_and_terrain",
    "냄새": "smell",
    "추위와 더위": "cold_and_heat",
    "다 자란 크기 (치수)": "adult_size",
    "태어날 때 크기 (치수)": "birth_size",
    "속도 (치수)": "speed",
    "시야각 (치수)": "field_of_view",
    "후각 (치수)": "smell_range",
    "몸 냄새의 세기 (기능)": "body_odor",
    "식성 (기능)": "diet",
    "가운데 층 칸 수 (치수)": "hidden_size",
    "헤엄 (기능)": "swimming",
    "털 (기능)": "fur",
    "밤눈 (기능)": "night_vision",
    "흡수 (기능)": "absorption",
    "독 내성 (셋) (기능)": "poison_resistance",
    "메모 칸 수 (기능)": "memory_slots",
    "무늬 (넷) (기능)": "pattern",
    "그 밖": "other",
}

# 실행 묶음이 정하는 것. 세계와 주민 쪽에 같은 값을 또 적지 않는다.
RUN_OWNS = {"planet": ("seed", "width", "height", "island"), "life": ("seed", "init_pop", "min_pop", "body_mode")}
# 실행 묶음에 적지 않는 것 (어디에 쓰고 어디서 잇는지는 그때그때 다르다)
RUN_SKIP = ("config", "set", "out", "name", "resume", "plant_energy", "cont")
# 실행 묶음의 뜻 (한국어, 영어). 세계와 주민의 뜻은 docs/설정_목록.md에 있다
RUN_NOTES = {
    "years": ("주민을 올린 뒤 돌릴 햇수. 0이면 끝을 정하지 않는다 (시험으로 짧게 돌릴 때는 명령줄에 --years 40)", "Years to run after residents are placed. 0 = no end (for a short test, pass --years 40 on the command line)"),
    "recent_gb": ("최근 기록을 이만큼만 둔다 (GB). 넘으면 오래된 조각부터 지운다", "Keep only this much of the recent recording (GB). Beyond that, the oldest pieces are deleted first"),
    "sample_every": ("이 햇수마다 표본을 남긴다 (표본은 지우지 않는다)", "Keep a sample every this many years (samples are never deleted)"),
    "sample_years": ("표본 하나의 길이 (해)", "Length of one sample (years)"),
    "stats_years": ("반 해 통계를 이 햇수마다 새 파일로 나눠 적는다 (stats/y000000.jsonl, y001000.jsonl ...)", "Half-year statistics start a new file every this many years (stats/y000000.jsonl, y001000.jsonl ...)"),
}
HEAD = (
    ("누리 설정 파일", "Nuri settings file"),
    ("이름 위의 줄이 그 값의 뜻이다. 지운 값은 코드의 기본값으로 돈다.", "The line above each name says what the value means. A value you delete runs on the code's default."),
    ("쓰는 법: python make_life.py --config 이_파일", "How to use: python make_life.py --config this_file"),
)


def _say(pair, lang_code=None) -> str:
    """(한국어, 영어) 가운데 하나. 영어가 비어 있으면 한국어."""
    ko, en = pair
    return ko if (lang_code or lang.LANG) == "ko" or not en else en


def load(path) -> dict:
    """설정 파일을 읽어 {"run": {...}, "planet": {...}, "life": {...}}로 돌려준다."""
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    got = {"run": {}, "planet": {}, "life": {}}

    def walk(node, kind, where):
        for k, v in node.items():
            if isinstance(v, dict):
                walk(v, kind, f"{where}.{k}")
            elif k in got[kind]:
                raise SystemExit(T(f"설정 파일에 같은 이름이 두 번 있다: {k} ({where})", f"The settings file has the same name twice: {k} ({where})"))
            else:
                got[kind][k] = v

    for top, node in data.items():
        if top not in TOPS or not isinstance(node, dict):
            raise SystemExit(T(f"설정 파일의 맨 위 묶음은 {', '.join(NAMES)} 가운데 하나여야 한다: {top}", f"The top-level groups of a settings file must be one of {', '.join(NAMES)}: {top}"))
        walk(node, TOPS[top], top)
    return got


def apply(cfg, values: dict, what: str) -> None:
    """읽은 값을 설정에 덮어쓴다. 그런 이름이 없으면 멈춘다."""
    for k, v in values.items():
        if not hasattr(cfg, k):
            raise SystemExit(T(f"그런 {what} 설정은 없다: {k}", f"No such {what} setting: {k}"))
        old = getattr(cfg, k)
        if isinstance(old, tuple):
            v = tuple(float(x) for x in v)
        elif isinstance(old, bool):
            v = bool(v)
        elif isinstance(old, int):
            v = int(v)
        elif isinstance(old, float):
            v = float(v)
        setattr(cfg, k, v)


def differences(cfg, values: dict) -> list:
    """이미 만들어 둔 세계를 가져다 쓸 때: 파일의 값과 다른 것을 알려 준다 (덮어쓰지 않는다)."""
    out = []
    for k, v in values.items():
        if hasattr(cfg, k):
            old = getattr(cfg, k)
            same = tuple(old) == tuple(v) if isinstance(old, tuple) else float(old) == float(v)
            if not same:
                out.append(T(f"{k}: 파일 {v}, 세계 {old}", f"{k}: file {v}, world {old}"))
    return out


def _catalog() -> dict:
    """docs/설정_목록.md에서 분류와 뜻을 읽는다: {(종류, 이름): (맨 위 묶음, 묶음, (뜻, 영어 뜻))}"""
    found = {}
    if not CATALOG.exists():
        return found
    top, group = "", ""
    for line in CATALOG.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            top = line[3:].strip()
        elif line.startswith("### "):
            group = line[4:].strip()
        elif line.startswith("| `") and top in TOPS:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            name = cells[0].strip("`")
            found.setdefault((TOPS[top], name), (top, group, (cells[2] if len(cells) > 2 else "", cells[4] if len(cells) > 4 else "")))
    return found


def _source_notes(cls) -> dict:
    """코드에서 설정 옆에 적어 둔 주석"""
    notes = {}
    for line in inspect.getsource(cls).splitlines():
        m = re.match(r"\s+(\w+)\s*:[^#]*#\s*(.+)$", line)
        if m:
            notes[m.group(1)] = m.group(2).strip()
    return notes


def _value(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (tuple, list)):
        return "[" + ", ".join(_value(x) for x in v) + "]"
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    return repr(v)


def dump(path, pcfg, lcfg, run: dict, title: str = "") -> None:
    """지금의 설정을 전부 파일로 적는다. 분류와 뜻은 docs/설정_목록.md에서, 거기 없으면 코드의 주석에서 가져온다."""
    cat = _catalog()
    lines = ["# " + _say(HEAD[0]) + (f": {title}" if title else ""), "# " + _say(HEAD[1]), "# " + _say(HEAD[2]), ""]
    lines.append("[run]")
    for k, v in run.items():
        if k not in RUN_SKIP and v is not None:
            if k in RUN_NOTES:
                lines.append("# " + _say(RUN_NOTES[k]))
            lines.append(f"{k} = {_value(v)}")
    lines.append("")
    rank = {key: i for i, key in enumerate(cat)}  # 문서에 적힌 차례대로 적는다
    groups = {}
    for kind, cfg in (("planet", pcfg), ("life", lcfg)):
        notes = _source_notes(type(cfg))
        for f in dataclasses.fields(cfg):
            if f.name in RUN_OWNS[kind]:
                continue
            top, group, meaning = cat.get((kind, f.name), ("세계" if kind == "planet" else "주민", "그 밖", (notes.get(f.name, ""), "")))
            groups.setdefault((top, group), []).append((rank.get((kind, f.name), len(rank)), f.name, _say(meaning) or notes.get(f.name, ""), getattr(cfg, f.name)))
    for (top, group), items in sorted(groups.items(), key=lambda g: min(x[0] for x in g[1])):
        lines.append(f"[{OLD_NAMES.get(top, top)}.{GROUP_NAMES[group]}]" if group in GROUP_NAMES else f'[{OLD_NAMES.get(top, top)}."{group}"]')
        for _, name, meaning, v in sorted(items):
            if meaning:
                lines.append(f"# {meaning}")
            lines.append(f"{name} = {_value(v)}")
        lines.append("")
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def relabel(path, lang_code: str) -> int:
    """설정 파일의 설명 글 (# 줄)만 고른 말로 다시 적는다. 값과 차례는 그대로 둔다. 바꾼 줄 수를 돌려준다."""
    cat = _catalog()
    p = Path(path)
    lines = p.read_text(encoding="utf-8").splitlines()
    heads = {ko: i for i, (ko, en) in enumerate(HEAD)} | {en: i for i, (ko, en) in enumerate(HEAD)}
    kind, changed = "", 0
    for i, line in enumerate(lines):
        if i < 3 and line.startswith("# "):
            body, _, tail = line[2:].partition(": ")
            key = body if body in heads else line[2:]
            if key in heads:
                new = "# " + _say(HEAD[heads[key]], lang_code) + (f": {tail}" if key == body and tail else "")
                changed += new != line
                lines[i] = new
            continue
        m = re.match(r"\[([^.\]]+)", line)
        if m:
            kind = TOPS.get(m.group(1), "")
            continue
        m = re.match(r"(\w+) = ", line)
        if not m or i == 0 or not lines[i - 1].startswith("# "):
            continue
        pair = RUN_NOTES.get(m.group(1)) if kind == "run" else cat.get((kind, m.group(1)), ("", "", None))[2]
        if pair and _say(pair, lang_code):
            new = "# " + _say(pair, lang_code)
            changed += new != lines[i - 1]
            lines[i - 1] = new
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return changed


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 3 or sys.argv[2] not in ("ko", "en"):
        raise SystemExit(T("쓰는 법: python -m nuri.settings 설정_파일 ko|en  (설명 글만 그 말로 다시 적는다)", "Usage: python -m nuri.settings settings_file ko|en  (rewrites only the comment lines in that language)"))
    print(T(f"설명 글 {relabel(sys.argv[1], sys.argv[2])}줄을 바꿨다", f"Rewrote {relabel(sys.argv[1], sys.argv[2])} comment lines"))
