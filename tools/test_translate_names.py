"""tools/translate_names.py 시험. 로마자·갈래별 규칙은 앱에 있던 Kotlin 시험(EnglishNameTest)과 같은 사례를 쓴다.

python3 -m unittest discover -s tools -p 'test_*.py'
"""
import json
import tempfile
import unittest
from pathlib import Path

import translate_names as tn
from translate_names import HERITAGE, MARKET, PLACE, TITLE, VENUE

G = tn.Glossary.load()
EN = tn.EnglishName(G)


def local(ko, kind):
    return EN.local(ko, kind).en


class RomanizeTest(unittest.TestCase):
    def rr(self, s):
        return tn.romanize(s)

    def test_basic_syllables(self):
        for ko, en in [("한옥", "Hanok"), ("판소리", "Pansori"), ("국악", "Gugak"), ("불국사", "Bulguksa"), ("향교", "Hyanggyo"), ("정읍", "Jeongeup")]:
            self.assertEqual(en, self.rr(ko))

    def test_liaison(self):
        self.assertEqual("Seokguram", self.rr("석굴암"))
        self.assertEqual("Gyeolchoboeun", self.rr("결초보은"))
        self.assertEqual("Baranmanse", self.rr("발안만세"))

    def test_nasal_and_liquid_assimilation(self):
        for ko, en in [("종로", "Jongno"), ("신라", "Silla"), ("설날", "Seollal"), ("독립", "Dongnip"), ("왕십리", "Wangsimni"),
                       ("숭례문", "Sungnyemun"), ("강릉", "Gangneung"), ("백마", "Baengma"), ("청량리", "Cheongnyangni")]:
            self.assertEqual(en, self.rr(ko))

    def test_aspiration_and_palatalization(self):
        self.assertEqual("Joko", self.rr("좋고"))
        self.assertEqual("Mukho", self.rr("묵호"))
        self.assertEqual("Gachi", self.rr("같이"))

    def test_words_and_other_characters(self):
        self.assertEqual("Seoul Jongno 3ga", self.rr("서울 종로 3가"))
        self.assertEqual("seoul", tn.romanize("서울", capitalize=False))
        self.assertEqual(2, tn.syllables("한옥 A"))


class GlossaryTest(unittest.TestCase):
    def test_same_size_as_kotlin(self):
        # 앱의 NameGlossary.size 가 578 이었다 (옮기면서 빠진 항목이 없는지).
        self.assertEqual(578, G.size)
        self.assertEqual(1, G.version)

    def test_priority_name_over_word_over_region(self):
        self.assertEqual("Pungmul", G.exact["풍물"].en)
        self.assertEqual(tn.NAME, G.exact["세종대왕"].role)


class EnglishNameTest(unittest.TestCase):
    def test_markets(self):
        self.assertEqual("Namdaemun Market", local("남대문시장", MARKET))
        self.assertEqual("Chuncheon Nambu Market", local("춘천남부시장", MARKET))
        self.assertEqual("Hoengcheon Public Market", local("횡천공설시장(횡천시장)", MARKET))
        self.assertEqual("Hwagae Market", local("화개장터", MARKET))
        self.assertEqual("Arirang Street", local("아리랑거리", MARKET))
        self.assertEqual("Jumunjin Fish Market", local("주문진수산시장", MARKET))
        self.assertEqual("Geojin Traditional Market", local("거진전통시장", MARKET))
        self.assertFalse(EN.local("남대문시장", MARKET).needs_translation)

    def test_heritage_structure(self):
        self.assertEqual("Sungnyemun Gate, Seoul", local("서울 숭례문", HERITAGE))
        self.assertEqual("Dabotap Pagoda of Bulguksa Temple, Gyeongju", local("경주 불국사 다보탑", HERITAGE))
        self.assertEqual("Ten-story Stone Pagoda of Wongaksa Temple Site, Seoul", local("서울 원각사지 십층석탑", HERITAGE))
        self.assertEqual("Stone Standing Buddha in Jangjeong-ri, Ganghwa", local("강화 장정리 석조여래입상", HERITAGE))
        self.assertEqual("Ojukheon House, Gangneung", local("강릉 오죽헌", HERITAGE))
        self.assertEqual("Gyeongpodae Pavilion, Gangneung", local("강릉 경포대", HERITAGE))

    def test_heritage_object_needs_translation(self):
        l = EN.local("백자 철화포도원숭이문 항아리", HERITAGE)
        self.assertIsNone(l.en)
        self.assertTrue(l.needs_translation)
        # '문'(무늬)이 마지막 낱말이 아니면 문(Gate)으로 보지 않는다.
        self.assertIn("상감모란문", EN.debug_mixed("청자 상감모란문 항아리", HERITAGE))

    def test_venues(self):
        self.assertEqual("National Museum of Korea", local("국립중앙박물관", VENUE))
        self.assertEqual("Gyeongju National Museum", local("국립경주박물관", VENUE))
        self.assertEqual("Bokcheon Museum", local("복천박물관", VENUE))
        self.assertEqual("Namdo Local Food Museum", local("남도향토음식박물관", VENUE))
        self.assertEqual("Korea University Museum", local("고려대학교박물관", VENUE))
        self.assertEqual("Gallery Geurimson", local("갤러리 그림손", VENUE))
        self.assertEqual("Busan Municipal Museum", local("부산시립박물관", VENUE))

    def test_places(self):
        self.assertEqual("Gapsa Temple", local("갑사", PLACE))
        self.assertEqual("Changjeol Seowon", local("(사)창절서원", PLACE))
        self.assertEqual("Gangneung Hyanggyo", local("강릉향교", PLACE))
        self.assertEqual("Gangneung City", local("강릉시", PLACE))

    def test_title_glossary_only(self):
        self.assertEqual("Hyangeumjurye (Community Drinking Rite)", local("향음주례", TITLE))
        self.assertTrue(EN.local("종가의 정신-불천위제사", TITLE).needs_translation)

    def test_title_mixed_text_protects_glossary(self):
        self.assertEqual("Jongga의 정신-Bulcheonwi Ancestral Rite", EN.debug_mixed("종가의 정신-불천위제사", TITLE))
        self.assertEqual("Chungju Hyanggyo 꼬마 Seonbi의 Seonbi 풍류", EN.debug_mixed("충주향교 꼬마선비의 선비풍류", TITLE))
        self.assertEqual(
            "Bokcheon Museum 특별기획전 | 함께 달린 시간: 우리 곁의 말 이야기",
            EN.debug_mixed("[부산] 복천박물관 특별기획전 <함께 달린 시간: 우리 곁의 말 이야기>", TITLE),
        )
        self.assertIn("대전", EN.debug_mixed("백팔 노보이차 대전", TITLE))

    def test_numbers_in_titles_are_kept(self):
        # 옛 Kotlin 과 다른 점: 숫자·영어 낱말은 번역 대상이 아니다.
        self.assertEqual("2026 Pansori", local("2026 판소리", TITLE))

    def test_title_case_keeps_ordinals(self):
        self.assertEqual("35th Anniversary of the Show", tn.title_case("35th anniversary of the show"))
        self.assertEqual("“Arirang” and 2nd Concert", tn.title_case("“arirang” and 2nd concert"))


class ResolverTest(unittest.TestCase):
    def resolver(self, cache=None, overrides=None):
        return tn.Resolver(G, dict(cache or {}), dict(overrides or {}))

    def test_override_wins_over_cache_and_glossary(self):
        r = self.resolver(cache={"남대문시장": {"en": "Cached", "src": "glossary", "gv": G.version}}, overrides={"남대문시장": "Namdaemun Market (Seoul)"})
        self.assertEqual("Namdaemun Market (Seoul)", r.english("남대문시장", MARKET))
        self.assertEqual({}, r.added)

    def test_empty_override_means_no_english_and_not_pending(self):
        r = self.resolver(cache={"남대문시장": {"en": "Cached", "src": "claude", "gv": G.version}}, overrides={"남대문시장": ""})
        self.assertIsNone(r.english("남대문시장", MARKET))
        self.assertEqual([], r.misses)

    def test_cache_wins_over_glossary_when_same_version(self):
        r = self.resolver(cache={"남대문시장": {"en": "Cached Market", "src": "glossary", "gv": G.version}})
        self.assertEqual("Cached Market", r.english("남대문시장", MARKET))

    def test_stale_glossary_cache_is_rebuilt(self):
        r = self.resolver(cache={"남대문시장": {"en": "Old", "src": "glossary", "gv": G.version - 1}})
        self.assertEqual("Namdaemun Market", r.english("남대문시장", MARKET))
        self.assertEqual({"en": "Namdaemun Market", "src": "glossary", "gv": G.version}, r.cache["남대문시장"])

    def test_human_cache_survives_glossary_version(self):
        for src in ("claude", "review", "manual"):
            r = self.resolver(cache={"백자 달항아리": {"en": "White Porcelain Moon Jar", "src": src, "gv": G.version - 1}})
            self.assertEqual("White Porcelain Moon Jar", r.english("백자 달항아리", HERITAGE), src)

    def test_old_machine_translation_is_ignored(self):
        # 예전 기계 번역(src "mt")은 쓰지 않는다: 영어 없음 → pending → Claude 예약 작업이 다시 번역한다.
        r = self.resolver(cache={"함께 달린 시간": {"en": "Time We Ran Together", "src": "mt", "gv": G.version}})
        self.assertIsNone(r.english("함께 달린 시간", TITLE))
        self.assertEqual([(TITLE, "함께 달린 시간")], r.misses)

    def test_load_cache_drops_mt_and_empty(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.json"
            p.write_text(json.dumps({"가": {"en": "Ga", "src": "mt", "gv": 1}, "나": {"en": "Na", "src": "review", "gv": 1},
                                     "다": {"en": "", "src": "claude", "gv": 1}, "라": {"en": "Ra", "src": "glossary", "gv": 1}}), encoding="utf-8")
            self.assertEqual(["나", "라"], sorted(tn.load_cache(p)))

    def test_no_translation_without_glossary(self):
        r = self.resolver()
        self.assertIsNone(r.english("백자 철화매죽문 항아리", HERITAGE))
        self.assertIsNone(r.english("우리들의 밥상", TITLE))
        self.assertNotIn("우리들의 밥상", r.cache)  # 영어가 없는 이름은 캐시에 남기지 않는다
        self.assertEqual("Sungnyemun Gate, Seoul", r.english("서울 숭례문", HERITAGE))
        self.assertEqual({"glossary": 1}, r.added)
        self.assertEqual([(HERITAGE, "백자 철화매죽문 항아리"), (TITLE, "우리들의 밥상")], r.misses)



class FeedFieldsTest(unittest.TestCase):
    def test_annotate_adds_optional_fields(self):
        feed = {
            "version": 1,
            "venues": [{"id": "v1", "name": "국립중앙박물관"}],
            "places": [{"id": "p1", "name": "불국사", "venueId": ""}],
            "heritage": [{"id": "h1", "name": "경주 불국사 다보탑", "placeId": "p1"}, {"id": "h2", "name": "알 수 없는 유물", "placeId": "p1"}],
            "exhibitions": [{"id": "e1", "title": "판소리", "venueId": "v1"}],
        }
        programs = {"version": 1, "programs": [{"id": "x", "title": "향음주례", "place": "강릉향교"}]}
        markets = {"version": 1, "markets": [{"id": "m", "name": "남대문시장"}]}
        r = tn.Resolver(G, {}, {"알 수 없는 유물": ""})
        tn.annotate(r, feed, programs, markets)
        self.assertEqual("National Museum of Korea", feed["venues"][0]["nameEn"])
        self.assertEqual("Bulguksa Temple", feed["places"][0]["nameEn"])
        self.assertEqual("Dabotap Pagoda of Bulguksa Temple, Gyeongju", feed["heritage"][0]["nameEn"])
        self.assertNotIn("nameEn", feed["heritage"][1])  # 만들 수 없으면 필드가 없다 (앱은 한국어만)
        self.assertEqual("Pansori", feed["exhibitions"][0]["titleEn"])
        self.assertEqual("Hyangeumjurye (Community Drinking Rite)", programs["programs"][0]["titleEn"])
        self.assertEqual("Gangneung Hyanggyo", programs["programs"][0]["placeEn"])
        self.assertEqual("Namdaemun Market", markets["markets"][0]["nameEn"])
        # 형식은 하위 호환 (선택 필드만 더함): 버전은 그대로.
        self.assertEqual(1, feed["version"])

    def test_dump_is_sorted_one_line_per_name(self):
        text = tn.dump_translations({"나": {"en": "B", "src": "glossary", "gv": 1}, "가": {"en": "A", "src": "claude", "gv": 1}})
        lines = text.splitlines()
        self.assertEqual("{", lines[0])
        self.assertTrue(lines[1].startswith('"가"'))
        self.assertEqual(json.loads(text)["나"]["en"], "B")


class StoredFilesTest(unittest.TestCase):
    def test_cache_file_is_in_canonical_form(self):
        # 손으로 고쳐도 dump_translations 와 같은 모양이어야 diff 가 깔끔하다.
        text = tn.TRANSLATIONS.read_text(encoding="utf-8")
        cache = json.loads(text)
        self.assertEqual(tn.dump_translations(cache), text)
        for ko, e in cache.items():
            self.assertIn(e["src"], tn.CACHE_SOURCES, ko)
            self.assertTrue(e["en"] and not tn.has_hangul(e["en"]), ko)

    def test_overrides_file_reads(self):
        self.assertIsInstance(tn.load_json(tn.OVERRIDES, {}), dict)


class PendingTest(unittest.TestCase):
    def setUp(self):
        self.feed = {
            "version": 1, "generatedAt": "2026-12-02T03:31:05+09:00",
            "venues": [{"id": "v1", "name": "국립중앙박물관", "sido": "서울"}, {"id": "v2", "name": "새로운꿈의박물관", "sido": "부산"}],
            "places": [],
            "heritage": [{"id": "h1", "name": "백자 철화매죽문 항아리", "kind": "국보", "placeId": ""}],
            "exhibitions": [{"id": "e1", "title": "함께 달린 시간", "venueId": "v2", "start": "2026-12-01", "end": "2027-02-28", "kind": "기획"},
                            {"id": "e2", "title": "판소리", "venueId": "v1"}],
        }
        self.programs = {"programs": [{"id": "p1", "title": "함께 달린 시간", "place": "강릉향교", "kind": "체험", "sido": "강원"},
                                      {"id": "p2", "title": "함께 달린 시간", "place": "강릉향교", "kind": "체험", "sido": "강원"}]}

    def run_once(self, cache=None, overrides=None):
        r = tn.Resolver(G, dict(cache or {}), dict(overrides or {}))
        tn.annotate(r, self.feed, self.programs, None)
        return r, tn.pending_items(r, self.feed, self.programs, None)

    def test_only_names_without_english_with_where_and_context(self):
        r, items = self.run_once({"백자 철화매죽문 항아리": {"en": "White Porcelain Jar", "src": "claude", "gv": G.version}})
        by = {it["ko"]: it for it in items}
        self.assertEqual(["새로운꿈의박물관", "함께 달린 시간"], sorted(by))  # 캐시·용어집으로 된 것은 빠진다
        it = by["함께 달린 시간"]
        self.assertEqual("title", it["kind"])
        self.assertEqual([{"file": "feed.json", "id": "e1", "field": "titleEn"}, {"file": "programs.json", "id": "p1", "field": "titleEn"},
                          {"file": "programs.json", "id": "p2", "field": "titleEn"}], it["where"])
        self.assertEqual({"venue": "새로운꿈의박물관", "sido": "부산", "exhibitionKind": "기획", "period": "2026-12-01 ~ 2027-02-28"}, it["context"])
        self.assertNotIn("titleEn", self.feed["exhibitions"][0])

    def test_heritage_context_and_sorted_stable_dump(self):
        r, items = self.run_once()
        pending = tn.merge_pending([items, items])
        self.assertEqual([("heritage", "백자 철화매죽문 항아리"), ("title", "함께 달린 시간"), ("venue", "새로운꿈의박물관")],
                         [(it["kind"], it["ko"]) for it in pending])
        self.assertEqual("국보", pending[0]["context"]["designation"])
        self.assertEqual(3, len(pending[1]["where"]))  # 두 번 합쳐도 겹치지 않는다
        text = tn.dump_pending(pending, self.feed["generatedAt"])
        self.assertEqual(text, tn.dump_pending(tn.merge_pending([list(reversed(items))]), self.feed["generatedAt"]))
        doc = json.loads(text)
        self.assertEqual({"feedGeneratedAt": "2026-12-02T03:31:05+09:00", "count": 3}, {k: doc[k] for k in ("feedGeneratedAt", "count")})

    def test_empty_when_all_translated(self):
        cache = {k: {"en": "X", "src": "claude", "gv": G.version} for k in ("새로운꿈의박물관", "함께 달린 시간", "백자 철화매죽문 항아리")}
        r, items = self.run_once(cache)
        self.assertEqual([], items)
        self.assertEqual({"feedGeneratedAt": None, "count": 0, "items": []}, json.loads(tn.dump_pending([], None)))

    def test_cli_writes_feed_and_pending(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "feed.json").write_text(json.dumps(self.feed, ensure_ascii=False), encoding="utf-8")
            out = d / "pending.json"
            import subprocess, sys
            subprocess.run([sys.executable, str(tn.HERE / "translate_names.py"), "--feed-dir", str(d), "--dry-run", "--write-pending", str(out)],
                           check=True, capture_output=True)
            doc = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual("2026-12-02T03:31:05+09:00", doc["feedGeneratedAt"])
            self.assertIn("함께 달린 시간", [it["ko"] for it in doc["items"]])


if __name__ == "__main__":
    unittest.main()
