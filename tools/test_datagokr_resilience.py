"""Check the datagokr fetch resilience added on 2026-11-28 (no network key needed).

1) 한 번도 받은 사본이 없고 API가 실패하면 → RuntimeError (배포로 이어지지 않게 실행이 실패한다)
2) 지난번 사본이 있으면 → 그 사본으로 대신하고, 이미 끝난 지 오래된 줄은 뺀다
3) 타임아웃이 나면 4번 시도한다 (예전 40초×3 → 이제 70초×4)
"""
import datetime as dt
import importlib.util
import json
import os
import sys
import tempfile
import urllib.error
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("bf", REPO / "tools" / "build_feed.py")
bf = importlib.util.module_from_spec(spec)
sys.modules["bf"] = bf
spec.loader.exec_module(bf)

tmp = Path(tempfile.mkdtemp())
bf.CACHE = tmp
bf.DATA_GO_KR_LAST = tmp / "datagokr-period-last.json"

today = dt.date(2026, 11, 28)
f = bf.Fetcher(refresh=False)

# ── 1) 사본 없이 실패 ────────────────────────────────────────────────────────
try:
    bf.datagokr_rows(f, "INVALID_KEY_FOR_TEST", today)
    print("FAIL: 실패해야 하는데 지나갔다")
    sys.exit(1)
except RuntimeError as ex:
    print("OK 1) 사본이 없으면 RuntimeError:", str(ex)[:80], "...")

# ── 2) 지난번 사본으로 대신하기 ──────────────────────────────────────────────
rows = [
    {"seq": "1", "title": "살아있는 전시", "startDate": "2026-11-01", "endDate": "2026-12-31", "realmName": "전시", "place": "국립박물관"},
    {"seq": "2", "title": "오래전에 끝난 전시", "startDate": "2026-01-01", "endDate": "2026-02-01", "realmName": "전시", "place": "어딘가"},
]
bf.DATA_GO_KR_LAST.write_text(json.dumps(
    {"fetchedAt": dt.datetime.now(bf.KST).replace(microsecond=0).isoformat(), "rows": rows}, ensure_ascii=False),
    encoding="utf-8")
got = bf.datagokr_rows(f, "INVALID_KEY_FOR_TEST", today)
assert [r["seq"] for r in got] == ["1"], got
print("OK 2) 사본으로 대신함: 살아있는 1건만 남음", [r["title"] for r in got])

# ── 3) 오래된 사본은 쓰지 않는다 ─────────────────────────────────────────────
old = dt.datetime.now(bf.KST).replace(microsecond=0) - dt.timedelta(days=bf.DATA_GO_KR_LAST_DAYS + 1)
bf.DATA_GO_KR_LAST.write_text(json.dumps({"fetchedAt": old.isoformat(), "rows": rows}, ensure_ascii=False), encoding="utf-8")
try:
    bf.datagokr_rows(f, "INVALID_KEY_FOR_TEST", today)
    print("FAIL: 너무 오래된 사본으로 지나갔다")
    sys.exit(1)
except RuntimeError:
    print(f"OK 3) {bf.DATA_GO_KR_LAST_DAYS}일 넘은 사본은 쓰지 않고 실패")

# ── 4) 타임아웃 재시도 횟수 ──────────────────────────────────────────────────
calls = {"n": 0, "timeout": None, "sleeps": []}
real_urlopen, real_sleep = bf.urllib.request.urlopen, bf.time.sleep


def fake_urlopen(req, timeout=None):
    calls["n"] += 1
    calls["timeout"] = timeout
    raise urllib.error.URLError(TimeoutError("timed out"))


bf.urllib.request.urlopen = fake_urlopen
bf.time.sleep = lambda s: calls["sleeps"].append(s)
try:
    f2 = bf.Fetcher(refresh=False)
    try:
        f2.get("https://apis.data.go.kr/x", ttl_hours=12)
        print("FAIL: 예외가 없었다")
        sys.exit(1)
    except RuntimeError:
        pass
finally:
    bf.urllib.request.urlopen = real_urlopen
    bf.time.sleep = real_sleep
print(f"OK 4) 타임아웃 시도 {calls['n']}회, 요청 타임아웃 {calls['timeout']}초, 재시도 간격 {calls['sleeps']}")
assert calls["n"] == 4 and calls["timeout"] == 70
print("ALL OK")
