"""하루치 돌리기: 멈춰 있는 세상을 이어 돌리고, 정한 만큼 가면 저장하고 멈춘다. 바라면 컴퓨터도 끈다.

컴퓨터를 하루 종일 켜 두지 않고 세상을 조금씩 돌릴 때 쓴다 (예: 다른 기계가 정한 시간에 이 컴퓨터를 깨우고,
윈도우의 작업 스케줄러가 켜질 때 이 스크립트를 실행한다).

    python run_daily.py runs/세상이름                      (100해를 가면 멈춘다: 표본 하나)
    python run_daily.py runs/세상이름 --years 200
    python run_daily.py runs/세상이름 --hours 4             (해와 시간 가운데 먼저 닿는 쪽에서 멈춘다)
    python run_daily.py runs/세상이름 --shutdown            (다 저장한 뒤 컴퓨터를 끈다)

하는 일: make_life.py --continue 로 잇는다 → 기다린다 → 세상 폴더에 stop 파일을 만들어 멈추라고 알린다
→ 세상이 저장을 마치고 끝날 때까지 기다린다 → (--shutdown 이면) 컴퓨터를 끈다.

끄는 것은 조심해서 한다: 세상이 제대로 저장하고 끝났을 때만, 그리고 누가 이 컴퓨터를 쓰고 있지 않을 때만 끈다.
쓰고 있는지 알 수 없으면 끄지 않는다. 끄기 전에 60초를 준다 (그 사이에 `shutdown /a` 로 물릴 수 있다).

Runs one day's share of a paused world, saves, stops, and optionally shuts the computer down.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from nuri.lang import T

HERE = Path(__file__).resolve().parent


def last_year(world: Path) -> float | None:
    """통계의 마지막 줄에 적힌 해 (주민을 올린 뒤로 센 해). 없으면 None."""
    files = sorted((world / "stats").glob("y*.jsonl"))
    for f in reversed(files):
        lines = [line for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]
        if lines:
            return float(json.loads(lines[-1])["year"])
    return None


def someone_is_here(idle_minutes: float) -> tuple[bool, str]:
    """누가 이 컴퓨터를 쓰고 있는가. 알 수 없으면 쓰고 있다고 본다 (끄지 않는 쪽이 안전하다)."""
    if sys.platform != "win32":
        return True, T("윈도우가 아니라 알 수 없다", "cannot tell (not Windows)")
    try:  # 로그인한 사람이 있는가 (윈도우 Home 에는 quser 가 없어 wtsapi32 로 직접 묻는다)
        import ctypes
        from ctypes import wintypes

        class SessionInfo(ctypes.Structure):
            _fields_ = [("SessionId", wintypes.DWORD), ("pWinStationName", wintypes.LPWSTR), ("State", ctypes.c_int)]

        wts = ctypes.WinDLL("wtsapi32", use_last_error=True)
        wts.WTSEnumerateSessionsW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(SessionInfo)), ctypes.POINTER(wintypes.DWORD)]
        wts.WTSQuerySessionInformationW.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_int, ctypes.POINTER(wintypes.LPWSTR), ctypes.POINTER(wintypes.DWORD)]
        wts.WTSFreeMemory.argtypes = [ctypes.c_void_p]
        rows, count = ctypes.POINTER(SessionInfo)(), wintypes.DWORD()
        if not wts.WTSEnumerateSessionsW(None, 0, 1, ctypes.byref(rows), ctypes.byref(count)):
            raise OSError(ctypes.get_last_error(), "WTSEnumerateSessions")
        sessions = []
        for i in range(count.value):
            name, size = wintypes.LPWSTR(), wintypes.DWORD()
            if wts.WTSQuerySessionInformationW(None, rows[i].SessionId, 5, ctypes.byref(name), ctypes.byref(size)):  # 5 = 사용자 이름
                if name.value:
                    sessions.append(rows[i].SessionId)
                wts.WTSFreeMemory(name)
        wts.WTSFreeMemory(rows)
    except Exception as e:
        return True, T(f"로그인한 사람을 알아볼 수 없다 ({e})", f"cannot list logged-on users ({e})")
    if not sessions:
        return False, T("로그인한 사람이 없다", "nobody is logged on")
    try:  # 이 스크립트와 같은 화면에서 마지막으로 키보드·마우스를 만진 때
        class LastInput(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

        info = LastInput()
        info.cbSize = ctypes.sizeof(info)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
            raise OSError("GetLastInputInfo")
        idle = ((ctypes.windll.kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 60000.0
    except Exception as e:
        return True, T(f"로그인한 사람이 있고, 쉬고 있는지는 알 수 없다 ({e})", f"someone is logged on and idle time is unknown ({e})")
    mine = wintypes.DWORD()
    ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(mine))
    if mine.value not in sessions:  # 로그인 없이 스케줄러가 돌린 경우: 남의 화면의 키보드·마우스는 볼 수 없다
        return True, T("로그인한 사람이 있다 (이 스크립트는 다른 화면에서 돌아 쉬고 있는지 알 수 없다)", "someone is logged on (this script runs in another session, so idle time is unknown)")
    if idle < idle_minutes:
        return True, T(f"{idle:.0f}분 전에 키보드나 마우스를 만졌다", f"keyboard or mouse was used {idle:.0f} minutes ago")
    return False, T(f"로그인은 되어 있지만 {idle:.0f}분 동안 손대지 않았다", f"logged on but untouched for {idle:.0f} minutes")


def main() -> int:
    ap = argparse.ArgumentParser(description=T("멈춰 있는 세상을 하루치만 이어 돌리고 저장한 뒤 멈춘다", "Continue a paused world for one day's share, then save and stop"))
    ap.add_argument("world", help=T("세상 폴더 (pause.pkl 이 있는 곳)", "world folder (the one holding pause.pkl)"))
    ap.add_argument("--years", type=float, default=100.0, help=T("이만큼의 해를 가면 멈춘다 (0이면 해로는 멈추지 않는다)", "stop after this many years (0 = no limit by years)"))
    ap.add_argument("--hours", type=float, default=0.0, help=T("이만큼의 시간이 지나면 멈춘다 (0이면 시간으로는 멈추지 않는다)", "stop after this many hours (0 = no limit by time)"))
    ap.add_argument("--shutdown", action="store_true", help=T("다 저장한 뒤 컴퓨터를 끈다 (누가 쓰고 있으면 끄지 않는다)", "shut the computer down after saving (not if someone is using it)"))
    ap.add_argument("--idle-minutes", type=float, default=15.0, help=T("이만큼 손대지 않았으면 안 쓰는 것으로 본다", "treat the computer as unused after this many minutes without input"))
    ap.add_argument("--dry-shutdown", action="store_true", help=T("끄는 대신 끌지 말지만 적는다 (시험용)", "only log whether it would shut down (for testing)"))
    a = ap.parse_args()
    if a.years <= 0 and a.hours <= 0:
        raise SystemExit(T("--years 와 --hours 가운데 하나는 0보다 커야 한다", "one of --years and --hours must be above 0"))
    world = Path(a.world)
    log = world / "daily.log"

    def say(text: str) -> None:
        line = f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S}  {text}"
        print(line, flush=True)
        with open(log, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    if not (world / "pause.pkl").exists():
        raise SystemExit(T(f"이을 것이 없다 (pause.pkl 이 없다): {world}", f"Nothing to continue (no pause.pkl): {world}"))
    start_year = last_year(world) or 0.0  # 첫 반 해도 못 채운 세상은 통계가 아직 없다
    goal = start_year + a.years if a.years > 0 else None
    say(T(f"시작: {world} (지금 {start_year}해, 목표 {goal}해, 시간 한도 {a.hours or '없음'})", f"start: {world} (now year {start_year}, goal year {goal}, time limit {a.hours or 'none'})"))
    env = dict(os.environ, PYTHONPATH=str(HERE), PYTHONIOENCODING="utf-8")
    with open(world / "daily_run.log", "a", encoding="utf-8") as out:
        proc = subprocess.Popen([sys.executable, str(HERE / "make_life.py"), "--continue", str(world)], cwd=HERE, env=env, stdout=out, stderr=subprocess.STDOUT)
        began, asked = time.time(), False
        while proc.poll() is None:
            time.sleep(5)
            now = last_year(world)
            by_years = goal is not None and now is not None and now >= goal
            by_hours = a.hours > 0 and time.time() - began >= a.hours * 3600
            if (by_years or by_hours) and not asked:
                (world / "stop").write_text("run_daily", encoding="utf-8")  # 세상이 이 파일을 보면 그 턴까지를 저장하고 끝낸다
                asked = True
                say(T(f"멈추라고 알림 ({now}해, {'해' if by_years else '시간'}에 닿음)", f"asked it to stop (year {now}, reached the {'year' if by_years else 'time'} limit)"))
        code = proc.returncode
    saved = (world / "pause.pkl").exists()
    result = {}
    if (world / "result.json").exists():
        result = json.loads((world / "result.json").read_text(encoding="utf-8"))
    took = (time.time() - began) / 60
    say(T(f"끝: {last_year(world)}해, {took:.0f}분, 끝난 값 {code}, 결과 {result.get('outcome')}, 이을 수 있음 {saved}", f"done: year {last_year(world)}, {took:.0f} min, exit code {code}, outcome {result.get('outcome')}, can continue {saved}"))
    clean = code == 0 and (saved or result.get("outcome") == "extinct")
    if not clean:
        say(T("세상이 제대로 끝나지 않았다. 컴퓨터를 끄지 않는다", "the world did not end cleanly. Not shutting down"))
        return 1
    if a.shutdown or a.dry_shutdown:
        here, why = someone_is_here(a.idle_minutes)
        if here:
            say(T(f"끄지 않는다: {why}", f"not shutting down: {why}"))
        elif a.dry_shutdown:
            say(T(f"(시험) 여기서 껐을 것이다: {why}", f"(test) would shut down here: {why}"))
        else:
            say(T(f"60초 뒤에 끈다: {why}. 물리려면 shutdown /a", f"shutting down in 60 seconds: {why}. To cancel: shutdown /a"))
            subprocess.run(["shutdown", "/s", "/t", "60", "/c", "Nuri: run_daily finished"], check=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
