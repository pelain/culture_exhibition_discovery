#!/usr/bin/env python3
"""영어 이름 검토 결과(final.json)를 확인한다. 표준 라이브러리만 쓴다.

  python3 tools/check_names_final.py 2026-11-30
  python3 tools/check_names_final.py 2026-11-30 --daily-dir /tmp/x/daily   # 다른 폴더 (시험용)

tools/names/daily/<날짜>/raw.json 과 final.json 을 견주어 본다. 규칙은 tools/names/REVIEW_GUIDE.md.
오류가 하나라도 있으면 끝 상태 1, 파일이 없거나 인자가 틀리면 2, 문제없으면 0.
경고(WARN)는 끝 상태를 바꾸지 않는다 (사람이 한 번 더 보면 좋은 것).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
DAILY_DIR = HERE / "names" / "daily"
GLOSSARY = HERE / "names" / "glossary.json"

STATUSES = ("ok", "fixed", "added")
TOP_KEYS = {"date", "reviewedAt", "reviewer", "items"}
ITEM_KEYS = {"ko", "en", "status", "note"}
MAX_LEN = 150  # 넘으면 오류
WARN_LEN = 100  # 넘으면 경고
#: 이 말로 시작하는 note 가 있으면 용어집 말 검사를 경고로 낮춘다 (공식 영어 이름이 따로 있을 때).
GLOSSARY_EXCEPTION = "glossary-exception:"

#: 로마자로 남기는 우리말 (용어집 words 의 한국어). 한국어 이름에 이 말이 있으면 영어 이름에 용어집 영어의 첫 낱말
#: (또는 여기 적은 다른 허용 표현 가운데 하나)이 있어야 한다. 국가유산청 영문 명칭이 풀어 쓰는 말(고택 → Historic House 등)은 허용 표현에 넣었다.
#: 두 글자 말은 낱말 끝에 올 때만 본다 (서원아집도·유한지 같은 다른 말 속의 글자를 잘못 잡지 않도록).
#: 다른 낱말 속에 흔히 섞이는 짧은 말(피리·대금·정가·다도·관례 등)은 넣지 않는다.
KEEP_WORDS: dict[str, tuple[str, ...]] = {
    "판소리": (), "국악": ("Traditional Music", "Traditional Korean Music"), "탈춤": ("Mask Dance",), "사물놀이": (), "풍물": (),
    "농악": ("Farmers' Music", "Farmers’ Music"), "국궁": ("Korean Archery", "Traditional Archery"), "종묘제례악": (), "종묘제례": (),
    "향음주례": (), "석전대제": (), "한복": (), "한옥": (), "한지": ("Korean Paper",), "가야금": (), "거문고": (), "해금": (),
    "강강술래": (), "아리랑": (), "씨름": (), "택견": (), "단청": (), "종가": ("Head Family", "Head House"),
    "종갓집": ("Head Family", "Head House"), "고택": ("Historic House", "Old House", "House"), "종택": ("Head House", "Head Family"),
    "향교": (), "서원": (), "옹기": (), "괘불탱": (), "괘불도": (), "석빙고": ("Ice Storage",), "매병": (), "분청사기": (),
    "줄타기": (), "불천위제사": (),
}
#: 두 글자 말 가운데 낱말 앞에도 붙어 있어야 보는 것 (유한지 = 사람 이름).
WHOLE_WORD_ONLY = ("한지", "해금", "단청", "매병", "옹기")
#: 용어집 names 가운데 끝말이 이것인 고유 이름 (경복궁 → Gyeongbokgung Palace): 영어 이름에 앞부분(로마자)이 있어야 한다.
NAME_SUFFIXES = ("Palace", "Temple", "Gate", "Grotto", "Pagoda", "Fortress", "Shrine", "Tomb", "Village", "Pavilion", "Hall", "Observatory", "Altar")

_HANGUL = re.compile(r"[ᄀ-ᇿ㄰-㆏가-힯]")
#: 허용하는 글자: ASCII 인쇄 글자 + 라틴 글자(é ō ŏ ü 등) + 몇 가지 문장 부호. 한자·가나 등은 안 된다.
_ALLOWED = re.compile(r"^[\x20-\x7eÀ-ɏḀ-ỿ·°×‘’“”–—…]*$")
_QUOTE_PAIRS = {'"': '"', "'": "'", "“": "”", "‘": "’", "<": ">", "«": "»"}
_DIGITS = re.compile(r"\d+")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def protected_terms(glossary: dict) -> dict[str, tuple[str, ...]]:
    """한국어 → 영어 이름에 하나는 있어야 하는 표현들 (앞의 것이 용어집 로마자)."""
    out: dict[str, tuple[str, ...]] = {}
    words = dict((k, e) for k, e in glossary.get("words", []))
    for ko, alts in KEEP_WORDS.items():
        if ko in words:
            out[ko] = (words[ko].split(" (")[0].split()[0],) + alts
    for t in glossary.get("names", []):
        parts = t["en"].split()
        if len(t["ko"]) >= 3 and len(parts) >= 2 and parts[-1] in NAME_SUFFIXES:
            out[t["ko"]] = (t.get("bare") or " ".join(parts[:-1]),)
    return out


def _mentions(ko: str, term: str) -> bool:
    """한국어 이름에 [term] 이 그 말로 쓰였나. 두 글자 말은 낱말 끝에 올 때만 (WHOLE_WORD_ONLY 는 낱말 전체일 때만)."""
    start = ko.find(term)
    while start >= 0:
        end = start + len(term)
        after_ok = end >= len(ko) or not _HANGUL.match(ko[end])
        before_ok = start == 0 or not _HANGUL.match(ko[start - 1])
        if len(term) >= 3 or (after_ok and (term not in WHOLE_WORD_ONLY or before_ok)):
            return True
        start = ko.find(term, start + 1)
    return False


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except FileNotFoundError:
        return None, f"{path} 가 없다"
    except ValueError as e:
        return None, f"{path} 는 올바른 JSON 이 아니다: {e}"


def check_en(ko: str, en: str, terms: dict[str, tuple[str, ...]], note: str) -> tuple[list[str], list[str]]:
    """영어 이름 하나. (오류, 경고)."""
    errs, warns = [], []
    if not en.strip():
        return ["en 이 비었다"], []
    if en != en.strip():
        errs.append("앞뒤에 공백이 있다")
    if "  " in en:
        errs.append("공백이 두 칸 이어진다")
    if any(c in en for c in "\t\r\n"):
        errs.append("탭·줄바꿈이 있다")
    if _HANGUL.search(en):
        errs.append("한글이 남았다 (영어 이름에는 한글을 쓰지 않는다)")
    elif not _ALLOWED.match(en):
        bad = sorted({c for c in en if not _ALLOWED.match(c)})
        errs.append(f"쓸 수 없는 글자: {' '.join(bad)} (한자·가나·이모지 등은 안 된다)")
    if len(en) > MAX_LEN:
        errs.append(f"너무 길다 ({len(en)}자 > {MAX_LEN})")
    elif len(en) > WARN_LEN:
        warns.append(f"길다 ({len(en)}자). 줄일 수 있으면 줄인다")
    first, last = en[:1], en[-1:]
    if first in _QUOTE_PAIRS and last == _QUOTE_PAIRS[first] and len(en) > 1:
        errs.append("이름 전체를 따옴표로 감쌌다 (따옴표는 빼고 쓴다)")
    if first.isalpha() and first.islower():
        warns.append("소문자로 시작한다")
    if en.endswith(".") and not en.endswith("..."):
        warns.append("마침표로 끝난다")
    for d in _DIGITS.findall(ko):
        if d not in en and str(int(d)) not in en:
            warns.append(f"한국어의 숫자 {d} 가 영어에 없다")
    low = en.lower()
    for ko_term, tokens in sorted(terms.items(), key=lambda kv: -len(kv[0])):
        if _mentions(ko, ko_term) and not any(t.lower() in low for t in tokens):
            msg = f"'{ko_term}' 은 용어집대로 '{tokens[0]}' 를 쓴다" + (f" (또는 {', '.join(tokens[1:])})" if tokens[1:] else "")
            (warns if note.startswith(GLOSSARY_EXCEPTION) else errs).append(msg)
    return errs, warns


def earlier_names(date: str, daily_dir: Path) -> set[str]:
    """[date] 보다 앞 날짜의 raw.json 에 나온 이름들 (뒤 날짜 final.json 에서 고쳐 올릴 수 있다)."""
    out: set[str] = set()
    if not daily_dir.is_dir():
        return out
    for d in daily_dir.iterdir():
        if d.is_dir() and _DATE.match(d.name) and d.name < date:
            raw, _ = load(d / "raw.json")
            if isinstance(raw, dict):
                out |= {it.get("ko") for it in raw.get("items", []) if isinstance(it, dict)}
    return out


def check(date: str, daily_dir: Path = DAILY_DIR, glossary_path: Path = GLOSSARY) -> tuple[list[str], list[str], dict]:
    """(오류, 경고, 집계). 오류가 비어 있으면 통과."""
    errs: list[str] = []
    warns: list[str] = []
    stats = {"ok": 0, "fixed": 0, "added": 0}
    raw, e = load(daily_dir / date / "raw.json")
    if e:
        return [e], [], stats
    raw_items = raw.get("items", []) if isinstance(raw, dict) else None
    if not isinstance(raw_items, list):
        return [f"raw.json 의 items 가 목록이 아니다"], [], stats
    final_path = daily_dir / date / "final.json"
    if not raw_items and not final_path.exists():
        return [], ["raw.json 의 items 가 비었다. final.json 이 필요 없다"], stats
    final, e = load(final_path)
    if e:
        return [e], [], stats
    if not isinstance(final, dict):
        return ["final.json 의 맨 위가 객체가 아니다"], [], stats

    for k in sorted(TOP_KEYS - final.keys()):
        errs.append(f"final.json 에 '{k}' 가 없다")
    for k in sorted(final.keys() - TOP_KEYS):
        errs.append(f"final.json 에 모르는 키 '{k}' (date, reviewedAt, reviewer, items 만 쓴다)")
    if final.get("date") != date:
        errs.append(f"date 가 '{final.get('date')}' 이다 (폴더 날짜 {date} 와 같아야 한다)")
    ra = final.get("reviewedAt")
    try:
        if not isinstance(ra, str):
            raise ValueError
        datetime.fromisoformat(ra.replace("Z", "+00:00"))
    except ValueError:
        errs.append(f"reviewedAt '{ra}' 은 ISO 8601 시각이 아니다 (예: 2026-11-30T09:12:00+09:00)")
    if not isinstance(final.get("reviewer"), str) or not final.get("reviewer", "").strip():
        errs.append("reviewer 가 비었다 (검토한 도구·모델 이름)")
    items = final.get("items")
    if not isinstance(items, list):
        errs.append("items 가 목록이 아니다")
        return errs, warns, stats

    raw_by_ko = {it.get("ko"): it for it in raw_items}
    earlier: set[str] | None = None
    seen: dict[str, int] = {}
    terms = protected_terms(load(glossary_path)[0] or {})
    for i, it in enumerate(items):
        where = f"items[{i}]"
        if not isinstance(it, dict):
            errs.append(f"{where}: 객체가 아니다")
            continue
        ko = it.get("ko")
        where = f"items[{i}] '{ko}'"
        for k in sorted(it.keys() - ITEM_KEYS):
            errs.append(f"{where}: 모르는 키 '{k}' (ko, en, status, note 만 쓴다)")
        if not isinstance(ko, str) or not ko:
            errs.append(f"{where}: ko 가 없다")
            continue
        seen[ko] = seen.get(ko, 0) + 1
        if seen[ko] == 2:
            errs.append(f"{where}: 같은 ko 가 두 번 넘게 나온다 (한 번만)")
        status, en, note = it.get("status"), it.get("en"), it.get("note", "")
        r = raw_by_ko.get(ko)
        if r is None:
            # 앞 날짜에 검토한 이름을 고쳐 올리는 것 (정정)은 status "fixed" 로 받는다.
            earlier = earlier_names(date, daily_dir) if earlier is None else earlier
            if ko not in earlier:
                errs.append(f"{where}: raw.json 에 없는 이름이다 (ko 는 raw.json 그대로 옮긴다. 앞 날짜 이름의 정정이면 그날 raw.json 에 있어야 한다)")
                continue
            if status != "fixed":
                errs.append(f"{where}: 앞 날짜 이름의 정정은 status 'fixed' 다")
                continue
            r = {"ko": ko, "en": None, "correction": True}
        if "note" in it and not isinstance(note, str):
            errs.append(f"{where}: note 는 문자열이다")
            note = ""
        if status not in STATUSES:
            errs.append(f"{where}: status '{status}' 는 ok·fixed·added 가운데 하나여야 한다")
            continue
        stats[status] += 1
        if not isinstance(en, str):
            errs.append(f"{where}: en 이 문자열이 아니다")
            continue
        raw_en = r.get("en")
        if r.get("correction"):
            pass
        elif raw_en is None and status != "added":
            errs.append(f"{where}: raw 에 영어가 없던 이름은 status 'added' 다")
        if raw_en is not None and status == "added":
            errs.append(f"{where}: raw 에 영어가 있던 이름은 'ok'(그대로) 또는 'fixed'(고침) 다")
        if status == "ok" and raw_en is not None and en != raw_en:
            errs.append(f"{where}: status 'ok' 인데 en 이 raw 와 다르다 ('{raw_en}' → '{en}'). 고쳤으면 'fixed'")
        if status == "fixed" and en == raw_en:
            errs.append(f"{where}: status 'fixed' 인데 en 이 raw 와 같다. 그대로 두면 'ok'")
        e2, w2 = check_en(ko, en, terms, note)
        errs += [f"{where}: {m}" for m in e2]
        warns += [f"{where}: {m}" for m in w2]
    for ko in raw_by_ko:
        if ko not in seen:
            errs.append(f"raw.json 의 '{ko}' 가 final.json 에 없다 (모든 항목을 한 번씩)")
    return errs, warns, stats


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("date", help="YYYY-MM-DD (tools/names/daily 아래 폴더 이름)")
    ap.add_argument("--daily-dir", type=Path, default=DAILY_DIR, help="daily 폴더 (기본 tools/names/daily)")
    ap.add_argument("--glossary", type=Path, default=GLOSSARY, help=argparse.SUPPRESS)
    args = ap.parse_args()
    if not _DATE.match(args.date):
        print(f"날짜는 YYYY-MM-DD: {args.date}", file=sys.stderr)
        return 2
    errs, warns, stats = check(args.date, args.daily_dir, args.glossary)
    for w in warns:
        print(f"WARN  {w}")
    for e in errs:
        print(f"ERROR {e}")
    if errs:
        day = args.daily_dir / args.date
        missing = not (day / "raw.json").is_file() or not (day / "final.json").is_file()
        print(f"실패: 오류 {len(errs)}건, 경고 {len(warns)}건. 고친 뒤 다시 돌린다.")
        return 2 if missing else 1
    print(f"통과: {args.date} 확인 {sum(stats.values())}건 (ok {stats['ok']}, fixed {stats['fixed']}, added {stats['added']}), 경고 {len(warns)}건")
    return 0


if __name__ == "__main__":
    sys.exit(main())
