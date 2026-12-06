"""build_feed.py 단위 시험 (표준 라이브러리만).

    python3 -m unittest discover -s tools -p 'test_*.py'
"""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_feed as b  # noqa: E402

D = dt.date

# 국립중앙박물관 '국보순회전, 우리 동네에서 만나는 보물' 안내 글(strip_tags 뒤)의 장소별 단락 모양.
TOURING = (
    "전시기간 2026-05-19~2026-11-29 올해 〈국보순회전〉은 진천, 영암, 의령, 고창, 성주, 청도를 찾아갑니다. "
    "[상반기 국보순회전] ① 푸른 빛에 담긴 품위와 권위 , 왕실 청화백자 > "
    "◎ 장 소 : 진천종박물관 ◎ 기 간 : 2026. 5. 19.( 화 ) ~ 8. 9.( 일 ) "
    "◎ 전시품 : 백자 투각 모란무늬 항아리 ( 보물 ) 등 5 건 5 점 ◎ 공동주관 · 협력 : 국립청주박물관 · 진천군 "
    "② 백제 명품 , 백제 문양전 > ◎ 장 소 : 영암도기박물관 ◎ 기 간 : 2026. 5. 21.( 목 ) ~ 8. 2.( 일 ) "
    "◎ 전시품 : 용무늬 벽돌 ( 보물 ) 등 6 건 8 점 ◎ 공동주관 · 협력 : 국립나주박물관 · 영암군 "
    "③ 도자기에 핀 꽃 , 상감청자 > ◎ 장 소 : 의령 의병박물관 ◎ 기 간 : 2026. 6. 10.( 수 ) ~ 8. 9.( 일 ) "
    "◎ 전시품 : 청자 상감 모란무늬 항아리 ( 국보 ) 등 6 건 6 점 ◎ 공동주관 · 협력 : 국립진주박물관 · 의령군 "
    "[하반기 국보순회전] ④ 시대를 담다 , 농경문 청동기 > ◎ 장 소 : 고창 세계유산 고인돌 박물관 "
    "◎ 기 간 : 2026. 9. 1.( 화 ) ~ 11. 22.( 일 ) ◎ 전시품 : 농경문청동기 ( 보물 ) 등 3 건 5 점 "
    "◎ 공동주관 · 협력 : 국립전주박물관 · 고창군 "
    "⑤ 순백의 아름다움에 빠지다 , 조선백자 > ◎ 장 소 : 성주 성산동 고분군 전시관 "
    "◎ 기 간 : 2026. 9. 2.( 수 ) ~ 11. 29.( 일 ) ◎ 전시품 : 백자 달항아리 등 7 건 7 점 "
    "◎ 공동주관 · 협력 : 국립대구박물관 · 성주군 "
    "⑥ 금관과 금방울 , 어린 영혼과 함께하다 > ◎ 장 소 : 청도박물관 ◎ 기 간 : 2026. 9. 8.( 화 ) ~ 11. 22.( 일 ) "
    "◎ 전시품 : 금관 ( 보물 ) 등 3 건 3 점 ◎ 공동주관 · 협력 : 국립경주박물관 · 청도군 연관 게시물 소식 목록"
)

CATALOG = {
    b.norm("백자 달항아리"): ("국보", "백자 달항아리", "h1"),
    b.norm("농경문 청동기"): ("보물", "농경문 청동기", "h2"),
}


class StopPeriodTest(unittest.TestCase):
    def test_end_without_year_takes_start_year(self):
        self.assertEqual(b.stop_period("2026. 5. 19.( 화 ) ~ 8. 9.( 일 )", 2000), (D(2026, 5, 19), D(2026, 8, 9)))

    def test_year_from_exhibition_when_missing(self):
        self.assertEqual(b.stop_period("9. 2.(수) ~ 11. 29.(일)", 2026), (D(2026, 9, 2), D(2026, 11, 29)))

    def test_period_across_new_year(self):
        self.assertEqual(b.stop_period("2026. 11. 3. ~ 2. 1.", 2026), (D(2026, 11, 3), D(2027, 2, 1)))

    def test_full_dates_and_garbage(self):
        self.assertEqual(b.stop_period("2026-09-08 ~ 2026-11-22", 2026), (D(2026, 9, 8), D(2026, 11, 22)))
        self.assertIsNone(b.stop_period("추후 안내", 2026))


class NmkStopsTest(unittest.TestCase):
    def setUp(self):
        self.stops = b.nmk_stops(TOURING, 2026)

    def test_every_venue_with_its_own_period(self):
        self.assertEqual([(s["venue"], s["start"], s["end"]) for s in self.stops], [
            ("진천종박물관", D(2026, 5, 19), D(2026, 8, 9)),
            ("영암도기박물관", D(2026, 5, 21), D(2026, 8, 2)),
            ("의령 의병박물관", D(2026, 6, 10), D(2026, 8, 9)),
            ("고창 세계유산 고인돌 박물관", D(2026, 9, 1), D(2026, 11, 22)),
            ("성주 성산동 고분군 전시관", D(2026, 9, 2), D(2026, 11, 29)),
            ("청도박물관", D(2026, 9, 8), D(2026, 11, 22)),
        ])

    def test_items_and_heading_stay_in_their_block(self):
        seongju = self.stops[4]
        self.assertEqual(seongju["items"], "백자 달항아리 등 7 건 7 점")
        self.assertIn("조선백자", seongju["heading"])
        self.assertNotIn("공동주관", self.stops[5]["items"])

    def test_treasures_per_venue(self):
        def tags(s):
            found, grade = b.tag_treasures(s["items"], s["heading"], CATALOG)
            return [x["name"] for x in found], grade
        self.assertEqual(tags(self.stops[4]), (["백자 달항아리"], "named"))
        self.assertEqual(tags(self.stops[3]), (["농경문 청동기"], "named"))
        # 출품 이름이 목록에 없어도 '(보물)' 표기는 지정 표현으로 본다.
        self.assertEqual(tags(self.stops[5]), ([], "mention"))
        self.assertEqual(tags(self.stops[0]), ([], "mention"))

    def test_single_or_no_block_is_not_touring(self):
        self.assertEqual(b.nmk_stops("◎ 장 소 : 진천종박물관 ◎ 기 간 : 2026. 5. 19. ~ 8. 9.", 2026), [])
        self.assertEqual(b.nmk_stops("장소 상설전시관 2층 서화실", 2026), [])


if __name__ == "__main__":
    unittest.main()
