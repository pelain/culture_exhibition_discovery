# 영어 이름 번역 예약 작업 안내서 (매일 아침, Claude routine)

이 문서는 **매일 한 번 도는 Claude 예약 작업(routine)** 이 처음부터 끝까지 그대로 따르는 절차서다.
작업은 이 저장소(`pelain/culture_exhibition_discovery`)를 받아 둔 작업 폴더에서 돌고, `main` 에 push 할 수 있다.
사람에게 묻지 않고 끝까지 간다. 막히면 아래 「실패했을 때」대로 하고, 끝에 한 일을 짧게 적는다.

## 0. 한눈에

앱 「한국을 보다 / Korea Heritage」의 영어 화면은 피드(`feed.json`, `programs.json`, `markets.json`)의 영어 이름(`titleEn`, `nameEn`, `placeEn`)을 그대로 보여 준다. 영어 이름은 GitHub Actions(`feed.yml`)가 `tools/translate_names.py` 로 붙인다. 순서는 `overrides_en.json`(사람이 고친 것) → `translations_en.json`(번역 캐시) → 용어집·로마자. 기계 번역은 없다. 그래도 영어가 없는 이름은 `tools/names/pending_en.json` 에 적혀 커밋된다. **이 작업이 그 이름들을 번역해 `translations_en.json` 에 더하고 push 하면, push 로 도는 실행이 몇 분 안에 라이브 피드에 영어를 붙인다.** 앱은 고칠 것이 없다.

하루 흐름 (예약 작업은 07:20 KST 쯤 시작):

```
03:10 KST  예약 실행(schedule)이 피드를 만든다 ─ GitHub 가 자주 늦추거나 건너뛴다
07:20 KST  이 작업 시작
  1단계  라이브 feed.json 의 generatedAt 이 오늘(KST)인가?
         아니오 → tools/names/.trigger 에 오늘 날짜를 써서 커밋·push (신호 커밋)
                  → push 실행이 「오늘 피드가 아직 없다」를 보고 피드를 새로 만든다 (5~20분)
                  → 그 실행이 새 pending_en.json 을 main 에 커밋하고 배포한다
                  → 이 작업은 그 실행이 끝날 때까지 기다린다 (최대 25분)
         예     → 바로 2단계
  2단계  git pull → pending_en.json 의 이름을 번역 → add_translations.py 로 더함 → 커밋·push
         → push 실행이 라이브 피드에 영어 이름을 다시 붙여 배포 (2~5분, 피드는 새로 만들지 않는다)
```

새로 만든 피드든 아니든 **이 작업은 하루에 적어도 커밋 하나를 push 한다** (1단계 신호 커밋 또는 2단계 번역 커밋). 오늘 피드가 이미 있고 번역할 것도 없으면 아무것도 push 하지 않는다 (그날은 할 일이 이미 끝난 것이다).

## 1. 지켜야 할 것

- 바꾸는 파일은 이것뿐이다:
  - `tools/names/translations_en.json` — **손으로 고치지 않는다.** 늘 `tools/add_translations.py` 로 더한다.
  - `tools/names/.trigger` — 1단계 신호 커밋에서만. 내용은 오늘 날짜 한 줄 (`2026-12-03`).
  - `tools/names/overrides_en.json` — 이미 라이브에 나간 영어가 틀린 것을 고칠 때만 (아래 6).
- `pending_en.json`, 피드 파일(`site/`), `glossary.json`, 워크플로, 코드, 문서는 건드리지 않는다. `pending_en.json` 은 워크플로가 쓰는 파일이다.
- 강제 push(`--force`, `--force-with-lease`)는 절대 하지 않는다. 브랜치를 새로 만들지 않는다. `main` 에 바로 push 한다.
- 커밋 메시지에 `[skip ci]`, `[ci skip]`, `[no ci]`, `[skip actions]`, `***NO_CI***` 를 넣지 않는다 (넣으면 push 실행이 돌지 않아 라이브에 반영되지 않는다).
- 비밀 값(토큰 등)을 파일·커밋·출력에 적지 않는다.
- 날짜는 늘 한국 시간이다: `D=$(TZ=Asia/Seoul date +%F)`.

## 2. 준비

```sh
cd culture_exhibition_discovery            # 이 저장소를 받아 둔 폴더
git checkout -q main
git status --porcelain                      # 비어 있어야 한다. 아니면 git stash -u 로 치우고 시작한다
git pull -q --rebase origin main
D=$(TZ=Asia/Seoul date +%F); echo "오늘(KST) $D"
REPO=pelain/culture_exhibition_discovery
LIVE=https://pelain.github.io/culture_exhibition_discovery
```

라이브 피드의 만든 시각 (Pages CDN 이 최대 10분 묵은 사본을 주므로 쿼리를 붙인다):

```sh
live_gen() { curl -fsS -H "Cache-Control: no-cache" "$LIVE/feed.json?t=$(date +%s)" \
  | python3 -c "import json,sys; print(json.load(sys.stdin).get('generatedAt',''))"; }
GEN=$(live_gen); echo "라이브 generatedAt $GEN"
```

`$GEN` 이 `$D` 로 시작하면 오늘 피드가 이미 있다 → 4 (2단계)로. 아니면 3 (1단계).
라이브 피드를 받지 못하면 (네트워크 오류) 1분 뒤 두 번 더 해 보고, 그래도 안 되면 「오늘 피드가 없다」로 보고 3 으로 간다.

## 3. 1단계: 오늘 피드 만들기 신호

```sh
echo "$D" > tools/names/.trigger
git add tools/names/.trigger
git commit -q -m "피드 만들기 신호 $D"
git push -q origin HEAD:main || { git pull -q --rebase origin main && git push -q origin HEAD:main; }
SHA=$(git rev-parse HEAD); echo "신호 커밋 $SHA"
```

`.trigger` 에 이미 오늘 날짜가 있으면 (같은 날 두 번째 실행) `git commit --allow-empty -q -m "피드 만들기 신호 $D (다시)"` 로 빈 커밋을 만들어 push 한다.

push 하면 `feed` 워크플로가 `push` 이벤트로 돈다. 그 실행의 `mode` 단계가 라이브 피드가 오늘 것이 아님을 보고 피드를 새로 만든다 (`build feed`), 영어 이름을 붙이고, 새 `pending_en.json` 을 `main` 에 커밋(`… (자동) [skip ci]`)한 뒤 배포한다.

### 실행이 끝날 때까지 기다리기

GitHub 공개 API 는 로그인 없이 읽을 수 있다 (시간당 60번까지이므로 1분보다 자주 묻지 않는다). 아래는 신호 커밋으로 시작한 실행을 찾아 끝날 때까지 기다린다 (최대 25분):

```sh
wait_run() {  # $1 = 커밋 SHA. 끝나면 conclusion 을 출력한다 (success, failure, cancelled …)
  for i in $(seq 1 25); do
    out=$(curl -fsS "https://api.github.com/repos/$REPO/actions/runs?head_sha=$1&per_page=5" | python3 -c "
import json,sys
runs=[r for r in json.load(sys.stdin).get('workflow_runs',[]) if r['name']=='feed']
if not runs: print('none')
else:
    r=runs[0]; print(r['status'], r.get('conclusion') or '-', r['html_url'])")
    echo "$(date +%H:%M) $out" >&2
    case "$out" in completed*) echo "$out" | cut -d' ' -f2; return 0;; esac
    sleep 60
  done
  echo "timeout"
}
RESULT=$(wait_run "$SHA"); echo "실행 결과: $RESULT"
```

- `none` 이 5분 넘게 이어지면 실행이 생기지 않은 것이다 (커밋 메시지에 skip 말이 들어갔는지 확인). 빈 커밋으로 한 번만 다시 신호를 보낸다.
- 실행이 `queued`/`waiting` 이면 앞의 실행(예약 실행 등)이 끝나기를 기다리는 것이다. 그대로 기다린다.
- 결과가 `success` 가 아니어도 (`failure` = 피드 만들기 실패, 라이브는 어제 피드 그대로) 4 로 가서 지금 있는 `pending_en.json` 을 번역한다. 다시 신호를 보내지 않는다. 끝 보고에 실행 주소와 결과를 적는다.
- `cancelled` 이면 그 사이 다른 실행(예약 실행·수동 실행)이 피드를 만들고 있다는 뜻이다. `live_gen` 이 오늘이 될 때까지 1분마다 최대 20분 더 기다린 뒤 4 로 간다.

## 4. 2단계: 번역

```sh
git pull -q --rebase origin main
python3 - <<'EOF'
import json
p = json.load(open("tools/names/pending_en.json", encoding="utf-8"))
print("feedGeneratedAt", p["feedGeneratedAt"], "count", p["count"])
for it in p["items"]:
    print(f'- [{it["kind"]}] {it["ko"]}  ← {json.dumps(it["context"], ensure_ascii=False)}')
EOF
```

- `feedGeneratedAt` 이 오늘이 아니면: 1단계에서 실행이 성공했는데도 그렇다면 자동 커밋이 늦은 것이니 2분 기다렸다 다시 pull 한다 (두 번까지). 실행이 실패한 날이면 그대로 진행한다.
- `count` 가 0 이면 번역할 것이 없다. 끝 (7 보고).
- 이름마다 `kind`(갈래)와 `context`(둘레 값: 장소·시도·기간·지정 종류·프로그램 종류 등)를 보고 5 의 규칙대로 영어 이름을 만든다. `where` 는 피드 안 위치다 (`programs.json` 의 `titleEn` 등).

번역을 JSON 파일 하나에 적는다 (저장소 밖 임시 폴더). 열쇠는 `pending_en.json` 의 `ko` 를 **한 글자도 바꾸지 않고** 그대로 복사한다:

```json
{
  "사물놀이 진쇠 창단 35주년 기념공연: 사물놀이 진쇠": "Samulnori Jinsoe 35th Anniversary Concert",
  "서울돈화문국악당": {"en": "Seoul Donhwamun Traditional Theater", "note": "glossary-exception: 기관 공식 영문명"}
}
```

확인하고 더한다:

```sh
T=$(mktemp -d)/new.json      # 위 JSON 을 여기에 쓴다
python3 tools/add_translations.py "$T" --check   # ERROR 가 있으면 고쳐서 다시
python3 tools/add_translations.py "$T"           # translations_en.json 에 src "claude" 로 더한다
python3 -m unittest discover -s tools -p 'test_*.py' 2>&1 | tail -3   # OK 여야 한다
git status --porcelain       # " M tools/names/translations_en.json" 한 줄이어야 한다
```

- `ERROR` 는 반드시 고친다 (한글·한자, 쓸 수 없는 글자, 앞뒤 공백, 이름 전체를 감싼 따옴표, 150자 넘음, 용어집 말 빠짐, 이미 있는 사람 번역과 다름).
- `WARN` (100자 넘음, 숫자가 빠짐, 소문자 시작, 제목식 대소문자 아님, pending 에 없는 이름 등)은 한 번 더 보고, 까닭이 있으면 그대로 둔다.
- 끝에 `pending 가운데 아직 남은 것 0건` 이어야 한다. 남았으면 빠뜨린 이름을 더해 다시 돌린다.

커밋하고 push 한다 (n = 더한 이름 수):

```sh
git add tools/names/translations_en.json
test "$(git diff --cached --name-only)" = "tools/names/translations_en.json" || { echo "다른 파일이 섞였다"; exit 1; }
git commit -q -m "영어 이름 번역 $D (${n}건)"
for i in 1 2 3; do git push -q origin HEAD:main && break; git pull -q --rebase origin main; done
SHA2=$(git rev-parse HEAD)
```

push 가 거절되면 (워크플로의 자동 커밋과 겹침) `git pull --rebase` 뒤 다시 push 한다. `translations_en.json` 에서 rebase 충돌이 나면: `git rebase --abort`, `git reset -q --hard origin/main`, 다시 `python3 tools/add_translations.py "$T"` 를 돌려 새로 커밋한다 (임시 JSON 이 남아 있으므로 번역을 다시 할 필요는 없다).

### 반영 확인

```sh
RESULT2=$(wait_run "$SHA2"); echo "push 실행 결과: $RESULT2"
sleep 120   # Pages 배포 반영
python3 - "$T" <<'EOF'
import json, sys, time, urllib.request
base = "https://pelain.github.io/culture_exhibition_discovery/"
want = {k: (v if isinstance(v, str) else v["en"]) for k, v in json.load(open(sys.argv[1], encoding="utf-8")).items()}
pend = {it["ko"]: it for it in json.load(open("tools/names/pending_en.json", encoding="utf-8"))["items"]}
docs = {f: json.load(urllib.request.urlopen(f"{base}{f}?t={int(time.time())}")) for f in ("feed.json", "programs.json", "markets.json")}
bad = 0
for ko, en in want.items():
    for w in pend.get(ko, {}).get("where", []):
        objs = [o for v in docs[w["file"]].values() if isinstance(v, list) for o in v if isinstance(o, dict) and o.get("id") == w["id"]]
        if objs and objs[0].get(w["field"]) != en:
            bad += 1; print("아직 다름:", ko, "|", objs[0].get(w["field"]))
print("모두 반영됨" if not bad else f"{bad}곳 다름 (Pages 캐시면 10분 뒤 다시)")
EOF
```

`overrides_en.json` 에 같은 이름이 있으면 그것이 이긴다 (다름으로 나와도 정상).

## 5. 번역 규칙 (자연스러운 영어 이름)

기준은 **국가유산청(Korea Heritage Service) 영문 명칭 표기 방식**이다. 그 기관·유산의 공식 영문 이름이 있으면 그것을 쓴다 (박물관 누리집, 국가유산청 국가유산포털의 영문명). 확실하지 않은 공식명을 지어내지 않는다.

### 5.1 공통

- 영어 이름에 **한글·한자를 쓰지 않는다** (괄호 안도 안 된다). 앱이 한국어 이름을 따로 보여 준다.
- 글자는 ASCII 를 기본으로. 라틴 글자(é, ō, ŏ, ü), 둥근 따옴표(‘ ’ “ ”), en/em 대시(– —), 가운뎃점(·)까지는 된다.
- 고유명사(사람·땅·절·건물·**단체** 이름)는 뜻으로 옮기지 않고 국어의 로마자 표기법으로 적는다. 「팔공산」 → Palgongsan (✗ Eight Peaks Mountain). 굳어진 영어 이름이 있으면 그것 (Ahn Jung-geun, Kim Gu, Tripitaka Koreana).
- **공연 단체·모임 이름은 고유명사다.** 「사물놀이 진쇠」 = Samulnori Jinsoe (진쇠는 단체 이름이지 key 가 아니다). 「창단 35주년 기념공연」 = 35th Anniversary Concert (창단 = founding: 「창단 공연」 → Founding Concert, 「창단 10주년」 → 10th Anniversary). 예: 「사물놀이 진쇠 창단 35주년 기념공연: 사물놀이 진쇠」 → Samulnori Jinsoe 35th Anniversary Concert (같은 말이 되풀이되면 한 번만).
- 작품 이름에 원래 영어·로마자 표기가 있으면 그것을 쓰고, 필요하면 짧은 뜻풀이를 괄호로: 「민요삼천리」 → Minyo Samcheonri (Folk Songs from Every Corner of Korea).
- 사람 이름은 성 먼저, 이름은 붙임표로: Kim Jeong-hui, Seong Yeon-yeong, Gang Se-hwang. 「성연영 열 번째 해금 독주회」 → Seong Yeon-yeong's 10th Haegeum Recital.
- 숫자·연도·회차는 남긴다: 2026 → 2026, 제3회 → 3rd, 5주년 → 5th Anniversary, 열 번째 → 10th. 「5일장」 → Five-day Market (용어집).
- 공연 갈래: 독주회 Recital, 발표회 Recital/Showcase, 정기공연 Regular Concert, 기념공연 Commemorative/Anniversary Concert, 송년 Year-End, 신년 New Year, 특별공연 Special Performance. **독주회를 Exhibition 으로 옮기지 않는다.**
- 장식용 괄호(《 》 〈 〉 < > 「 」 『 』)와 이름 전체를 감싸는 따옴표는 뺀다. 「꼬리표 + 본제목」은 `꼬리표: 본제목`.
- 끝에 마침표를 찍지 않는다. 약어(UNESCO, DMZ, KBS)가 아니면 모두 대문자로 쓰지 않는다.
- 길이: 80자 안쪽을 목표로. 100자를 넘으면 경고, 150자를 넘으면 오류다.
- 뜻을 알 수 없는 이름은 로마자로 적는다:
  `python3 -c "import sys; sys.path.insert(0, 'tools'); import translate_names as t; print(t.romanize('허선구고가'))"`

### 5.2 용어집 말 (로마자로 남김)

`tools/names/glossary.json` 의 `words`·`names` 를 따른다. 아래 말이 한국어 이름에 있으면 영어 이름에 이 로마자(또는 허용 표현)가 꼭 들어가야 한다. `add_translations.py` 가 검사한다.

| 한국어 | 영어 | 허용 표현 |
|---|---|---|
| 향교 / 서원 | Hyanggyo / Seowon | — (「강릉향교」 → Gangneung Hyanggyo, 「도산서원」 → Dosan Seowon) |
| 한옥 / 한복 / 한지 | Hanok / Hanbok / Hanji | 한지: Korean Paper |
| 판소리 / 국악 | Pansori / Gugak | 국악: Traditional Music |
| 탈춤 / 사물놀이 / 풍물 / 농악 | Talchum / Samulnori / Pungmul / Nongak | 탈춤: Mask Dance, 농악: Farmers' Music |
| 가야금 / 거문고 / 해금 | Gayageum / Geomungo / Haegeum | — |
| 아리랑 / 강강술래 / 씨름 / 택견 / 줄타기 / 국궁 | Arirang / Ganggangsullae / Ssireum / Taekkyeon / Jultagi / Gukgung | 국궁: Korean Archery |
| 종묘제례(악) / 석전대제 / 향음주례 | Jongmyo Jerye(ak) / Seokjeon Daeje / Hyangeumjurye | — |
| 고택 / 종가 / 종택 | Gotaek / Jongga / Jongtaek | Historic House / Head Family, Head House |
| 단청 / 옹기 / 매병 / 분청사기 / 괘불 / 석빙고 | Dancheong / Onggi / Maebyeong / Buncheong Ware / Gwaebul / Seokbinggo | 석빙고: Stone Ice Storage |
| 궁·절·문 등 고유 이름 | 경복궁 Gyeongbokgung Palace, 불국사 Bulguksa Temple, 광화문 Gwanghwamun Gate | 앞의 로마자 부분이 있어야 한다 |

기관의 공식 영문명이 용어집과 다를 때만 (예: 「서울돈화문국악당」 → Seoul Donhwamun Traditional Theater) 입력에 `"note": "glossary-exception: 까닭"` 을 붙인다. 그러면 이 검사는 경고로 바뀐다.

### 5.3 갈래(kind)별 모양

- **heritage (국보·보물)**: 국가유산청 영문 지정 명칭 방식. 재료·기법 → 물건 → 무늬 순, 지역은 끝에 쉼표로.
  - 백자 철화매죽문 항아리 → White Porcelain Jar with Plum and Bamboo Design in Underglaze Iron
  - 청자 상감운학문 매병 → Celadon Maebyeong (Prunus Vase) with Inlaid Cloud and Crane Design
  - 경주 불국사 다보탑 → Dabotap Pagoda of Bulguksa Temple, Gyeongju / 서울 숭례문 → Sungnyemun Gate, Seoul
  - 그림·글씨: 「김홍도 필 ○○도」 → ○○ by Kim Hong-do (필 = by). 문서 묶음: 「유성룡 종가 문적」 → Documents of the Head Family of Yu Seong-ryong
  - 불상: Stone Seated Buddha of ○○sa Temple, Gilt-bronze Standing Bodhisattva …
- **place, venue (장소)**: 지역·고유 이름 먼저, 갈래 말 나중. ○○ Hyanggyo, ○○ Seowon, ○○ Temple (절 이름에 -sa 를 남김: Haeinsa Temple), ○○ Historic House, ○○ Market. 박물관·공연장은 공식 영문명이 있으면 그것 (국립중앙박물관 → National Museum of Korea, 세종문화회관 → Sejong Center for the Performing Arts). 한 건물 안의 홀은 `기관, 홀`: 「세종문화회관 세종S씨어터」 → Sejong Center for the Performing Arts, S Theater. `(사)`, `(재)` 같은 법인 표시는 뺀다.
- **title (전시·프로그램 제목)**: 짧고 자연스러운 영어, 제목식 대소문자 (첫 낱말·주요 낱말 대문자, a/an/the/of/in/on/and/or/for/to/with/at/by/from 은 소문자, 35th 처럼 숫자로 시작하는 낱말은 그대로). 낱말마다 옮기지 말고 뜻을 옮긴다. 시적인 제목은 영어 전시 제목처럼 다듬되 내용을 지어내지 않는다. 기간·장소는 넣지 않는다 (앱이 따로 보여 준다).
  - 2026년 방짜유기박물관 ‘팔공산 선비의 멋, 공산의 구곡’ → 2026 Bangjja Bronzeware Museum: Seonbi Elegance of Palgongsan and the Nine Valleys of Gongsan
  - 공예동행@한옥별당 《시간이 쌓이는 집》 → Craft Together at the Hanok Annex: A House Where Time Builds Up
  - 김빛나 작곡·아쟁발표회 Meta-message Ⅲ <시간이력지도 TIME GRAPH> → Kim Bitna's Composition and Ajaeng Recital: Meta-message III, Time Graph
- **market (전통시장)**: ○○ Market, ○○ Traditional Market, ○○ Five-day Market, ○○ Fish Market. `㈜` 같은 기호는 뺀다.

## 6. 이미 나간 영어가 틀렸을 때

번역하다가 (또는 라이브를 확인하다가) 이미 있는 영어 이름이 틀린 것을 보면:

- **이 작업이 전에 더한 이름(src `claude`)이나 예전 검토 이름(src `review`)**: 같은 입력 JSON 에 고친 영어를 넣고 `python3 tools/add_translations.py "$T" --replace` 로 바꾼다. 커밋 메시지에 `, 정정 m건` 을 덧붙인다.
- **용어집으로 만든 이름(src `glossary`)이 어색할 때**: `--replace` 없이 그대로 더하면 src `claude` 로 바뀌어 이긴다.
- **영구히 고정해야 하는 이름, 또는 사람이 고치라고 한 이름**: `tools/names/overrides_en.json` 에 넣는다. 모든 것보다 앞선다. 손으로 쓰지 말고 이렇게 더한다:

  ```sh
  python3 - "한국어 이름" "English Name" <<'EOF'
  import json, sys
  p = "tools/names/overrides_en.json"
  d = json.load(open(p, encoding="utf-8"))
  d[sys.argv[1]] = sys.argv[2]
  open(p, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=2) + "\n")
  EOF
  ```

  값을 빈 문자열(`""`)로 두면 그 이름은 영어 없이 한국어로만 나간다 (번역할 수 없거나 내면 안 되는 이름). 이 파일을 바꾼 커밋은 따로 만든다: `영어 이름 바로잡기 $D (overrides m건)`.

## 7. 끝 보고

마지막에 다음을 짧게 적는다: 오늘 날짜, 라이브 `generatedAt`(시작 때·끝날 때), 신호 커밋을 보냈는지와 그 실행 결과(주소), 번역한 이름 수와 커밋 SHA, push 실행 결과, 반영 확인 결과, 경고·고친 것, 실패한 것.

## 8. 실패했을 때

| 상황 | 할 일 |
|---|---|
| push 가 거절됨 | `git pull --rebase` 뒤 다시 (세 번까지). 강제 push 금지 |
| 권한 오류(403)로 push 못 함 | 아무것도 바꾸지 말고 끝 보고에 적는다 |
| 피드 만들기 실행이 실패 | 다시 신호를 보내지 않는다. 지금 있는 pending 을 번역해 push 한다 (그 push 실행도 피드를 새로 만들어 보게 된다). 끝 보고에 실행 주소 |
| 25분 넘게 실행이 안 끝남 | 지금 있는 pending 으로 2단계를 한다. push 실행은 앞 실행이 끝난 뒤 돈다 |
| `add_translations.py` 가 ERROR | 번역을 고쳐 다시. 끝까지 안 되는 이름은 입력에서 빼고 나머지만 더한다 (다음 날 pending 에 다시 나온다) |
| 시험(unittest)이 실패 | 커밋하지 않는다. `git checkout -- tools/names/translations_en.json` 로 되돌리고 끝 보고에 적는다 |
