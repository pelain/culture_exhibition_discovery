# 영어 이름 검토 안내 (바깥 검토 도구용)

앱 「한국을 보다 / Korea Heritage」의 영어 화면은 피드(`feed.json`, `programs.json`, `markets.json`)에 들어 있는 영어 이름(`titleEn`, `nameEn`, `placeEn`)을 그대로 보여 준다. 영어 이름은 매일 새벽 피드를 만들 때 `tools/translate_names.py` 가 붙인다. 새 이름은 용어집·로마자 규칙이나 작은 기계 번역 모델이 만들기 때문에 어색할 수 있다. 이 문서는 그 새 이름을 날마다 검토해 올리는 **바깥 도구(다른 AI 에이전트 실행)** 가 따를 절차다.

## 사람을 위한 요약

- 매일 03:10 KST 실행이 끝나면 `tools/names/daily/YYYY-MM-DD/raw.json` 이 main 에 커밋된다. 그날 새로 만든 영어 이름과 아직 영어가 없는 이름이 들어 있다.
- 검토 도구는 같은 폴더에 `final.json` 하나만 써서 `python3 tools/check_names_final.py YYYY-MM-DD` 로 확인한 뒤 main 에 push 한다.
- push 하면 GitHub Actions(`feed.yml`)가 몇 분 안에 라이브 피드에 영어 이름을 다시 붙여 배포한다. 앱은 고칠 것이 없다. 검토 결과는 번역 캐시(`translations_en.json`, src `"review"`)에도 옮겨 적혀 이후에도 계속 쓰인다.
- 이름 해석 순서: `overrides_en.json`(사람이 고친 것) → `daily/*/final.json`(검토 결과, 늦은 날짜가 이김) → 번역 캐시 → 용어집·규칙·로마자 → 기계 번역.
- 사람이 영구히 고정하고 싶은 이름은 `tools/names/overrides_en.json` 에 넣는다 (검토 결과보다 늘 이긴다).
- 검토 도구가 push 하려면 이 저장소(`pelain/culture_exhibition_discovery`)의 main 에 쓰기 권한이 있는 토큰이 필요하다 (아래 「권한」).

---

## 1. 언제, 무엇을 보나

- 매일 실행은 03:10 KST 로 예약돼 있지만 GitHub 가 늦게 시작하는 일이 잦다 (보통 03:30~05:00 KST 에 끝난다). 실행이 끝날 무렵 워크플로가 다음 커밋을 main 에 만든다:
  `영어 이름 번역 캐시·검토 목록 YYYY-MM-DD (자동) [skip ci]` (작성자 `github-actions[bot]`)
- 오늘 날짜(한국 시간)의 파일을 찾는다:

  ```sh
  git -C culture_exhibition_discovery pull -q --rebase origin main
  D=$(TZ=Asia/Seoul date +%F)
  ls culture_exhibition_discovery/tools/names/daily/$D/raw.json
  ```

  저장소를 받지 않고 확인하려면: `gh api repos/pelain/culture_exhibition_discovery/contents/tools/names/daily/$D/raw.json --jq .name`
- **raw.json 이 커밋되고 15분쯤 지난 뒤** 검토를 시작한다 (배포가 끝나고 Pages 캐시가 새 피드로 바뀌도록).
- raw.json 이 없을 때:
  - 06:00 KST 전이면 기다렸다가 다시 본다.
  - 06:00 KST 가 지나도 없으면 실행 상태를 본다: `gh run list -R pelain/culture_exhibition_discovery --workflow feed.yml -L 5`. 실패했거나 아예 돌지 않았으면 **그날은 아무것도 올리지 않는다.** raw.json 을 직접 만들지 않는다. 다음 날 raw.json 에 아직 영어가 없는 이름이 다시 실린다.
- `items` 가 빈 raw.json 은 "실행은 있었고 새 이름이 없다"는 뜻이다. final.json 을 쓰지 않는다 (확인기도 통과시킨다).
- 앞 날짜의 raw.json 에 final.json 이 없으면 (검토를 놓친 날) 날짜 순서대로 하나씩 검토해 올린다. 같은 이름이 여러 날 나오면 같은 영어로 쓴다.
- 같은 날 실행이 두 번 있으면 (수동 실행) raw.json 에 항목이 더해진다. 이미 그날 final.json 을 올렸다면 새 항목을 더해 final.json 을 고쳐 다시 올린다 (확인기가 빠진 항목을 알려 준다).

## 2. raw.json 형식

워크플로만 쓰는 파일이다. **고치지 않는다.**

| 키 | 뜻 |
|---|---|
| `date` | 실행 날짜 (한국 시간, 폴더 이름과 같음) |
| `generatedAt` | 만든 시각 (ISO 8601, +09:00) |
| `glossaryVersion` | 용어집(`glossary.json`) 버전 |
| `items[]` | 검토할 이름 (없으면 빈 목록) |
| `items[].ko` | 피드에 나오는 한국어 이름 그대로. 검토의 열쇠 |
| `items[].en` | 이번 실행이 만든 영어. 아직 못 만들었으면 `null` |
| `items[].src` | `mt`(기계 번역), `glossary`(용어집·규칙·로마자), `none`(영어 없음) |
| `items[].kind` | `title`(전시·프로그램 제목), `venue`(박물관·프로그램 장소), `place`(국가유산이 있는 곳), `heritage`(국보·보물), `market`(전통시장) |
| `items[].where[]` | 피드 안 위치: `{"file": "feed.json"·"programs.json"·"markets.json", "id": 항목 id, "field": "titleEn"·"nameEn"·"placeEn"}` |
| `items[].context` | 뜻을 아는 데 도움 되는 값 (빈 값은 빠짐). 전시: `venue`, `venueEn`, `sido`, `place`, `exhibitionKind`, `period`. 프로그램 제목: `programKind`, `place`, `placeEn`, `sido`, `gugun`, `period`. 프로그램 장소: `program`, `sido`, `gugun`, `programKind`. 장소: `sido`, `address`, `venue`. 국보·보물: `designation`(국보·보물), `place`, `placeEn`, `sido`. 시장: `type`, `sido`, `address` |

예 (2026-11-30 라이브 피드로 만든 실제 출력에서 줄임. 셋째 항목은 기계 번역이 만든 경우의 예):

```json
{
 "date": "2026-11-30",
 "generatedAt": "2026-11-30T03:41:12+09:00",
 "glossaryVersion": 1,
 "items": [
  {
   "ko": "밀양향교",
   "en": "Miryang Hyanggyo",
   "src": "glossary",
   "kind": "place",
   "where": [
    {"file": "feed.json", "id": "p10657134", "field": "nameEn"},
    {"file": "programs.json", "id": "pfa8412d43b", "field": "placeEn"}
   ],
   "context": {"sido": "경남"}
  },
  {
   "ko": "강세황 필 도산서원도",
   "en": null,
   "src": "none",
   "kind": "heritage",
   "where": [{"file": "feed.json", "id": "12.5220000000.11", "field": "nameEn"}],
   "context": {"designation": "보물", "place": "국립중앙박물관", "placeEn": "National Museum of Korea", "sido": "서울"}
  },
  {
   "ko": "2026년 방짜유기박물관 ‘팔공산 선비의 멋, 공산의 구곡’",
   "en": "2026 Bangjja Bronzeware Museum 'Palgongsan Seonbi's Style, the Old Song of the Mountain'",
   "src": "mt",
   "kind": "title",
   "where": [{"file": "feed.json", "id": "datagokr-399970", "field": "titleEn"}],
   "context": {"venue": "대구방짜유기박물관", "venueEn": "Daegu Bangjja Bronzeware Museum", "sido": "대구", "exhibitionKind": "기획전", "period": "2026-05-27 ~ 2026-11-22"}
  }
 ]
}
```

## 3. 검토 규칙 (자연스러운 영어 이름)

기준은 **국가유산청(Korea Heritage Service) 영문 명칭 표기 방식**이다. 그 기관·유산의 공식 영문 이름이 있으면 그것을 쓴다 (박물관 누리집, 국가유산청 국가유산포털의 영문명).

### 3.1 공통

- 고칠 이유가 분명할 때만 고친다. 이미 맞고 자연스러우면 그대로 `ok`. (이름이 날마다 바뀌면 앱 사용자가 헷갈린다.)
- 영어 이름에 **한글·한자를 쓰지 않는다** (괄호 안도 안 된다). 앱이 한국어 이름을 아래에 따로 보여 준다.
- 글자는 ASCII 를 기본으로 한다. 라틴 글자(é, ō, ŏ, ü), 둥근 따옴표(‘ ’ “ ”), en/em 대시(– —), 가운뎃점(·)까지는 된다.
- 고유명사(사람·땅·절·건물 이름)는 뜻으로 옮기지 않고 국어의 로마자 표기법으로 적는다. 「팔공산」 → Palgongsan (✗ Eight Peaks Mountain). 단, 굳어진 영어 이름이 있으면 그것 (Ahn Jung-geun, Kim Gu, Tripitaka Koreana).
- 사람 이름은 성 먼저, 이름은 붙임표로: Kim Jeong-hui, Yi Sun-sin, Gang Se-hwang, Shin Saimdang.
- 숫자·연도·회차는 남긴다: 2026 → 2026, 제3회 → 3rd, 5주년 → 5th Anniversary. 「5일장」 → Five-day Market 은 용어집 표기다.
- 장식용 괄호(《 》 〈 〉 < > 「 」 『 』)와 이름 전체를 감싸는 따옴표는 뺀다. 제목 속에 따옴표로 묶인 작품명이 있고 꼭 필요할 때만 둥근 따옴표(“ ”)로 남긴다.
- 끝에 마침표를 찍지 않는다. 약어(UNESCO, DMZ, KBS)가 아니면 모두 대문자로 쓰지 않는다.
- 길이: 80자 안쪽을 목표로 한다. 100자를 넘으면 확인기가 경고하고, 150자를 넘으면 오류다.

### 3.2 용어집 말 (로마자로 남김)

`tools/names/glossary.json` 의 `words`·`names` 를 따른다. 특히 아래는 영어 이름에 반드시 이 로마자(또는 허용 표현)가 들어가야 한다. 확인기가 검사한다.

| 한국어 | 영어 | 허용 표현 |
|---|---|---|
| 향교 | Hyanggyo | — (「강릉향교」 → Gangneung Hyanggyo) |
| 서원 | Seowon | — (「도산서원」 → Dosan Seowon) |
| 한옥 / 한복 / 한지 | Hanok / Hanbok / Hanji | 한지: Korean Paper |
| 판소리 / 국악 | Pansori / Gugak | 국악: Traditional Music |
| 탈춤 / 사물놀이 / 풍물 / 농악 | Talchum / Samulnori / Pungmul / Nongak | 탈춤: Mask Dance, 농악: Farmers' Music |
| 가야금 / 거문고 / 해금 | Gayageum / Geomungo / Haegeum | — |
| 아리랑 / 강강술래 / 씨름 / 택견 / 줄타기 / 국궁 | Arirang / Ganggangsullae / Ssireum / Taekkyeon / Jultagi / Gukgung | 국궁: Korean Archery |
| 종묘제례(악) / 석전대제 / 향음주례 | Jongmyo Jerye(ak) / Seokjeon Daeje / Hyangeumjurye | — |
| 고택 / 종가 / 종택 | Gotaek / Jongga / Jongtaek | Historic House / Head Family, Head House |
| 단청 / 옹기 / 매병 / 분청사기 / 괘불 / 석빙고 | Dancheong / Onggi / Maebyeong / Buncheong Ware / Gwaebul / Seokbinggo | 석빙고: Stone Ice Storage |
| 궁·절·문 등 고유 이름 | 경복궁 Gyeongbokgung Palace, 불국사 Bulguksa Temple, 광화문 Gwanghwamun Gate, 석굴암 Seokguram Grotto, 하회마을 Hahoe Village | 앞의 로마자 부분이 있어야 한다 |

공식 영문명이 용어집과 다를 때만 (예: 「서울돈화문국악당」 → Seoul Donhwamun Traditional Theater) `note` 를 `glossary-exception:` 으로 시작해 까닭을 적는다. 그러면 이 검사는 경고로 바뀐다.

### 3.3 갈래별 모양

- **국보·보물 (heritage)**: 국가유산청 영문 지정 명칭 방식. 재료·기법 → 물건 → 무늬 순, 지역은 끝에 쉼표로.
  - 백자 철화매죽문 항아리 → White Porcelain Jar with Plum and Bamboo Design in Underglaze Iron
  - 청자 상감운학문 매병 → Celadon Maebyeong (Prunus Vase) with Inlaid Cloud and Crane Design
  - 경주 불국사 다보탑 → Dabotap Pagoda of Bulguksa Temple, Gyeongju
  - 서울 숭례문 → Sungnyemun Gate, Seoul / 경주 석빙고 → Stone Ice Storage, Gyeongju
  - 그림·글씨: 「김홍도 필 ○○도」 → ○○ by Kim Hong-do (필 = by). 문서 묶음: 「유성룡 종가 문적」 → Documents of the Head Family of Yu Seong-ryong
  - 불상: Stone Seated Buddha of ○○sa Temple, Gilt-bronze Standing Bodhisattva … (용어집 words 의 불상 표기)
- **장소 (place, venue)**: 지역·고유 이름 먼저, 갈래 말 나중. ○○ Hyanggyo, ○○ Seowon, ○○ Temple(절 이름에 -sa 를 남김: Haeinsa Temple), ○○ Historic House, ○○ Market. 박물관·미술관은 기관이 누리집에서 쓰는 공식 영문명이 있으면 그것 (예: 국립중앙박물관 → National Museum of Korea). `(사)`, `(재)` 같은 법인 표시는 뺀다.
- **전시·프로그램 제목 (title)**: 짧고 자연스러운 영어, 제목식 대문자 (첫 낱말·주요 낱말 대문자, a/an/the/of/in/on/and/or/for/to/with/at/by/from 은 소문자). 「연도·기관 꼬리표 + 본제목」은 `꼬리표: 본제목` 으로.
  - 2026년 방짜유기박물관 ‘팔공산 선비의 멋, 공산의 구곡’ → 2026 Bangjja Bronzeware Museum: Seonbi Elegance of Palgongsan and the Nine Valleys of Gongsan
  - 공예동행@한옥별당 《시간이 쌓이는 집》 → Craft Together at the Hanok Annex: A House Where Time Builds Up
  - 한국어를 낱말마다 옮기지 말고 뜻을 옮긴다. 시적인 제목은 영어 전시 제목처럼 다듬되 내용을 지어내지 않는다.
  - 「특별전」, 「기획전」 같은 꼬리표는 제목에 꼭 필요할 때만 (Special Exhibition). 기간·장소는 넣지 않는다 (앱이 따로 보여 준다).
- **전통시장 (market)**: ○○ Market, ○○ Traditional Market, ○○ Five-day Market, ○○ Fish Market (용어집 generics). `㈜` 같은 기호는 뺀다.

### 3.4 아직 영어가 없는 이름 (`en: null`)

반드시 채운다 (`added`). 뜻을 알 수 없는 이름이면 로마자로 적는다:

```sh
python3 -c "import sys; sys.path.insert(0, 'tools'); import translate_names as t; print(t.romanize('허선구고가'))"
```

## 4. final.json 쓰기

같은 폴더 `tools/names/daily/YYYY-MM-DD/final.json` 에 쓴다 (UTF-8, JSON).

| 키 | 뜻 |
|---|---|
| `date` | 폴더 날짜와 같은 `YYYY-MM-DD` |
| `reviewedAt` | 검토를 마친 시각, ISO 8601 (예: `2026-11-30T09:12:00+09:00`) |
| `reviewer` | 검토한 도구·모델 이름 (예: `"names-review-agent (claude-…)"`) |
| `items[]` | raw.json 의 **모든** 항목을 **한 번씩** (순서는 상관없다) |
| `items[].ko` | raw.json 의 `ko` 를 한 글자도 바꾸지 않고 그대로 |
| `items[].en` | 최종 영어 이름 (빈 문자열 안 됨) |
| `items[].status` | `ok` = raw 의 en 을 그대로 둠 (en 이 raw 와 똑같아야 함) · `fixed` = raw 의 en 을 고침 (달라야 함) · `added` = raw 의 en 이 `null` 이던 것을 채움 |
| `items[].note` | (선택) 짧은 까닭. 한국어나 영어 |

다른 키는 쓰지 않는다. 앞 날짜에 검토한 이름을 고칠 때(아래 8)만 raw.json 에 없는 `ko` 를 `fixed` 로 넣을 수 있다.

예:

```json
{
 "date": "2026-11-30",
 "reviewedAt": "2026-11-30T09:12:00+09:00",
 "reviewer": "names-review-agent",
 "items": [
  {"ko": "밀양향교", "en": "Miryang Hyanggyo", "status": "ok"},
  {"ko": "강세황 필 도산서원도", "en": "Painting of Dosan Seowon by Gang Se-hwang", "status": "added"},
  {"ko": "2026년 방짜유기박물관 ‘팔공산 선비의 멋, 공산의 구곡’", "en": "2026 Bangjja Bronzeware Museum: Seonbi Elegance of Palgongsan and the Nine Valleys of Gongsan", "status": "fixed", "note": "기계 번역이 '구곡'을 잘못 옮김, 따옴표 뺌"}
 ]
}
```

## 5. 확인기 돌리기 (커밋 전에 꼭)

```sh
cd culture_exhibition_discovery
python3 tools/check_names_final.py 2026-11-30
```

- `통과: … 경고 n건` 이 나오고 끝 상태 0 이어야 커밋한다.
- `ERROR` 가 하나라도 있으면 끝 상태 1 (파일이 없으면 2). 고치고 다시 돌린다.
- `WARN`(길다, 숫자가 빠졌다, 소문자로 시작 등)은 다시 한 번 보고, 괜찮으면 그대로 둬도 된다.
- 확인기가 보는 것: 파일·JSON·키, 날짜, raw 의 모든 이름이 정확히 한 번씩, status 와 en 의 관계, 한글·한자·쓸 수 없는 글자, 앞뒤 공백·겹친 공백, 이름 전체를 감싼 따옴표, 길이, 용어집 말(3.2).

## 6. 커밋하고 push

push 하는 곳: `pelain/culture_exhibition_discovery` 의 `main`. **바꾸는 파일은 `tools/names/daily/YYYY-MM-DD/final.json` 하나뿐이다.** raw.json, translations_en.json, overrides_en.json, glossary.json, 워크플로, 피드 파일은 건드리지 않는다.

커밋 메시지: `영어 이름 검토 YYYY-MM-DD (n건 수정)` — n 은 `fixed` + `added` 수 (모두 `ok` 면 0건).

```sh
cd culture_exhibition_discovery
D=2026-11-30
git pull -q --rebase origin main
python3 tools/check_names_final.py $D || exit 1
git add tools/names/daily/$D/final.json
test "$(git diff --cached --name-only)" = "tools/names/daily/$D/final.json" || { echo "다른 파일이 섞였다"; exit 1; }
git commit -q -m "영어 이름 검토 $D (3건 수정)"
git push -q origin HEAD:main || { git pull -q --rebase origin main && git push -q origin HEAD:main; }
```

- 강제 push(`--force`)는 절대 하지 않는다. 거절되면 `git pull --rebase` 후 다시 push 한다 (워크플로의 자동 커밋과 겹칠 수 있다).
- 날짜마다 커밋을 따로 만든다.
- 커밋 메시지에 `[skip ci]`, `[ci skip]`, `[no ci]`, `[skip actions]` 같은 말을 넣지 않는다 (본문 어디에 있어도 push 실행이 돌지 않아 라이브에 반영되지 않는다).

### 권한

검토 도구는 이 저장소 main 에 push 할 수 있는 자격이 있어야 한다 (예: 이 저장소만 고른 fine-grained personal access token, Contents: Read and write). 토큰은 도구 쪽 비밀 저장소에 두고 저장소·문서·커밋에 넣지 않는다. main 에 브랜치 보호(PR 필수)를 켜면 직접 push 가 막히므로, 그때는 이 절차를 PR 로 바꾸거나 이 토큰을 예외로 둔다.

## 7. push 한 뒤

- push 하면 `feed` 워크플로가 돈다 (push 실행). 지금 라이브 피드를 받아 `tools/translate_names.py --feed-dir public --mt off` 로 영어 이름을 다시 붙이고(검토 결과가 캐시보다 앞선다) GitHub Pages 에 배포한다. 보통 2~5분.
- 매일 실행이 아직 돌고 있으면 push 실행은 그것이 끝날 때까지 기다린다 (취소하지 않는다).
- 같은 실행이 검토 결과를 `translations_en.json` 에 src `"review"` 로 옮겨 적고 `영어 이름 검토 결과를 번역 캐시에 반영 (자동) [skip ci]` 커밋을 만든다. 이 자동 커밋은 워크플로를 다시 부르지 않는다.
- 실행 확인: `gh run list -R pelain/culture_exhibition_discovery --workflow feed.yml -L 3` (맨 위가 `push` 이고 `completed success`).
- 라이브 피드 확인 (Pages 캐시가 최대 10분이라 쿼리를 붙인다):

```sh
curl -s "https://pelain.github.io/culture_exhibition_discovery/feed.json?t=$(date +%s)" \
  | jq -r '.exhibitions[] | select(.id=="datagokr-399970") | .titleEn'
```

final.json 의 모든 항목을 라이브 피드와 한 번에 대조하기 (저장소 루트에서):

```sh
D=2026-11-30 python3 - <<'EOF'
import json, os, time, urllib.request
d = os.environ["D"]; base = "https://pelain.github.io/culture_exhibition_discovery/"
raw = json.load(open(f"tools/names/daily/{d}/raw.json")); fin = json.load(open(f"tools/names/daily/{d}/final.json"))
want = {it["ko"]: it["en"] for it in fin["items"]}
docs = {f: json.load(urllib.request.urlopen(f"{base}{f}?t={int(time.time())}")) for f in ("feed.json", "programs.json", "markets.json")}
def find(f, i):
    for v in docs[f].values():
        if isinstance(v, list):
            for o in v:
                if isinstance(o, dict) and o.get("id") == i:
                    return o
bad = 0
for it in raw["items"]:
    for w in it["where"]:
        o = find(w["file"], w["id"])
        got = (o or {}).get(w["field"])
        if o is not None and got != want.get(it["ko"]):
            bad += 1
            print("다름:", it["ko"], "|", got, "| 기대:", want.get(it["ko"]))
print("모두 반영됨" if not bad else f"{bad}곳 다름")
EOF
```

피드에서 이미 빠진 항목(전시가 끝남)은 건너뛴다. 10분이 지나도 다르면 실행 기록(`gh run view <실행 id> -R pelain/culture_exhibition_discovery --log`)의 `apply reviewed English names` 단계를 본다. 같은 이름이 `overrides_en.json` 에 있으면 그것이 이긴다.

## 8. 나중에 고치기

- **검토 도구가 잘못 올린 이름**: 오늘(또는 그 뒤) 날짜의 final.json 에 그 이름을 `status: "fixed"` 로 넣어 올린다 (`note` 에 `YYYY-MM-DD 정정`). 앞 날짜 raw.json 에 있던 이름이면 오늘 raw.json 에 없어도 확인기가 받아 준다. 늦은 날짜가 이기므로 앞 날짜 파일은 고치지 않아도 된다. 오늘 raw.json 이 아직 없으면 그것이 생긴 뒤에 올린다.
- **검토 대상이 아니던 이름**(예전부터 캐시에 있던 이름)이나 **영구히 고정할 이름**: 사람이 `tools/names/overrides_en.json` 에 `"한국어 이름": "English"` 로 넣어 push 한다. 모든 단계보다 앞서고, push 실행이 바로 라이브에 반영한다. 검토 도구는 사람이 시킬 때만 이 파일을 고친다.
- 되돌리기: 잘못된 final.json 커밋을 `git revert` 해도 번역 캐시에는 src `review` 로 남는다. 그래서 되돌리기보다 위 방법으로 올바른 이름을 새로 올린다.
