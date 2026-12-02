#!/usr/bin/env python3
"""피드(feed.json, programs.json, markets.json)의 이름에 영어 이름을 붙이고, 아직 영어가 없는 이름 목록을 쓴다.

앱의 영어 화면에서 쓰는 전시 제목, 박물관·장소 이름, 국보·보물 이름, 체험 프로그램 제목·장소, 전통시장 이름.
기기에서 번역하지 않고 여기(데이터 파이프라인)에서 피드에 넣는다. 피드에 붙이는 필드는 모두 선택 항목이다:

  feed.json     exhibitions[].titleEn, venues[].nameEn, places[].nameEn, heritage[].nameEn
  programs.json programs[].titleEn, programs[].placeEn
  markets.json  markets[].nameEn

이름 하나를 영어로 만드는 순서 (앞에서 정해지면 끝):
  1. tools/names/overrides_en.json  사람이 고친 것. 늘 이긴다. 빈 문자열이면 영어를 내지 않는다.
  2. tools/names/translations_en.json  번역 캐시. src 가 claude·review·manual 인 것(사람 수준으로 다듬은 것)은
     늘 쓰고, src 가 glossary 인 것은 용어집 버전(gv)이 같을 때만 쓴다. 다른 src(예전 기계 번역 "mt")는 없는 것으로 본다.
  3. 용어집(tools/names/glossary.json) + 갈래별 규칙 + 로마자 표기 (src "glossary"): 이름 전체가 이것만으로
     온전한 영어가 될 때만.
  4. 그래도 안 되면 영어 이름 없음 (앱은 한국어만 보여 준다). 캐시에 남기지 않고 pending_en.json 에 적는다.

새 이름의 번역은 기계 번역 없이, 매일 Claude 예약 작업(routine)이 pending_en.json 을 보고 translations_en.json 에
src "claude" 로 더해 push 한다 (tools/names/TRANSLATE_ROUTINE.md, 더하는 도구 tools/add_translations.py).
표준 라이브러리만으로 돈다.

  python3 tools/translate_names.py --feed-dir public                  # public/ 의 세 파일에 영어 이름을 붙인다
  python3 tools/translate_names.py --feed-dir public --write-pending   # + 영어 없는 이름을 tools/names/pending_en.json 에
  python3 tools/translate_names.py --feed-dir public --dry-run --write-pending /tmp/p.json  # 피드·캐시는 그대로, 목록만
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES_DIR = HERE / "names"
GLOSSARY = NAMES_DIR / "glossary.json"
TRANSLATIONS = NAMES_DIR / "translations_en.json"
OVERRIDES = NAMES_DIR / "overrides_en.json"
#: 아직 영어가 없는 이름 (매일 피드를 만든 뒤 쓴다, Claude 예약 작업이 번역한다). tools/names/TRANSLATE_ROUTINE.md
PENDING = NAMES_DIR / "pending_en.json"

#: 사람 수준으로 다듬은 출처 (Claude 예약 작업, 예전 바깥 검토, 사람). 용어집 버전이 바뀌어도 캐시를 그대로 쓴다.
HUMAN_SOURCES = ("claude", "review", "manual")
#: 캐시에서 쓰는 출처. 이 밖의 것(예전 기계 번역 "mt")은 읽을 때 버린다 (다시 번역할 이름이 된다).
CACHE_SOURCES = HUMAN_SOURCES + ("glossary",)


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


# ---------------------------------------------------------------------------
# 로마자 표기 (국어의 로마자 표기법). 앱의 옛 Kotlin Romanize 와 같은 결과를 낸다.
# ---------------------------------------------------------------------------

_INITIAL = ["g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj", "ch", "k", "t", "p", "h"]
_VOWEL = ["a", "ae", "ya", "yae", "eo", "e", "yeo", "ye", "o", "wa", "wae", "oe", "yo", "u", "wo", "we", "wi", "yu", "eu", "ui", "i"]
_G, _N, _D, _R, _M, _B, _S, _SS, _SILENT, _J, _CH, _K, _T, _P, _H = 0, 2, 3, 5, 6, 7, 9, 10, 11, 12, 14, 15, 16, 17, 18
#: 종성 번호 → 뒤에 모음이 올 때 (남는 종성, 넘어가는 초성). 넘어가는 것이 없으면 -1.
_LIAISON = [
    (0, -1), (0, _G), (0, 1), (1, _S), (0, _N), (4, _J), (0, _N), (0, _D), (0, _R), (8, _G), (8, _M), (8, _B), (8, _S), (8, _T),
    (8, _P), (0, _R), (0, _M), (0, _B), (17, _S), (0, _S), (0, _SS), (21, -1), (0, _J), (0, _CH), (0, _K), (0, _T), (0, _P), (0, _SILENT),
]


def _coda(f: int) -> str:
    """종성 번호 → 받침의 대표 소리."""
    if f == 0:
        return ""
    if f in (1, 2, 3, 9, 24):
        return "k"
    if f in (4, 5, 6):
        return "n"
    if f in (7, 19, 20, 22, 23, 25, 27):
        return "t"
    if f in (8, 11, 12, 13, 15):
        return "l"
    if f in (10, 16):
        return "m"
    if f in (14, 17, 18, 26):
        return "p"
    return "ng"


def _is_hangul(c: str) -> bool:
    return "가" <= c <= "힣"


def _alnum(c: str) -> bool:
    return c.isalnum()


def syllables(s: str) -> int:
    """한글 음절이 몇 개인가."""
    return sum(1 for c in s if _is_hangul(c))


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:] if s else s


def romanize(text: str, capitalize: bool = True) -> str:
    """한글을 로마자로. 낱말 안에서만 소리 규칙(연음, 비음화, 유음화, ㅎ 거센소리, 구개음화)을 적용한다.
    한글이 아닌 글자는 그대로 둔다. [capitalize] 면 낱말마다 첫 글자를 대문자로."""
    out = []
    i = 0
    while i < len(text):
        if not _is_hangul(text[i]):
            out.append(text[i])
            i += 1
            continue
        j = i
        while j < len(text) and _is_hangul(text[j]):
            j += 1
        word = _romanize_run(text[i:j])
        at_start = i == 0 or not _alnum(text[i - 1])
        out.append(_cap(word) if capitalize and at_start else word)
        i = j
    return "".join(out)


def _romanize_run(run: str) -> str:
    syls = []
    for c in run:
        code = ord(c) - 0xAC00
        syls.append({"l": code // 588, "v": (code % 588) // 28, "f": code % 28, "lt": None})
    codas: list[str] = [""] * len(syls)
    for k, cur in enumerate(syls):
        nxt = syls[k + 1] if k + 1 < len(syls) else None
        if nxt is None:
            codas[k] = _coda(cur["f"])
            continue
        # ㅎ 받침(ㅎ, ㄶ, ㅀ) + ㄱ·ㄷ·ㅈ → 거센소리
        if cur["f"] in (27, 6, 15) and nxt["l"] in (_G, _D, _J) and nxt["lt"] is None:
            nxt["lt"] = _INITIAL[{_G: _K, _D: _T}.get(nxt["l"], _CH)]
            cur["f"] = {6: 4, 15: 8}.get(cur["f"], 0)
        if nxt["l"] == _SILENT and nxt["lt"] is None:
            # 연음: 받침이 다음 음절 첫소리로 넘어간다.
            rest, moved = _LIAISON[cur["f"]]
            if moved >= 0:
                m = moved
                if nxt["v"] == 20 and m == _D:
                    m = _J
                if nxt["v"] == 20 and m == _T:
                    m = _CH
                nxt["lt"] = "r" if m == _R else _INITIAL[m]
                cur["f"] = rest
            codas[k] = _coda(cur["f"])
            continue
        c = _coda(cur["f"])
        text = c
        if nxt["l"] in (_N, _M):
            if c == "k":
                text = "ng"
            elif c == "t":
                text = "n"
            elif c == "p":
                text = "m"
            elif c == "l" and nxt["l"] == _N:
                nxt["lt"] = nxt["lt"] or "l"
        elif nxt["l"] == _R:
            if c == "k":
                text, nxt["lt"] = "ng", "n"
            elif c == "p":
                text, nxt["lt"] = "m", "n"
            elif c == "t":
                text, nxt["lt"] = "n", "n"
            elif c in ("m", "ng"):
                nxt["lt"] = "n"
            elif c == "n":
                text, nxt["lt"] = "l", "l"
            elif c == "l":
                nxt["lt"] = "l"
        codas[k] = text
    return "".join((s["lt"] if s["lt"] is not None else _INITIAL[s["l"]]) + _VOWEL[s["v"]] + codas[k] for k, s in enumerate(syls))


# ---------------------------------------------------------------------------
# 용어집
# ---------------------------------------------------------------------------

NAME, REGION, GENERIC, WHOLE, PREFIX, WORD = "name", "region", "generic", "whole", "prefix", "word"


@dataclass(frozen=True)
class Term:
    ko: str
    en: str
    role: str
    bare: str = ""
    anywhere: bool = False

    @property
    def stem_en(self) -> str:
        """앞말로 쓸 때의 모양 (남대문 → Namdaemun)."""
        return self.bare or self.en


class Glossary:
    """tools/names/glossary.json. 앱에 있던 Kotlin NameGlossary 를 옮긴 것이다."""

    def __init__(self, data: dict):
        self.version: int = int(data["version"])
        self.region_override: dict[str, str] = data["regionOverride"]
        self.regions: list[str] = list(dict.fromkeys(data["regions"]))
        self.region_set = set(self.regions)
        names = [Term(t["ko"], t["en"], NAME, t.get("bare", "")) for t in data["names"]]
        words = [Term(k, e, WORD) for k, e in data["words"]]
        stem_words = [Term(k, e, WORD) for k, e in data["stemWords"]]
        generics = [Term(k, e, GENERIC) for k, e in data["generics"]]
        self.wholes = [Term(t["ko"], t["en"], WHOLE, anywhere=bool(t.get("anywhere"))) for t in data["wholes"]]
        self.whole_exceptions = set(data["wholeExceptions"])
        self.prefixes = [Term(k, e, PREFIX) for k, e in data["prefixes"]]
        self.numbers: dict[str, str] = data["numbers"]
        self.ambiguous_regions = set(data["ambiguousRegions"])
        # 낱말 그대로 찾는 표. 같은 말이 여러 갈래에 있으면 NAME > WORD > REGION 순 (뒤에 넣은 것이 이긴다, 자리는 처음 것).
        self.exact: dict[str, Term] = {}
        for r in self.regions:
            self.exact[r] = Term(r, self.region_en(r), REGION)
        for t in stem_words + words + names:
            self.exact[t.ko] = t
        self.stem_only = {t.ko for t in stem_words} - {t.ko for t in words} - {t.ko for t in names}
        self.generic_word = {t.ko: t.en for t in generics}
        self.generics = sorted(generics, key=lambda t: -len(t.ko))
        self.inner = sorted([t for t in names + words if len(t.ko) >= 2], key=lambda t: -len(t.ko))
        self.stem_parts = sorted([t for t in self.exact.values() if len(t.ko) >= 2], key=lambda t: -len(t.ko))
        self.size = len(self.region_set) + len(names) + len(words) + len(stem_words) + len(generics) + len(self.wholes) + len(self.prefixes)

    @classmethod
    def load(cls, path: Path = GLOSSARY) -> "Glossary":
        return cls(json.loads(path.read_text(encoding="utf-8")))

    def region_en(self, ko: str) -> str:
        if ko in self.region_override:
            return self.region_override[ko]
        if len(ko) >= 3 and ko.endswith("도"):
            return romanize(ko[:-1]) + "-do"
        return romanize(ko)


# ---------------------------------------------------------------------------
# 갈래별 규칙 (앱에 있던 Kotlin EnglishName 을 옮긴 것)
# ---------------------------------------------------------------------------

TITLE, VENUE, HERITAGE, PLACE, MARKET = "title", "venue", "heritage", "place", "market"

_HANGUL = re.compile(r"[가-힣ㄱ-ㆎ]")
_ORG_PREFIX = re.compile(r"^\((사|재|주|전|구|유|사단법인|재단법인)\)\s*", re.ASCII)
_LEAD_TAG = re.compile(r"^\s*\[[^\]]*]\s*", re.ASCII)
_PARENS = re.compile(r"\s*\([^)]*\)", re.ASCII)
_WS = re.compile(r"\s+", re.ASCII)
_SMALL = {"a", "an", "the", "of", "at", "in", "on", "and", "or", "for", "to", "with", "by", "from", "as", "vs"}
PARTICLES = {
    "의", "은", "는", "이", "가", "을", "를", "와", "과", "에", "에서", "로", "으로", "도", "만", "과의", "와의", "에게", "께", "이다", "들", "들의", "들이",
    "들은", "들을", "들과", "에서의", "으로의", "로의",
}
_PAGODA = re.compile(r"^(십삼|이|삼|사|오|육|칠|팔|구|십)층(석탑|탑|전탑|목탑|모전석탑)$")
_BRACKETS = {"<": ">", "《": "》", "〈": "〉", "『": "』", "「": "」", "“": "”", "‘": "’", '"': '"', "'": "'", "［": "］"}


def has_hangul(s: str) -> bool:
    return bool(_HANGUL.search(s))


def _strip(s: str) -> str:
    return _WS.sub(" ", s).strip()


@dataclass
class Part:
    """[en] 이 있으면 정해진 영어, [ko] 가 있으면 번역할 한국어. [mixed] 는 섞은 글에 들어갈 모양."""
    mixed: str
    en: str | None = None
    ko: str | None = None


@dataclass
class Unit:
    """제목 한 조각: 용어집 말을 영어로 바꿔 넣은 글과 조각들. 한국어 조각이 남으면 용어집만으로는 영어가 안 된다."""
    parts: list[Part]
    quoted: bool = False

    @property
    def mixed(self) -> str:
        return "".join(p.mixed for p in self.parts).strip()

    @property
    def needs_translation(self) -> bool:
        return any(p.ko is not None for p in self.parts)

    @property
    def fixed_text(self) -> str:
        return _strip("".join(p.mixed for p in self.parts))




@dataclass
class LocalName:
    """용어집만으로 만든 결과. needs_translation 이면 용어집만으로는 영어가 안 된다 (번역이 필요하다)."""
    en: str | None
    needs_translation: bool


class EnglishName:
    def __init__(self, glossary: Glossary):
        self.g = glossary

    # ---------- 낱말 하나 ----------

    @staticmethod
    def _stem_limit(kind: str) -> int:
        return 99 if kind == MARKET else 3 if kind == TITLE else 4

    def stem(self, s: str, limit: int) -> str | None:
        """앞말(고유명사 부분)을 용어집 말 + 로마자 조각으로 (남도향토음식 → Namdo Local Food). 로마자 조각이 길면 포기."""
        if not s:
            return None
        t = self.g.exact.get(s)
        if t:
            return t.stem_en
        out: list[str] = []
        raw: list[str] = []

        def flush() -> bool:
            if not raw:
                return True
            r = "".join(raw)
            if syllables(r) > limit:
                return False
            out.append(romanize(r))
            raw.clear()
            return True

        i = 0
        while i < len(s):
            t = next((p for p in self.g.stem_parts if s.startswith(p.ko, i) and not (p.role == REGION and i > 0)), None)
            if t is not None:
                if not flush():
                    return None
                out.append(t.stem_en)
                i += len(t.ko)
            else:
                raw.append(s[i])
                i += 1
        if not flush():
            return None
        return " ".join(out)

    def word(self, w: str, kind: str, last: bool, anywhere: bool = True) -> str | None:
        """낱말 하나를 용어집 규칙으로. 못 하면 None. [last] 는 이름의 마지막 낱말인가."""
        g = self.g
        if not w:
            return None
        if not has_hangul(w):
            return w
        proper = kind != TITLE
        t = g.exact.get(w)
        if t is not None:
            skip = not proper and (w in g.stem_only or (t.role == REGION and w in g.ambiguous_regions))
            if not skip:
                return t.en
        if proper and w in g.generic_word:
            return g.generic_word[w]
        # 탑 층수
        m = _PAGODA.match(w)
        if m and m.group(1) in g.numbers:
            what = {"석탑": "Stone Pagoda", "전탑": "Brick Pagoda", "목탑": "Wooden Pagoda", "모전석탑": "Stone Brick Pagoda"}.get(m.group(2), "Pagoda")
            return f"{g.numbers[m.group(1)]}-story {what}"
        # 국립 + 지역 + 박물관 → "Gyeongju National Museum"
        for p in g.prefixes:
            if len(w) > len(p.ko) and w.startswith(p.ko):
                rest = w[len(p.ko):]
                if p.ko == "국립" and rest.endswith("박물관"):
                    place = rest[: -len("박물관")]
                    if place in g.region_set:
                        return f"{g.region_en(place)} National Museum"
                r = self.word(rest, kind, last)
                if r is not None:
                    return f"{p.en} {r}"
        # 지역 + 시·군·구
        if proper and len(w) >= 3 and w[-1] in "시군구" and w[:-1] in g.region_set:
            return g.region_en(w[:-1]) + {"시": " City", "군": " County"}.get(w[-1], " District")
        # 마을 이름 (장정리 → Jangjeong-ri)
        if kind in (HERITAGE, PLACE) and not last and 3 <= len(w) <= 4 and w[-1] == "리":
            return romanize(w[:-1]) + "-ri"
        # 갈래 이름. 앞말이 통째로 용어집 이름이면 그것을 먼저 (고려대학교 + 박물관).
        for gt in reversed(g.generics):
            if len(w) > len(gt.ko) and w.endswith(gt.ko):
                t = g.exact.get(w[: -len(gt.ko)])
                if t is not None and t.role == NAME:
                    return f"{t.stem_en} {gt.en}"
        for gt in g.generics:
            if len(w) > len(gt.ko) and w.endswith(gt.ko):
                s = w[: -len(gt.ko)]
                if kind == TITLE and (syllables(s) < 2 or (g.exact.get(s) is not None and g.exact[s].role == WORD)):
                    continue
                st = self.stem(s, self._stem_limit(kind))
                if st is None:
                    continue
                return f"{st} {gt.en}"
        # 한 글자 갈래 (불국사 → Bulguksa Temple)
        if kind in (HERITAGE, PLACE) and w not in g.whole_exceptions:
            for h in g.wholes:
                if not w.endswith(h.ko):
                    continue
                if (not h.anywhere or not anywhere) and not last:
                    continue
                n = syllables(w)
                if n - len(h.ko) < 1 or n > 5:
                    continue
                base = w[:-1] if h.ko == "사지" else w
                return f"{romanize(base)} {h.en}"
        return None

    # ---------- 이름 전체 ----------

    @staticmethod
    def clean(ko: str, kind: str) -> str:
        """앞의 [분류] 꼬리표와 (사)·(재) 같은 법인 표시를 뗀다."""
        s = ko.strip()
        while True:
            n = _LEAD_TAG.sub("", s, count=1)
            if n == s or not n.strip():
                break
            s = n
        s = _ORG_PREFIX.sub("", s, count=1)
        if kind in (MARKET, VENUE, PLACE):
            s = _PARENS.sub("", s)
        if kind in (HERITAGE, PLACE) and s.startswith("전 "):
            s = s[2:]
        return _strip(s)

    @staticmethod
    def segments(s: str) -> list[tuple[str, bool]]:
        """제목을 따옴표·괄호 밖과 안으로 나눈다. 안쪽은 따로 번역해 “…” 로 감싼다."""
        out: list[tuple[str, bool]] = []
        buf: list[str] = []
        i = 0
        while i < len(s):
            close = _BRACKETS.get(s[i])
            end = s.find(close, i + 1) if close is not None else -1
            if close is not None and end > i + 1:
                if "".join(buf).strip():
                    out.append((_strip("".join(buf)), False))
                buf = []
                out.append((_strip(s[i + 1:end]), True))
                i = end + 1
            else:
                if s[i] not in ">》〉":
                    buf.append(s[i])
                i += 1
        if "".join(buf).strip():
            out.append((_strip("".join(buf)), False))
        return [x for x in out if x[0].strip()]

    def title_unit(self, seg: str, quoted: bool) -> Unit:
        """제목 한 조각을 섞은 글로: 낱말이 용어집 규칙으로 풀리면 영어, 아니면 낱말 안에서 용어집 말을 찾아 바꾼다."""
        parts: list[Part] = []
        tokens = [t for t in seg.split(" ") if t]
        for idx, tok in enumerate(tokens):
            if idx > 0:
                parts.append(Part(" "))
            lead = _take_while(tok, lambda c: not _alnum(c))
            rest = tok[len(lead):]
            trail = _take_last_while(rest, lambda c: not _alnum(c))
            core = tok[len(lead): len(tok) - len(trail)]
            if lead:
                parts.append(Part(lead))
            whole = self.word(core, TITLE, idx == len(tokens) - 1) if core and has_hangul(core) else None
            if whole is not None:
                parts.append(Part(whole, en=whole))
            elif core and not has_hangul(core):
                # 숫자·영어 낱말(2026, BTS)은 그대로 둔다 (옛 Kotlin 은 이것도 번역 대상으로 보았다).
                parts.append(Part(core))
            else:
                parts.extend(self._inner_parts(core))
            if trail:
                parts.append(Part(trail))
        return Unit(parts, quoted)

    def _inner_parts(self, core: str) -> list[Part]:
        """낱말 안의 용어집 말을 영어로 바꾼다. 뒤에 조사만 남으면 영어에 붙여 둔다 ("Jongga의")."""
        out: list[Part] = []
        raw: list[str] = []

        def flush_raw() -> None:
            if raw:
                r = "".join(raw)
                out.append(Part(r, ko=r))
                raw.clear()

        i = 0
        hangul = has_hangul(core)
        while i < len(core):
            t = next((x for x in self.g.inner if core.startswith(x.ko, i)), None) if hangul else None
            if t is not None:
                need_space_before = bool(raw) and _is_hangul(raw[-1])
                flush_raw()
                after = core[i + len(t.ko):]
                particle_after = after in PARTICLES
                space_after = bool(after) and not particle_after and _is_hangul(after[0])
                out.append(Part((" " if need_space_before else "") + t.en + (" " if space_after else ""), en=t.en))
                if particle_after:
                    out.append(Part(after))
                    break
                i += len(t.ko)
            else:
                raw.append(core[i])
                i += 1
        flush_raw()
        return out

    def local(self, ko: str, kind: str) -> LocalName:
        """용어집과 로마자만으로 만들 수 있는가. 번역이 있어야 하면 needs_translation."""
        if not has_hangul(ko):
            return LocalName(None, False)
        s = self.clean(ko, kind)
        if not s or not has_hangul(s):
            return LocalName(s if s.strip() and s != ko else None, False)
        if kind == MARKET:
            return LocalName(self._proper_local(s, kind, rr_any=True), False)
        if kind == PLACE:
            en = self._heritage_local(s, kind) if self._split_region(s)[0] is not None else self._proper_local(s, kind, rr_any=False)
            return LocalName(en, False) if en is not None else LocalName(None, True)
        if kind == VENUE:
            en = self._proper_local(s, kind, rr_any=False)
            return LocalName(en, False) if en is not None else LocalName(None, True)
        if kind == HERITAGE:
            en = self._heritage_local(s)
            return LocalName(en, False) if en is not None else LocalName(None, True)
        units = [self.title_unit(a, b) for a, b in self.segments(s)]
        if not any(u.needs_translation for u in units):
            return LocalName(self._join_units([u.fixed_text for u in units], units), False)
        return LocalName(None, True)

    def _proper_local(self, s: str, kind: str, rr_any: bool) -> str | None:
        """고유명사형 이름(시장, 박물관, 절): 낱말마다 용어집 규칙, 안 되면 로마자 ([rr_any] 가 아니면 4음절까지)."""
        words = [w for w in s.split(" ") if w]
        out = []
        for i, w in enumerate(words):
            lead = _take_while(w, lambda c: not _alnum(c))
            trail = _take_last_while(w[len(lead):], lambda c: not _alnum(c))
            core = w[len(lead): len(w) - len(trail)]
            en = self.word(core, kind, i == len(words) - 1)
            if en is None:
                if rr_any or syllables(core) <= 4:
                    en = romanize(core)
                else:
                    return None
            out.append(lead + en + trail)
        return " ".join(out).replace(" ,", ",")

    def _heritage_local(self, s: str, kind: str = HERITAGE) -> str | None:
        """"경주 불국사 다보탑" → "Dabotap Pagoda of Bulguksa Temple, Gyeongju". 모르는 낱말이 있으면 None."""
        region, rest = self._split_region(s)
        words = [w for w in rest.split(" ") if w]
        if not words:
            return self.g.region_en(region) if region is not None else None
        anywhere = region is not None or kind == PLACE
        en = []
        for i, w in enumerate(words):
            r = self.word(w, kind, i == len(words) - 1, anywhere)
            if r is None:
                return None
            en.append(r)
        if len(en) == 1:
            body = en[0]
        else:
            site = words[-2]
            joiner = "in" if site.endswith("리") or site.endswith("동") else "of"
            body = f"{en[-1]} {joiner} {' '.join(en[:-1])}"
        return f"{body}, {self.g.region_en(region)}" if region is not None else body

    def _split_region(self, s: str) -> tuple[str | None, str]:
        first = s.split(" ", 1)[0]
        if " " in s and first in self.g.region_set:
            return first, s.split(" ", 1)[1]
        return None, s

    @staticmethod
    def _join_units(texts: list[str], units: list[Unit]) -> str:
        return _strip(" ".join(f"“{t}”" if units[i].quoted else t for i, t in enumerate(texts)))

    def debug_mixed(self, ko: str, kind: str) -> str:
        """용어집 말을 영어로 바꿔 넣은 섞은 글 (확인용: 무엇이 용어집으로 잡혔고 무엇이 남았나)."""
        s = self.clean(ko, kind)
        if kind == TITLE:
            return " | ".join(self.title_unit(a, b).mixed for a, b in self.segments(s))
        if kind in (HERITAGE, PLACE):
            r, rest = self._split_region(s)
            return self._proper_unit(rest, kind, r is not None).mixed + (", " + self.g.region_en(r) if r is not None else "")
        return self._proper_unit(s, kind).mixed

    def _proper_unit(self, s: str, kind: str, anywhere: bool = True) -> Unit:
        """고유명사형 이름의 번역 단위: 풀리는 낱말은 영어, 나머지는 한국어 그대로."""
        words = [w for w in s.split(" ") if w]
        parts: list[Part] = []
        for i, w in enumerate(words):
            if i > 0:
                parts.append(Part(" "))
            en = self.word(w, kind, i == len(words) - 1, anywhere)
            parts.append(Part(en, en=en) if en is not None else Part(w, ko=w))
        return Unit(parts)



def _take_while(s: str, pred) -> str:
    i = 0
    while i < len(s) and pred(s[i]):
        i += 1
    return s[:i]


def _take_last_while(s: str, pred) -> str:
    i = len(s)
    while i > 0 and pred(s[i - 1]):
        i -= 1
    return s[i:]


def title_case(s: str) -> str:
    """제목다운 대소문자: 작은 낱말(of, the …)을 빼고 첫 글자를 대문자로. 이미 대문자인 것은 그대로."""
    first = True
    out = []
    for w in s.split(" "):
        i = next((k for k, c in enumerate(w) if c.isalpha()), -1)
        if not first and w.lower() in _SMALL:
            r = w.lower()
        elif i < 0 or any(c.isdigit() for c in w[:i]):
            r = w  # 35th, 2nd 처럼 숫자로 시작하면 그대로 (35Th 가 되지 않게)
        else:
            r = w[:i] + w[i].upper() + w[i + 1:]
        first = w.endswith(":") or w.endswith("-") or w.endswith("—")
        out.append(r)
    return " ".join(out)


# ---------------------------------------------------------------------------
# 캐시와 피드
# ---------------------------------------------------------------------------

def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def dump_translations(cache: dict[str, dict]) -> str:
    """키 정렬, 한 줄에 한 이름. 줄 단위 diff 가 깔끔하도록."""
    lines = []
    for k in sorted(cache):
        v = cache[k]
        entry = {"en": v["en"], "src": v["src"], "gv": v["gv"]}
        lines.append(f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(entry, ensure_ascii=False)}")
    return "{\n" + ",\n".join(lines) + "\n}\n"


def write_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def load_cache(path: Path = TRANSLATIONS) -> dict[str, dict]:
    """번역 캐시를 읽는다. CACHE_SOURCES 밖의 출처(예전 기계 번역 "mt")와 영어가 빈 항목은 버린다."""
    return {k: v for k, v in load_json(path, {}).items()
            if isinstance(v, dict) and v.get("src") in CACHE_SOURCES and (v.get("en") or "").strip()}


def load_overrides(path: Path = OVERRIDES) -> dict[str, str]:
    """사람이 고친 이름. "_" 로 시작하는 키는 설명. 값이 빈 문자열이면 영어를 내지 않는다는 뜻으로 남긴다."""
    return {k: v for k, v in load_json(path, {}).items() if not k.startswith("_") and isinstance(v, str)}


@dataclass
class Resolver:
    """이름 → 영어. 덮어쓰기 → 캐시 → 용어집·규칙·로마자 순. 안 되면 None (pending)."""
    glossary: Glossary
    cache: dict[str, dict]
    overrides: dict[str, str]
    added: dict[str, int] = field(default_factory=dict)
    misses: list[tuple[str, str]] = field(default_factory=list)

    def __post_init__(self):
        self.names = EnglishName(self.glossary)
        self._memo: dict[str, str | None] = {}

    def cached(self, ko: str) -> str | None:
        e = self.cache.get(ko)
        if not e or not e.get("en"):
            return None
        if e.get("src") in HUMAN_SOURCES or (e.get("src") == "glossary" and e.get("gv") == self.glossary.version):
            return e["en"]
        return None

    def english(self, ko: str, kind: str) -> str | None:
        ko = ko.strip()
        if not ko or not has_hangul(ko):
            return None
        if ko in self._memo:
            return self._memo[ko]
        if ko in self.overrides:
            en = self.overrides[ko].strip() or None  # 빈 문자열: 영어를 내지 않는다 (pending 에도 넣지 않는다)
            self._memo[ko] = en
            return en
        en = self.cached(ko)
        if en is None:
            local = self.names.local(ko, kind)
            if not local.needs_translation and local.en and local.en != ko:
                en = local.en
                self.cache[ko] = {"en": en, "src": "glossary", "gv": self.glossary.version}
                self.added["glossary"] = self.added.get("glossary", 0) + 1
            else:
                self.misses.append((kind, ko))
        self._memo[ko] = en
        return en


def _set(obj: dict, key: str, value: str | None) -> None:
    if value:
        obj[key] = value
    else:
        obj.pop(key, None)


def annotate(r: Resolver, feed: dict | None = None, programs: dict | None = None, markets: dict | None = None) -> None:
    """피드에 영어 이름 필드를 붙인다 (만들 수 없는 것은 필드를 빼서 한국어만 보이게)."""
    # 고유명사가 먼저: 같은 한국어가 여러 갈래에 나오면 처음 만든 결과를 쓴다.
    if feed:
        for v in feed.get("venues", []):
            _set(v, "nameEn", r.english(v.get("name", ""), VENUE))
        for p in feed.get("places", []):
            _set(p, "nameEn", r.english(p.get("name", ""), VENUE if p.get("venueId") else PLACE))
        for h in feed.get("heritage", []):
            _set(h, "nameEn", r.english(h.get("name", ""), HERITAGE))
    if markets:
        for m in markets.get("markets", []):
            _set(m, "nameEn", r.english(m.get("name", ""), MARKET))
    if feed:
        for e in feed.get("exhibitions", []):
            _set(e, "titleEn", r.english(e.get("title", ""), TITLE))
    if programs:
        for p in programs.get("programs", []):
            _set(p, "placeEn", r.english(p.get("place", ""), VENUE))
            _set(p, "titleEn", r.english(p.get("title", ""), TITLE))


def collect(feed: dict | None, programs: dict | None, markets: dict | None) -> list[tuple[str, str]]:
    """(갈래, 이름) 목록. [annotate] 와 같은 순서."""
    out: list[tuple[str, str]] = []
    if feed:
        out += [(VENUE, v.get("name", "")) for v in feed.get("venues", [])]
        out += [(VENUE if p.get("venueId") else PLACE, p.get("name", "")) for p in feed.get("places", [])]
        out += [(HERITAGE, h.get("name", "")) for h in feed.get("heritage", [])]
    if markets:
        out += [(MARKET, m.get("name", "")) for m in markets.get("markets", [])]
    if feed:
        out += [(TITLE, e.get("title", "")) for e in feed.get("exhibitions", [])]
    if programs:
        for p in programs.get("programs", []):
            out += [(VENUE, p.get("place", "")), (TITLE, p.get("title", ""))]
    return out


FEED_FILES = ("feed.json", "programs.json", "markets.json")


# ---------------------------------------------------------------------------
# 아직 영어가 없는 이름 (tools/names/pending_en.json)
# ---------------------------------------------------------------------------

def _ctx(**kw) -> dict:
    """빈 값은 뺀다."""
    return {k: v for k, v in kw.items() if v not in (None, "", [], {})}


def locations(feed: dict | None, programs: dict | None, markets: dict | None) -> list[tuple[str, str, dict]]:
    """(갈래, 이름, {file, id, field, context}) 목록. [annotate] 와 같은 순서. 번역하는 쪽이 이름의 뜻을 알도록 둘레 값을 붙인다."""
    out: list[tuple[str, str, dict]] = []
    feed = feed or {}
    venues = {v.get("id"): v for v in feed.get("venues", [])}
    places = {p.get("id"): p for p in feed.get("places", [])}

    def at(file, obj, fld, ctx):
        return {"file": file, "id": obj.get("id", ""), "field": fld, "context": ctx}

    for v in feed.get("venues", []):
        out.append((VENUE, v.get("name", ""), at("feed.json", v, "nameEn", _ctx(sido=v.get("sido"), address=v.get("address")))))
    for p in feed.get("places", []):
        ven = venues.get(p.get("venueId")) or {}
        out.append((VENUE if p.get("venueId") else PLACE, p.get("name", ""),
                    at("feed.json", p, "nameEn", _ctx(sido=p.get("sido"), venue=ven.get("name")))))
    for h in feed.get("heritage", []):
        pl = places.get(h.get("placeId")) or {}
        out.append((HERITAGE, h.get("name", ""), at("feed.json", h, "nameEn", _ctx(
            designation=h.get("kind"), place=pl.get("name"), placeEn=pl.get("nameEn"), sido=pl.get("sido")))))
    for m in (markets or {}).get("markets", []):
        out.append((MARKET, m.get("name", ""), at("markets.json", m, "nameEn", _ctx(type=m.get("type"), sido=m.get("sido"), address=m.get("address")))))
    for e in feed.get("exhibitions", []):
        ven = venues.get(e.get("venueId")) or {}
        out.append((TITLE, e.get("title", ""), at("feed.json", e, "titleEn", _ctx(
            venue=ven.get("name"), venueEn=ven.get("nameEn"), sido=ven.get("sido"), place=e.get("place"),
            exhibitionKind=e.get("kind"), period=" ~ ".join(x for x in (e.get("start"), e.get("end")) if x)))))
    for p in (programs or {}).get("programs", []):
        base = _ctx(sido=p.get("sido"), gugun=p.get("gugun"), programKind=p.get("kind"))
        out.append((VENUE, p.get("place", ""), at("programs.json", p, "placeEn", dict(base, program=p.get("title", "")))))
        out.append((TITLE, p.get("title", ""), at("programs.json", p, "titleEn", _ctx(**base, place=p.get("place"), placeEn=p.get("placeEn"),
                                                                                 period=" ~ ".join(x for x in (p.get("start"), p.get("end")) if x)))))
    return out


def pending_items(r: Resolver, feed: dict | None, programs: dict | None, markets: dict | None) -> list[dict]:
    """[annotate] 뒤에 부른다. 피드에 있으면서 아직 영어가 없는 이름 (같은 이름은 하나로, where 를 모은다)."""
    missing = {ko for _, ko in r.misses}
    items: dict[str, dict] = {}
    for kind, ko, loc in locations(feed, programs, markets):
        ko = ko.strip()
        if ko not in missing:
            continue
        it = items.get(ko)
        if it is None:
            it = items[ko] = {"ko": ko, "kind": kind, "where": [], "context": loc["context"]}
        w = {"file": loc["file"], "id": loc["id"], "field": loc["field"]}
        if w not in it["where"]:
            it["where"].append(w)
    return list(items.values())


def merge_pending(lists: list[list[dict]]) -> list[dict]:
    """여러 폴더의 목록을 합친다. 갈래·이름 순으로 정렬 (날마다 같은 순서, diff 가 깔끔하도록)."""
    merged: dict[str, dict] = {}
    for items in lists:
        for it in items:
            prev = merged.get(it["ko"])
            if prev is None:
                merged[it["ko"]] = {**it, "where": list(it["where"])}
            else:
                prev["where"] += [w for w in it["where"] if w not in prev["where"]]
    out = sorted(merged.values(), key=lambda it: (it["kind"], it["ko"]))
    for it in out:
        it["where"].sort(key=lambda w: (w["file"], str(w["id"]), w["field"]))
    return out


def dump_pending(items: list[dict], feed_generated_at: str | None) -> str:
    """시각을 넣지 않는다 (목록이 같으면 파일도 같아 커밋이 생기지 않는다). feedGeneratedAt 은 이 목록을 만든 피드의 시각."""
    doc = {"feedGeneratedAt": feed_generated_at, "count": len(items), "items": items}
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def annotate_dicts(feed: dict | None, programs: dict | None, markets: dict | None, save: bool = True) -> Resolver:
    """build_feed.py 가 쓰기 전에 부른다. 용어집으로 새로 만든 이름을 캐시에 저장한다."""
    r = Resolver(Glossary.load(), load_cache(), load_overrides())
    t0 = time.time()
    annotate(r, feed, programs, markets)
    if save and r.added:
        write_atomic(TRANSLATIONS, dump_translations(r.cache))
    log(f"영어 이름: 용어집으로 새로 {sum(r.added.values())}건, 영어 없음 {len(set(r.misses))}건 ({time.time() - t0:.1f}초)")
    return r


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--feed-dir", action="append", default=[], required=True,
                    help="feed.json·programs.json·markets.json 이 있는 폴더 (여러 번 줄 수 있다)")
    ap.add_argument("--write-pending", nargs="?", const=str(PENDING), metavar="PATH",
                    help=f"아직 영어가 없는 이름을 JSON 으로 쓴다 (기본 {PENDING.relative_to(HERE.parent)})")
    ap.add_argument("--dry-run", action="store_true", help="피드와 캐시를 쓰지 않는다 (--write-pending 은 쓴다)")
    args = ap.parse_args()

    glossary = Glossary.load()
    r = Resolver(glossary, load_cache(), load_overrides())
    t0 = time.time()
    lists: list[list[dict]] = []
    generated_at = None
    for d in map(Path, args.feed_dir):
        docs = [load_json(d / f, None) for f in FEED_FILES]
        annotate(r, *docs)
        lists.append(pending_items(r, *docs))
        generated_at = generated_at or (docs[0] or {}).get("generatedAt")
        if args.dry_run:
            continue
        for name, doc in zip(FEED_FILES, docs):
            if doc is not None:
                # build_feed.py 와 같은 모양 (한 줄, 공백 없음)
                write_atomic(d / name, json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    if r.added and not args.dry_run:
        write_atomic(TRANSLATIONS, dump_translations(r.cache))
    pending = merge_pending(lists)
    if args.write_pending:
        path = Path(args.write_pending)
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomic(path, dump_pending(pending, generated_at))
        log(f"영어 없는 이름 {len(pending)}건 → {path}")
    log(f"영어 이름: 용어집으로 새로 {sum(r.added.values())}건, 영어 없음 {len(pending)}건 ({time.time() - t0:.1f}초)")
    for it in pending[:20]:
        log(f"  - {it['kind']}\t{it['ko']}")


if __name__ == "__main__":
    main()
