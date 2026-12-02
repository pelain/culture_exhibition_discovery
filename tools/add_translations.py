#!/usr/bin/env python3
"""새로 번역한 영어 이름을 확인해 번역 캐시(tools/names/translations_en.json)에 src "claude" 로 더한다. 표준 라이브러리만 쓴다.

매일 Claude 예약 작업이 tools/names/pending_en.json 의 이름을 번역한 뒤 이것으로 넣는다 (tools/names/TRANSLATE_ROUTINE.md).
JSON 을 손으로 고치지 않는다: 이 도구가 확인하고, 키 정렬·한 줄 한 이름 모양을 그대로 지켜 쓴다.

  python3 tools/add_translations.py new.json            # 확인하고 더한다
  python3 tools/add_translations.py new.tsv --check     # 확인만 (아무것도 쓰지 않는다)
  python3 tools/add_translations.py - < new.json        # 표준 입력

입력 (UTF-8) 은 셋 가운데 하나:
  JSON 객체  {"한국어 이름": "English", "다른 이름": {"en": "English", "note": "glossary-exception: 까닭"}}
  JSON 목록  [{"ko": "한국어 이름", "en": "English", "note": "(선택)"}]
  TSV        한국어 이름<TAB>English[<TAB>note]   (# 로 시작하는 줄과 빈 줄은 건너뛴다)

한국어 이름(ko)은 pending_en.json 의 ko 를 한 글자도 바꾸지 않고 그대로 쓴다.
오류(ERROR)가 하나라도 있으면 아무것도 쓰지 않고 끝 상태 1, 입력을 읽지 못하면 2, 문제없으면 0.
경고(WARN)는 끝 상태를 바꾸지 않는다 (한 번 더 보면 좋은 것).
이미 src claude·review·manual 로 있는 이름을 다른 영어로 바꾸려면 --replace 가 있어야 한다 (오역을 고칠 때만).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import translate_names as tn  # noqa: E402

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
#: 허용하는 글자: ASCII 인쇄 글자 + 라틴 글자(é ō ŏ ü 등) + 몇 가지 문장 부호. 한자·가나·이모지 등은 안 된다.
_ALLOWED = re.compile(r"^[\x20-\x7eÀ-ɏḀ-ỿ·°×‘’“”–—…]*$")
_QUOTE_PAIRS = {'"': '"', "'": "'", "“": "”", "‘": "’", "<": ">", "«": "»"}
_DIGITS = re.compile(r"\d+")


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


def check_en(ko: str, en: str, terms: dict[str, tuple[str, ...]], note: str = "", kind: str | None = None) -> tuple[list[str], list[str]]:
    """영어 이름 하나. (오류, 경고)."""
    errs: list[str] = []
    warns: list[str] = []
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
    if kind == tn.TITLE and tn.title_case(en) != en:
        warns.append(f"제목식 대소문자가 아니다 (예: '{tn.title_case(en)}')")
    for d in _DIGITS.findall(ko):
        if d not in en and str(int(d)) not in en:
            warns.append(f"한국어의 숫자 {d} 가 영어에 없다")
    low = en.lower()
    for ko_term, tokens in sorted(terms.items(), key=lambda kv: -len(kv[0])):
        if _mentions(ko, ko_term) and not any(t.lower() in low for t in tokens):
            msg = f"'{ko_term}' 은 용어집대로 '{tokens[0]}' 를 쓴다" + (f" (또는 {', '.join(tokens[1:])})" if tokens[1:] else "")
            (warns if note.startswith(GLOSSARY_EXCEPTION) else errs).append(msg + f" — 공식 영문명이 다르면 note 를 '{GLOSSARY_EXCEPTION} 까닭' 으로")
    return errs, warns


def parse_input(text: str) -> list[dict]:
    """입력 → [{ko, en, note}]. 모양이 틀리면 ValueError."""
    s = text.lstrip("﻿")
    if s.lstrip()[:1] in ("{", "["):
        data = json.loads(s)
        out = []
        if isinstance(data, dict):
            for ko, v in data.items():
                if isinstance(v, str):
                    out.append({"ko": ko, "en": v, "note": ""})
                elif isinstance(v, dict) and isinstance(v.get("en"), str):
                    out.append({"ko": ko, "en": v["en"], "note": str(v.get("note") or "")})
                else:
                    raise ValueError(f"'{ko}' 의 값은 문자열이거나 {{\"en\": …, \"note\": …}} 여야 한다")
        elif isinstance(data, list):
            for i, it in enumerate(data):
                if not isinstance(it, dict) or not isinstance(it.get("ko"), str) or not isinstance(it.get("en"), str):
                    raise ValueError(f"[{i}] 는 {{\"ko\": …, \"en\": …}} 여야 한다")
                out.append({"ko": it["ko"], "en": it["en"], "note": str(it.get("note") or "")})
        else:
            raise ValueError("JSON 은 객체나 목록이어야 한다")
        return out
    out = []
    for n, line in enumerate(s.splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        cols = line.split("\t")
        if len(cols) not in (2, 3):
            raise ValueError(f"{n}째 줄: 한국어<TAB>영어[<TAB>note] 가 아니다")
        out.append({"ko": cols[0], "en": cols[1], "note": cols[2] if len(cols) == 3 else ""})
    return out


def validate(items: list[dict], cache: dict[str, dict], overrides: dict[str, str], pending: dict[str, dict],
             terms: dict[str, tuple[str, ...]], replace: bool = False) -> tuple[list[str], list[str]]:
    """입력 전체. (오류, 경고)."""
    errs: list[str] = []
    warns: list[str] = []
    seen: dict[str, str] = {}
    for it in items:
        ko, en, note = it["ko"], it["en"], it["note"]
        where = f"'{ko}'"
        if not ko or ko != ko.strip() or not tn.has_hangul(ko):
            errs.append(f"{where}: ko 는 앞뒤 공백 없는 한국어 이름이어야 한다 (pending_en.json 의 ko 그대로)")
            continue
        if ko in seen:
            if seen[ko] != en:
                errs.append(f"{where}: 두 번 나오는데 영어가 다르다 ('{seen[ko]}' / '{en}')")
            continue
        seen[ko] = en
        kind = (pending.get(ko) or {}).get("kind")
        e2, w2 = check_en(ko, en, terms, note, kind)
        errs += [f"{where}: {m}" for m in e2]
        warns += [f"{where}: {m}" for m in w2]
        if pending and ko not in pending:
            warns.append(f"{where}: pending_en.json 에 없는 이름이다 (글자가 다르지 않은지 확인)")
        if ko in overrides:
            warns.append(f"{where}: overrides_en.json 에 있어 그쪽이 이긴다 (이 번역은 쓰이지 않는다)")
        old = cache.get(ko)
        if old and old.get("src") in tn.HUMAN_SOURCES and old.get("en") != en and not replace:
            errs.append(f"{where}: 이미 '{old['en']}' (src {old['src']}) 로 있다. 고치려면 --replace (또는 overrides_en.json)")
    return errs, warns


def merge(cache: dict[str, dict], items: list[dict], gv: int) -> tuple[int, int]:
    """(새로, 바뀜) 수. 같은 영어·src 면 그대로."""
    new = changed = 0
    for it in items:
        old = cache.get(it["ko"])
        entry = {"en": it["en"], "src": "claude", "gv": gv}
        if old == entry or (old and old.get("en") == it["en"] and old.get("src") in tn.HUMAN_SOURCES):
            continue
        if old is None:
            new += 1
        else:
            changed += 1
        cache[it["ko"]] = entry
    return new, changed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", help="JSON·TSV 파일, - 면 표준 입력")
    ap.add_argument("--check", action="store_true", help="확인만 하고 쓰지 않는다")
    ap.add_argument("--replace", action="store_true", help="이미 claude·review·manual 로 있는 이름도 바꾼다 (오역 고칠 때만)")
    ap.add_argument("--translations", type=Path, default=tn.TRANSLATIONS, help=argparse.SUPPRESS)
    ap.add_argument("--overrides", type=Path, default=tn.OVERRIDES, help=argparse.SUPPRESS)
    ap.add_argument("--pending", type=Path, default=tn.PENDING, help=argparse.SUPPRESS)
    ap.add_argument("--glossary", type=Path, default=tn.GLOSSARY, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        items = parse_input(text)
    except (OSError, ValueError) as e:
        print(f"입력을 읽지 못했다: {e}", file=sys.stderr)
        return 2
    glossary = json.loads(args.glossary.read_text(encoding="utf-8"))
    cache = tn.load_cache(args.translations)
    overrides = tn.load_overrides(args.overrides)
    pending = {it["ko"]: it for it in (tn.load_json(args.pending, {}) or {}).get("items", [])}
    errs, warns = validate(items, cache, overrides, pending, protected_terms(glossary), args.replace)
    for w in warns:
        print(f"WARN  {w}")
    for e in errs:
        print(f"ERROR {e}")
    if errs:
        print(f"실패: 오류 {len(errs)}건, 경고 {len(warns)}건. 아무것도 쓰지 않았다. 고친 뒤 다시 돌린다.")
        return 1
    if args.check:
        print(f"통과: {len(items)}건, 경고 {len(warns)}건 (--check: 쓰지 않음)")
        return 0
    new, changed = merge(cache, items, int(glossary["version"]))
    if new or changed:
        tn.write_atomic(args.translations, tn.dump_translations(cache))
    left = sum(1 for ko in pending if ko not in cache and ko not in overrides)
    print(f"통과: {len(items)}건 (새로 {new}, 바뀜 {changed}), 경고 {len(warns)}건 → {args.translations}. pending 가운데 아직 남은 것 {left}건")
    return 0


if __name__ == "__main__":
    sys.exit(main())
