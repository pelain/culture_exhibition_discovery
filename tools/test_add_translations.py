"""tools/add_translations.py 시험.

python3 -m unittest discover -s tools -p 'test_*.py'
"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import add_translations as at
import translate_names as tn

GLOSSARY = json.loads(tn.GLOSSARY.read_text(encoding="utf-8"))
TERMS = at.protected_terms(GLOSSARY)


class CheckEnTest(unittest.TestCase):
    def errs(self, ko, en, note="", kind=None):
        return at.check_en(ko, en, TERMS, note, kind)[0]

    def warns(self, ko, en, note="", kind=None):
        return at.check_en(ko, en, TERMS, note, kind)[1]

    def test_good_names_pass(self):
        self.assertEqual([], self.errs("사물놀이 진쇠 창단 35주년 기념공연: 사물놀이 진쇠", "Samulnori Jinsoe 35th Anniversary Concert"))
        self.assertEqual([], self.warns("사물놀이 진쇠 창단 35주년 기념공연: 사물놀이 진쇠", "Samulnori Jinsoe 35th Anniversary Concert", kind="title"))
        self.assertEqual([], self.errs("강릉향교", "Gangneung Hyanggyo"))
        self.assertEqual([], self.errs("경주 고택", "Historic House, Gyeongju"))  # 허용 표현

    def test_characters_and_spacing(self):
        self.assertTrue(any("한글" in e for e in self.errs("민요삼천리", "Minyo 삼천리")))
        self.assertTrue(any("쓸 수 없는 글자" in e for e in self.errs("연영演英", "Yeonyeong 演英")))
        self.assertTrue(any("공백" in e for e in self.errs("가나", " Gana")))
        self.assertTrue(any("두 칸" in e for e in self.errs("가나", "Ga  Na")))
        self.assertTrue(any("따옴표" in e for e in self.errs("가나", "“Gana”")))
        self.assertEqual(["en 이 비었다"], self.errs("가나", "  "))
        self.assertEqual([], self.errs("가나", "Café Ōsaka – Seoul · Busan"))

    def test_length(self):
        self.assertTrue(any("너무 길다" in e for e in self.errs("가나", "A" * 151)))
        self.assertTrue(any("길다" in w for w in self.warns("가나", "A" * 101)))

    def test_glossary_terms_and_exception_note(self):
        e = self.errs("사물놀이 진쇠", "Percussion Quartet Jinsoe")
        self.assertTrue(any("Samulnori" in m for m in e), e)
        w = self.warns("서울돈화문국악당", "Seoul Donhwamun Traditional Theater", note="glossary-exception: 기관 공식 영문명")
        self.assertEqual([], self.errs("서울돈화문국악당", "Seoul Donhwamun Theater", note="glossary-exception: 기관 공식 영문명"))
        self.assertEqual([], [m for m in w if "국악" in m])  # 국악 → Traditional Music 허용 표현이 있어 경고도 없다
        # 두 글자 말이 다른 낱말 속에 있으면 보지 않는다 (유한지 = 사람 이름)
        self.assertEqual([], self.errs("유한지 필 글씨", "Calligraphy by Yu Han-ji"))

    def test_soft_warnings(self):
        self.assertTrue(any("숫자 35" in w for w in self.warns("창단 35주년", "Founding Anniversary")))
        self.assertTrue(any("소문자" in w for w in self.warns("가나", "gana")))
        self.assertTrue(any("마침표" in w for w in self.warns("가나", "Gana.")))
        self.assertTrue(any("제목식" in w for w in self.warns("함께 달린 시간", "Time we ran together", kind="title")))


class ParseTest(unittest.TestCase):
    def test_json_object_list_and_tsv(self):
        self.assertEqual([{"ko": "가", "en": "Ga", "note": ""}, {"ko": "나", "en": "Na", "note": "n"}],
                         at.parse_input('{"가": "Ga", "나": {"en": "Na", "note": "n"}}'))
        self.assertEqual([{"ko": "가", "en": "Ga", "note": ""}], at.parse_input('[{"ko": "가", "en": "Ga"}]'))
        self.assertEqual([{"ko": "가", "en": "Ga", "note": ""}, {"ko": "나", "en": "Na", "note": "x"}],
                         at.parse_input("# 주석\n가\tGa\n\n나\tNa\tx\n"))

    def test_bad_input(self):
        for text in ('{"가": 1}', '[{"ko": "가"}]', '"x"', "가 Ga\n"):
            with self.assertRaises(ValueError, msg=text):
                at.parse_input(text)


class MainTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.tr = d / "translations_en.json"
        self.tr.write_text(tn.dump_translations({
            "강릉향교": {"en": "Gangneung Hyanggyo", "src": "glossary", "gv": 1},
            "민요삼천리": {"en": "Minyo Samcheonri (Folk Songs from Every Corner of Korea)", "src": "review", "gv": 1},
            "옛 이름": {"en": "Old Machine Name", "src": "mt", "gv": 1},
        }), encoding="utf-8")
        self.ov = d / "overrides_en.json"
        self.ov.write_text(json.dumps({"_설명": "x", "고정": "Fixed"}, ensure_ascii=False), encoding="utf-8")
        self.pending = d / "pending_en.json"
        self.pending.write_text(tn.dump_pending([{"ko": "함께 달린 시간", "kind": "title", "where": [], "context": {}},
                                                 {"ko": "새로운꿈의박물관", "kind": "venue", "where": [], "context": {}}], None), encoding="utf-8")
        self.inp = d / "new.json"

    def tearDown(self):
        self.tmp.cleanup()

    def run_main(self, data, *flags):
        self.inp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = at.main([str(self.inp), "--translations", str(self.tr), "--overrides", str(self.ov), "--pending", str(self.pending), *flags])
        return code, out.getvalue()

    def cache(self):
        return json.loads(self.tr.read_text(encoding="utf-8"))

    def test_merge_as_claude_in_canonical_form(self):
        code, out = self.run_main({"함께 달린 시간": "Time We Ran Together", "새로운꿈의박물관": "Museum of New Dreams"})
        self.assertEqual(0, code, out)
        c = self.cache()
        self.assertEqual({"en": "Time We Ran Together", "src": "claude", "gv": GLOSSARY["version"]}, c["함께 달린 시간"])
        self.assertNotIn("옛 이름", c)  # 예전 기계 번역은 쓸 때 빠진다
        self.assertEqual(tn.dump_translations(c), self.tr.read_text(encoding="utf-8"))
        self.assertIn("아직 남은 것 0건", out)

    def test_check_only_writes_nothing(self):
        before = self.tr.read_text(encoding="utf-8")
        code, out = self.run_main({"함께 달린 시간": "Time We Ran Together"}, "--check")
        self.assertEqual(0, code, out)
        self.assertEqual(before, self.tr.read_text(encoding="utf-8"))

    def test_error_writes_nothing(self):
        before = self.tr.read_text(encoding="utf-8")
        code, out = self.run_main({"함께 달린 시간": "Time We Ran Together", "새로운꿈의박물관": "새 Museum"})
        self.assertEqual(1, code)
        self.assertIn("ERROR", out)
        self.assertEqual(before, self.tr.read_text(encoding="utf-8"))

    def test_human_entry_needs_replace_glossary_entry_does_not(self):
        code, out = self.run_main({"민요삼천리": "Minyo Samcheolli"})
        self.assertEqual(1, code)
        self.assertIn("--replace", out)
        code, out = self.run_main({"민요삼천리": "Minyo Samcheolli"}, "--replace")
        self.assertEqual(0, code, out)
        self.assertEqual("claude", self.cache()["민요삼천리"]["src"])
        code, out = self.run_main({"강릉향교": "Gangneung Hyanggyo (Confucian School)"})
        self.assertEqual(0, code, out)
        self.assertEqual("claude", self.cache()["강릉향교"]["src"])

    def test_warnings_for_unknown_and_overridden(self):
        code, out = self.run_main({"없는 이름": "Unknown Name", "고정": "Other"})
        self.assertEqual(0, code, out)
        self.assertIn("pending_en.json 에 없는", out)
        self.assertIn("overrides_en.json", out)

    def test_bad_input_is_2(self):
        self.inp.write_text("{깨짐", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(2, at.main([str(self.inp), "--translations", str(self.tr)]))


if __name__ == "__main__":
    unittest.main()
