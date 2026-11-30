"""tools/check_names_final.py 시험 (영어 이름 검토 결과 확인).

python3 -m unittest discover -s tools -p 'test_*.py'
"""
import json
import tempfile
import unittest
from pathlib import Path

import check_names_final as cf

DATE = "2026-11-30"
RAW = {
    "date": DATE, "generatedAt": DATE + "T03:31:02+09:00", "glossaryVersion": 1,
    "items": [
        {"ko": "강릉향교", "en": "Gangneung Hyanggyo", "src": "glossary", "kind": "venue", "where": [], "context": {}},
        {"ko": "함께 달린 시간", "en": "Time we Ran Together", "src": "mt", "kind": "title", "where": [], "context": {}},
        {"ko": "백자 철화매죽문 항아리", "en": None, "src": "none", "kind": "heritage", "where": [], "context": {}},
    ],
}
GOOD = [
    {"ko": "강릉향교", "en": "Gangneung Hyanggyo", "status": "ok"},
    {"ko": "함께 달린 시간", "en": "Time We Ran Together", "status": "fixed", "note": "title case"},
    {"ko": "백자 철화매죽문 항아리", "en": "White Porcelain Jar with Plum and Bamboo Design in Underglaze Iron", "status": "added"},
]


class CheckFinalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.daily = Path(self.tmp.name)
        (self.daily / DATE).mkdir()
        self.write("raw.json", RAW)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, doc):
        (self.daily / DATE / name).write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")

    def final(self, items, **top):
        doc = {"date": DATE, "reviewedAt": DATE + "T09:12:00+09:00", "reviewer": "review-agent"}
        doc.update(top)
        doc["items"] = items
        self.write("final.json", doc)
        return cf.check(DATE, self.daily)

    def errors(self, items, **top):
        return "\n".join(self.final(items, **top)[0])

    def test_good_final_passes(self):
        errs, warns, stats = self.final(GOOD)
        self.assertEqual([], errs)
        self.assertEqual({"ok": 1, "fixed": 1, "added": 1}, stats)

    def test_missing_files(self):
        errs, _, _ = cf.check(DATE, self.daily)
        self.assertIn("final.json 가 없다", errs[0])
        errs, _, _ = cf.check("2026-01-01", self.daily)
        self.assertIn("raw.json 가 없다", errs[0])
        (self.daily / DATE / "final.json").write_text("{", encoding="utf-8")
        self.assertIn("올바른 JSON 이 아니다", cf.check(DATE, self.daily)[0][0])

    def test_empty_raw_needs_no_final(self):
        self.write("raw.json", dict(RAW, items=[]))
        errs, warns, _ = cf.check(DATE, self.daily)
        self.assertEqual([], errs)
        self.assertIn("필요 없다", warns[0])

    def test_schema(self):
        e = self.errors(GOOD, date="2026-11-29", reviewedAt="어제", reviewer="", extra=1)
        for m in ("date 가", "reviewedAt", "reviewer 가 비었다", "모르는 키 'extra'"):
            self.assertIn(m, e)
        self.assertIn("모르는 키 'src'", self.errors([dict(GOOD[0], src="x")] + GOOD[1:]))
        self.assertIn("status 'maybe'", self.errors([dict(GOOD[0], status="maybe")] + GOOD[1:]))

    def test_coverage_exactly_once(self):
        self.assertIn("'백자 철화매죽문 항아리' 가 final.json 에 없다", self.errors(GOOD[:2]))
        self.assertIn("두 번", self.errors(GOOD + [GOOD[0]]))
        self.assertIn("raw.json 에 없는 이름", self.errors(GOOD + [{"ko": "없는 이름", "en": "X", "status": "added"}]))

    def test_status_must_match_change(self):
        self.assertIn("'ok' 인데 en 이 raw 와 다르다", self.errors([dict(GOOD[0], en="Gangneung Hyanggyo School")] + GOOD[1:]))
        self.assertIn("'fixed' 인데 en 이 raw 와 같다", self.errors([GOOD[0], dict(GOOD[1], en="Time we Ran Together")] + GOOD[2:]))
        self.assertIn("status 'added'", self.errors(GOOD[:2] + [dict(GOOD[2], status="fixed")]))
        self.assertIn("'ok'(그대로) 또는 'fixed'", self.errors([dict(GOOD[0], status="added")] + GOOD[1:]))

    def test_english_text_rules(self):
        def bad(en):
            return self.errors(GOOD[:2] + [dict(GOOD[2], en=en)])
        self.assertIn("en 이 비었다", bad(" "))
        self.assertIn("한글이 남았다", bad("White Porcelain 항아리"))
        self.assertIn("쓸 수 없는 글자", bad("White Porcelain Jar 白磁"))
        self.assertIn("앞뒤에 공백", bad("White Porcelain Jar "))
        self.assertIn("두 칸", bad("White  Porcelain Jar"))
        self.assertIn("따옴표로 감쌌다", bad("“White Porcelain Jar”"))
        self.assertIn("너무 길다", bad("White Porcelain Jar " * 10 + "End"))
        self.assertEqual([], self.final(GOOD[:2] + [dict(GOOD[2], en="Jar of Hwaŏmsa with “Plum” Design – Joseon")])[0])

    def test_glossary_terms(self):
        e = self.errors([dict(GOOD[0], en="Gangneung Confucian School", status="fixed")] + GOOD[1:])
        self.assertIn("'향교' 은 용어집대로 'Hyanggyo'", e)
        # 공식 영어 이름이 따로 있으면 note 로 알리고 경고로 낮춘다
        errs, warns, _ = self.final([dict(GOOD[0], en="Gangneung Confucian School", status="fixed",
                                          note="glossary-exception: 공식 영문 표기")] + GOOD[1:])
        self.assertEqual([], errs)
        self.assertTrue(any("Hyanggyo" in w for w in warns))

    def test_term_matching_boundaries(self):
        terms = cf.protected_terms(json.loads(cf.GLOSSARY.read_text(encoding="utf-8")))
        self.assertEqual(("Hyanggyo",), terms["향교"])
        self.assertEqual("Gyeongbokgung", terms["경복궁"][0])
        self.assertTrue(cf._mentions("도산서원", "서원"))
        self.assertFalse(cf._mentions("김홍도 필 서원아집도", "서원"))  # 다른 말 속의 글자
        self.assertFalse(cf._mentions("유한지 예서", "한지"))
        self.assertTrue(cf._mentions("전통 한지 공예", "한지"))
        self.assertEqual([], cf.check_en("정읍 김명관 고택", "Kim Myeong-gwan Historic House, Jeongeup", terms, "")[0])

    def test_keep_words_are_in_glossary(self):
        words = dict(json.loads(cf.GLOSSARY.read_text(encoding="utf-8"))["words"])
        for ko in cf.KEEP_WORDS:
            self.assertIn(ko, words)

    def test_correction_of_earlier_date(self):
        (self.daily / "2026-11-28").mkdir()
        (self.daily / "2026-11-28" / "raw.json").write_text(json.dumps({"items": [{"ko": "옛 이름", "en": "Old Name"}]}, ensure_ascii=False),
                                                             encoding="utf-8")
        fix = {"ko": "옛 이름", "en": "Better Old Name", "status": "fixed", "note": "2026-11-28 정정"}
        self.assertEqual([], self.final(GOOD + [fix])[0])
        self.assertIn("정정은 status 'fixed'", self.errors(GOOD + [dict(fix, status="ok")]))
        # 빈 raw 인 날에도 정정만 올릴 수 있다
        self.write("raw.json", dict(RAW, items=[]))
        self.assertEqual([], self.final([fix])[0])

    def test_warnings_do_not_fail(self):
        errs, warns, _ = self.final(GOOD[:2] + [dict(GOOD[2], en="white porcelain jar.")])
        self.assertEqual([], errs)
        self.assertTrue(any("소문자" in w for w in warns))
        self.assertTrue(any("마침표" in w for w in warns))


if __name__ == "__main__":
    unittest.main()
