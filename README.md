# 한국을 보다 (Korea Insight) — 공개 페이지와 전시 피드

GitHub Pages 로 공개하는 것:

- `privacy.html` 개인정보처리방침 (원본 `privacy-policy.md`, 개발 저장소의 `release/privacy-policy.md`)
- `feed.json`, `programs.json`, `markets.json`(앱 1.1.0~) 앱이 받아 쓰는 전시·체험 피드. GitHub Actions(`.github/workflows/feed.yml`)가 매일 `tools/build_feed.py` 로 새로 만든다 (아래 「하루 흐름」).

배포는 `site/` 의 파일을 올리는 것으로 시작하지만, 그 직전에 `keep live feed` 단계가 지금 라이브에 있는 `feed.json`·`programs.json`·`markets.json` 을 먼저 받아 와 `site/` 사본을 덮어쓴다. 그래서 저장소에 커밋된 오래된 사본이 라이브를 되돌리지 않는다. push 로 돌 때는 라이브 피드가 오늘(KST) 만든 것이면 피드를 새로 만들지 않고, 라이브 피드에 영어 이름만 다시 붙여 낸다. 오늘 것이 아니면 (GitHub 가 예약 실행을 건너뛰었거나 아직 안 돌렸으면) 그 push 실행이 피드를 새로 만든다.

피드 만들기(`build feed`)가 실패하면 그 자리에서 실행이 실패로 끝나고 배포하지 않는다. 라이브에는 어제 만든 피드가 그대로 남는다. (예전에는 실패해도 배포해서, 저장소 `site/` 의 2026-11-16 사본이 라이브 피드를 그 날짜로 되돌렸다.)

공공데이터포털 키는 저장소 Settings → Secrets and variables → Actions 의 `DATA_GO_KR_KEY` 에 둔다 (코드에 넣지 않는다).

영어 이름: 피드를 만든 뒤 `tools/translate_names.py` 가 `titleEn`·`nameEn`·`placeEn` 을 붙인다. 순서는 `tools/names/overrides_en.json`(사람이 고친 것) → `tools/names/translations_en.json`(번역 캐시) → 용어집·로마자. 기계 번역은 쓰지 않는다. 그래도 영어가 없는 이름은 앱에서 한국어로 보이고, 실행마다 `tools/names/pending_en.json` 에 적혀 커밋된다. 새 이름은 매일 아침 Claude 예약 작업(routine, 사용자 계정의 클라우드 Claude Code 세션)이 번역해 `tools/add_translations.py` 로 `translations_en.json` 에 src `claude` 로 더하고 main 에 push 한다. 그 push 실행이 몇 분 안에 라이브 피드에 영어를 붙인다. 예약 작업이 따르는 절차: [`tools/names/TRANSLATE_ROUTINE.md`](tools/names/TRANSLATE_ROUTINE.md).

### 하루 흐름

1. 03:10 KST 예약 실행(schedule)이 피드를 만든다. GitHub 는 이것을 자주 몇 시간 늦추거나 건너뛴다 (그래도 남겨 둔다. 먼저 돌면 아래 3 의 push 는 영어 이름만 다시 붙인다).
2. 07:20 KST 쯤 Claude 예약 작업이 시작한다. 라이브 `feed.json` 의 `generatedAt` 이 오늘이 아니면 `tools/names/.trigger` 에 오늘 날짜를 써서 「피드 만들기 신호」 커밋을 push 한다.
3. 그 push 실행이 오늘 피드가 없음을 보고 피드를 새로 만들어 배포하고, 새 `pending_en.json` 을 커밋한다 (자동 커밋은 `GITHUB_TOKEN` + `[skip ci]` 라 실행을 다시 부르지 않는다).
4. 예약 작업은 그 실행이 끝나기를 기다린 뒤(최대 25분, 공개 Actions API) pull 해서 `pending_en.json` 의 이름을 번역하고 「영어 이름 번역 YYYY-MM-DD (n건)」 커밋을 push 한다.
5. 그 push 실행은 오늘 피드가 이미 있으므로 피드를 새로 만들지 않고 영어 이름만 다시 붙여 배포한다 (2~5분).

예약 작업은 하루에 적어도 커밋 하나를 push 하므로, 예약 실행이 빠진 날도 아침에 그날 피드가 만들어진다.
