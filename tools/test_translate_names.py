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


class FakeMt:
    def __init__(self, table):
        self.table = table
        self.asked = []

    def __call__(self, korean):
        self.asked.append(korean)
        return self.table.get(korean)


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
        self.assertFalse(EN.local("남대문시장", MARKET).needs_mt)

    def test_heritage_structure(self):
        self.assertEqual("Sungnyemun Gate, Seoul", local("서울 숭례문", HERITAGE))
        self.assertEqual("Dabotap Pagoda of Bulguksa Temple, Gyeongju", local("경주 불국사 다보탑", HERITAGE))
        self.assertEqual("Ten-story Stone Pagoda of Wongaksa Temple Site, Seoul", local("서울 원각사지 십층석탑", HERITAGE))
        self.assertEqual("Stone Standing Buddha in Jangjeong-ri, Ganghwa", local("강화 장정리 석조여래입상", HERITAGE))
        self.assertEqual("Ojukheon House, Gangneung", local("강릉 오죽헌", HERITAGE))
        self.assertEqual("Gyeongpodae Pavilion, Gangneung", local("강릉 경포대", HERITAGE))

    def test_heritage_object_needs_mt(self):
        l = EN.local("백자 철화포도원숭이문 항아리", HERITAGE)
        self.assertIsNone(l.en)
        self.assertTrue(l.needs_mt)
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
        self.assertTrue(EN.local("종가의 정신-불천위제사", TITLE).needs_mt)

    def test_title_mixed_text_protects_glossary(self):
        self.assertEqual("Jongga의 정신-Bulcheonwi Ancestral Rite", EN.debug_mixed("종가의 정신-불천위제사", TITLE))
        self.assertEqual("Chungju Hyanggyo 꼬마 Seonbi의 Seonbi 풍류", EN.debug_mixed("충주향교 꼬마선비의 선비풍류", TITLE))
        self.assertEqual(
            "Bokcheon Museum 특별기획전 | 함께 달린 시간: 우리 곁의 말 이야기",
            EN.debug_mixed("[부산] 복천박물관 특별기획전 <함께 달린 시간: 우리 곁의 말 이야기>", TITLE),
        )
        self.assertIn("대전", EN.debug_mixed("백팔 노보이차 대전", TITLE))

    def test_numbers_in_titles_need_no_mt(self):
        # 옛 Kotlin 과 다른 점: 숫자·영어 낱말은 번역 대상이 아니다.
        self.assertEqual("2026 Pansori", local("2026 판소리", TITLE))

    def test_mt_whole_with_protected_terms(self):
        mt = FakeMt({"Jongga의 정신-Bulcheonwi Ancestral Rite": "The spirit of Jongga - Bulcheonwi ancestral rite."})
        self.assertEqual("The Spirit of Jongga - Bulcheonwi Ancestral Rite", EN.english("종가의 정신-불천위제사", TITLE, mt))

    def test_mt_falls_back_to_spans_when_term_lost(self):
        mt = FakeMt({"Jongga의 정신-Bulcheonwi Ancestral Rite": "Spirit of the head family - memorial service", "정신-": "Spirit -"})
        self.assertEqual("Jongga Spirit - Bulcheonwi Ancestral Rite", EN.english("종가의 정신-불천위제사", TITLE, mt))

    def test_mt_garbage_gives_none(self):
        mt = FakeMt({"우리들의 밥상": "우리들의 밥상"})
        self.assertIsNone(EN.english("우리들의 밥상", TITLE, mt))
        self.assertIsNone(EN.english("우리들의 밥상", TITLE, None))

    def test_quoted_segments_are_wrapped(self):
        mt = FakeMt({"Bokcheon Museum 특별기획전": "Bokcheon Museum Special Exhibition", "함께 달린 시간": "Time we ran together"})
        self.assertEqual("Bokcheon Museum Special Exhibition “Time We Ran Together”", EN.english("복천박물관 특별기획전 <함께 달린 시간>", TITLE, mt))

    def test_heritage_mt_keeps_region_and_glossary(self):
        mt = FakeMt({"White Porcelain 철화매죽문 Jar": "White porcelain jar with plum and bamboo design in underglaze iron"})
        self.assertEqual("White Porcelain Jar with Plum and Bamboo Design in Underglaze Iron", EN.english("백자 철화매죽문 항아리", HERITAGE, mt))
        mt2 = FakeMt({"구황동 금제여래좌상": "Gold Seated Buddha from Guhwang-dong"})
        self.assertEqual("Gold Seated Buddha from Guhwang-dong, Gyeongju", EN.english("경주 구황동 금제여래좌상", HERITAGE, mt2))

    def test_local_names_need_no_mt(self):
        mt = FakeMt({})
        self.assertEqual("Namdaemun Market", EN.english("남대문시장", MARKET, mt))
        self.assertEqual([], mt.asked)

    def test_validity(self):
        self.assertFalse(tn.valid("", "가"))
        self.assertFalse(tn.valid("한글 남음", "한글"))
        self.assertFalse(tn.valid("the the the the", "가나"))
        self.assertTrue(tn.valid("Our Table", "우리들의 밥상"))


class ResolverTest(unittest.TestCase):
    def resolver(self, cache=None, overrides=None, mt=None):
        return tn.Resolver(G, dict(cache or {}), dict(overrides or {}), mt)

    def test_override_wins_over_cache_and_glossary(self):
        r = self.resolver(cache={"남대문시장": {"en": "Cached", "src": "glossary", "gv": G.version}}, overrides={"남대문시장": "Namdaemun Market (Seoul)"})
        self.assertEqual("Namdaemun Market (Seoul)", r.english("남대문시장", MARKET))
        self.assertEqual({}, r.added)

    def test_cache_wins_over_glossary_when_same_version(self):
        r = self.resolver(cache={"남대문시장": {"en": "Cached Market", "src": "glossary", "gv": G.version}})
        self.assertEqual("Cached Market", r.english("남대문시장", MARKET))

    def test_stale_glossary_cache_is_rebuilt(self):
        r = self.resolver(cache={"남대문시장": {"en": "Old", "src": "glossary", "gv": G.version - 1}})
        self.assertEqual("Namdaemun Market", r.english("남대문시장", MARKET))
        self.assertEqual({"en": "Namdaemun Market", "src": "glossary", "gv": G.version}, r.cache["남대문시장"])

    def test_human_cache_survives_glossary_version(self):
        r = self.resolver(cache={"백자 달항아리": {"en": "White Porcelain Moon Jar", "src": "claude", "gv": G.version - 1}})
        self.assertEqual("White Porcelain Moon Jar", r.english("백자 달항아리", HERITAGE))

    def test_mt_result_is_cached_and_miss_is_not(self):
        mt = FakeMt({"함께 달린 시간": "Time we ran together"})
        r = self.resolver(mt=mt)
        self.assertEqual("Time We Ran Together", r.english("함께 달린 시간", TITLE))
        self.assertEqual({"en": "Time We Ran Together", "src": "mt", "gv": G.version}, r.cache["함께 달린 시간"])
        self.assertIsNone(r.english("우리들의 밥상", TITLE))
        self.assertNotIn("우리들의 밥상", r.cache)
        self.assertEqual([(TITLE, "우리들의 밥상")], r.misses)

    def test_heritage_is_not_machine_translated(self):
        # 작은 공개 모델은 유물 이름을 엉뚱하게 옮긴다. 국보·보물은 사람이 채운다 (--pending).
        mt = FakeMt({"White Porcelain 철화매죽문 Jar": "White porcelain jar with plum and bamboo design in underglaze iron"})
        r = self.resolver(mt=mt)
        self.assertIsNone(r.english("백자 철화매죽문 항아리", HERITAGE))
        self.assertEqual([], mt.asked)

    def test_without_mt_only_glossary(self):
        r = self.resolver()
        self.assertIsNone(r.english("백자 철화매죽문 항아리", HERITAGE))
        self.assertEqual("Sungnyemun Gate, Seoul", r.english("서울 숭례문", HERITAGE))
        self.assertEqual({"glossary": 1}, r.added)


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
        r = tn.Resolver(G, {}, {"알 수 없는 유물": ""}, None)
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
            self.assertIn(e["src"], ("glossary", "claude", "mt", "manual", "review"), ko)
            self.assertTrue(e["en"] and not tn.has_hangul(e["en"]), ko)

    def test_overrides_file_reads(self):
        self.assertIsInstance(tn.load_json(tn.OVERRIDES, {}), dict)


def write_final(daily, date, items):
    d = daily / date
    d.mkdir(parents=True, exist_ok=True)
    (d / "final.json").write_text(json.dumps({"date": date, "reviewedAt": date + "T09:00:00+09:00", "reviewer": "test",
                                              "items": items}, ensure_ascii=False), encoding="utf-8")


class ReviewLayerTest(unittest.TestCase):
    """daily/*/final.json (바깥 검토 도구가 올린 것): 덮어쓰기 다음, 캐시 앞."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.daily = Path(self.tmp.name) / "daily"

    def tearDown(self):
        self.tmp.cleanup()

    def test_later_date_wins_and_only_valid_statuses(self):
        write_final(self.daily, "2026-11-29", [{"ko": "가", "en": "Old", "status": "fixed"}, {"ko": "나", "en": "Na", "status": "ok"}])
        write_final(self.daily, "2026-11-30", [{"ko": "가", "en": "New", "status": "fixed"}, {"ko": "다", "en": "Da", "status": "added"},
                                               {"ko": "라", "en": "Ra", "status": "rejected"}, {"ko": "마", "en": "", "status": "ok"}])
        (self.daily / "2026-11-28").mkdir()
        (self.daily / "2026-11-28" / "final.json").write_text("{깨진", encoding="utf-8")  # 깨진 파일은 건너뛴다
        (self.daily / "notes").mkdir()
        self.assertEqual({"가": "New", "나": "Na", "다": "Da"}, tn.load_reviews(self.daily))
        self.assertEqual({}, tn.load_reviews(Path(self.tmp.name) / "없음"))

    def test_precedence_override_then_review_then_cache(self):
        cache = {"남대문시장": {"en": "Cached", "src": "claude", "gv": G.version},
                 "동대문시장": {"en": "Cached D", "src": "claude", "gv": G.version}}
        r = tn.Resolver(G, cache, {"남대문시장": "Override"}, None, {"남대문시장": "Reviewed", "동대문시장": "Reviewed D",
                                                                     "백자 철화매죽문 항아리": "White Porcelain Jar with Plum and Bamboo Design in Underglaze Iron"})
        self.assertEqual("Override", r.english("남대문시장", MARKET))
        self.assertEqual("Reviewed D", r.english("동대문시장", MARKET))
        self.assertEqual("White Porcelain Jar with Plum and Bamboo Design in Underglaze Iron", r.english("백자 철화매죽문 항아리", HERITAGE))
        self.assertEqual({}, r.added)
        self.assertEqual([], r.misses)

    def test_fold_into_cache_as_review_and_survives_glossary_version(self):
        cache = {"가": {"en": "Ga", "src": "mt", "gv": 1}, "나": {"en": "Na", "src": "review", "gv": 1}}
        n = tn.fold_reviews(cache, {"가": "Ga Fixed", "나": "Na", "다": "Da"}, G.version)
        self.assertEqual(2, n)  # 나 는 이미 같다
        self.assertEqual({"en": "Ga Fixed", "src": "review", "gv": G.version}, cache["가"])
        self.assertEqual("review", cache["다"]["src"])
        r = tn.Resolver(G, {"남대문시장": {"en": "Reviewed", "src": "review", "gv": G.version - 1}}, {})
        self.assertEqual("Reviewed", r.english("남대문시장", MARKET))  # 사람 출처처럼 용어집이 바뀌어도 남는다


class DailyRawTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.daily = Path(self.tmp.name) / "daily"
        self.feed = {
            "version": 1,
            "venues": [{"id": "v1", "name": "국립중앙박물관", "sido": "서울"}, {"id": "v2", "name": "새박물관", "sido": "부산"}],
            "places": [],
            "heritage": [{"id": "h1", "name": "백자 철화매죽문 항아리", "kind": "국보", "placeId": ""}],
            "exhibitions": [{"id": "e1", "title": "함께 달린 시간", "venueId": "v2", "start": "2026-12-01", "end": "2027-02-28", "kind": "기획"},
                            {"id": "e2", "title": "판소리", "venueId": "v1"}],
        }
        self.programs = {"programs": [{"id": "p1", "title": "함께 달린 시간", "place": "강릉향교", "kind": "체험", "sido": "강원"}]}

    def tearDown(self):
        self.tmp.cleanup()

    def run_once(self, cache, mt=None):
        r = tn.Resolver(G, cache, {}, mt)
        tn.annotate(r, self.feed, self.programs, None)
        return r, tn.daily_items(r, self.feed, self.programs, None)

    def test_only_new_and_pending_with_where_and_context(self):
        cache = {"국립중앙박물관": {"en": "National Museum of Korea", "src": "claude", "gv": G.version},
                 "판소리": {"en": "Pansori", "src": "glossary", "gv": G.version}}
        r, items = self.run_once(cache, FakeMt({"함께 달린 시간": "Time we ran together"}))
        by = {it["ko"]: it for it in items}
        self.assertNotIn("국립중앙박물관", by)  # 캐시에서 온 것은 검토 대상이 아니다
        self.assertNotIn("판소리", by)
        self.assertEqual({"en": "Time We Ran Together", "src": "mt", "kind": "title"},
                         {k: by["함께 달린 시간"][k] for k in ("en", "src", "kind")})
        self.assertEqual([{"file": "feed.json", "id": "e1", "field": "titleEn"}, {"file": "programs.json", "id": "p1", "field": "titleEn"}],
                         by["함께 달린 시간"]["where"])
        self.assertEqual({"venue": "새박물관", "sido": "부산", "exhibitionKind": "기획", "period": "2026-12-01 ~ 2027-02-28"},
                         {k: v for k, v in by["함께 달린 시간"]["context"].items() if k != "venueEn"})
        self.assertEqual("glossary", by["강릉향교"]["src"])
        self.assertEqual("Gangneung Hyanggyo", by["강릉향교"]["en"])
        self.assertEqual({"en": None, "src": "none", "kind": "heritage"}, {k: by["백자 철화매죽문 항아리"][k] for k in ("en", "src", "kind")})
        self.assertEqual("국보", by["백자 철화매죽문 항아리"]["context"]["designation"])

    def test_write_raw_empty_and_merge_same_day(self):
        now = tn.datetime(2026, 11, 29, 18, 30, tzinfo=tn.timezone.utc)  # 한국 시간 11-30 03:30
        p = tn.write_daily_raw([], G.version, daily_dir=self.daily, now=now)
        self.assertEqual(self.daily / "2026-11-30" / "raw.json", p)
        doc = json.loads(p.read_text(encoding="utf-8"))
        self.assertEqual({"date": "2026-11-30", "generatedAt": "2026-11-30T03:30:00+09:00", "glossaryVersion": G.version, "items": []}, doc)
        a = {"ko": "가", "en": None, "src": "none", "kind": "title", "where": [{"file": "feed.json", "id": "e1", "field": "titleEn"}], "context": {}}
        tn.write_daily_raw([a], G.version, daily_dir=self.daily, now=now)
        b = {"ko": "가", "en": "Ga", "src": "mt", "kind": "title", "where": [{"file": "programs.json", "id": "p1", "field": "titleEn"}], "context": {}}
        c = {"ko": "나", "en": "Na", "src": "glossary", "kind": "venue", "where": [], "context": {}}
        tn.write_daily_raw([b, c], G.version, daily_dir=self.daily, now=now)
        items = json.loads(p.read_text(encoding="utf-8"))["items"]
        self.assertEqual(["가", "나"], [it["ko"] for it in items])
        self.assertEqual(("Ga", "mt"), (items[0]["en"], items[0]["src"]))
        self.assertEqual(2, len(items[0]["where"]))

    def test_reviewed_names_are_not_raw_again(self):
        r = tn.Resolver(G, {}, {}, None, {"백자 철화매죽문 항아리": "White Porcelain Jar", "강릉향교": "Gangneung Hyanggyo",
                                         "새박물관": "New Museum", "함께 달린 시간": "Time We Ran Together"})
        tn.annotate(r, self.feed, self.programs, None)
        kos = [it["ko"] for it in tn.daily_items(r, self.feed, self.programs, None)]
        self.assertEqual(["국립중앙박물관", "판소리"], sorted(kos))  # 이 시험의 빈 캐시에서 용어집으로 새로 만든 것만

    def test_kst_date(self):
        self.assertEqual("2026-11-30", tn.kst_today(tn.datetime(2026, 11, 29, 15, 0, tzinfo=tn.timezone.utc)))
        self.assertEqual("2026-11-29", tn.kst_today(tn.datetime(2026, 11, 29, 14, 59, tzinfo=tn.timezone.utc)))


if __name__ == "__main__":
    unittest.main()
