# 한국을 보다 (Korea Insight) — 공개 페이지와 전시 피드

GitHub Pages 로 공개하는 것:

- `privacy.html` 개인정보처리방침 (원본 `privacy-policy.md`, 개발 저장소의 `release/privacy-policy.md`)
- `feed.json`, `programs.json`, `markets.json`(앱 1.1.0~) 앱이 받아 쓰는 전시·체험 피드. GitHub Actions(`.github/workflows/feed.yml`)가 매일 03:10 KST 에 `tools/build_feed.py` 로 새로 만든다.

배포는 `site/` 의 파일을 올리는 것으로 시작하지만, 그 직전에 `keep live feed` 단계가 지금 라이브에 있는 `feed.json`·`programs.json`·`markets.json` 을 먼저 받아 와 `site/` 사본을 덮어쓴다. 그래서 저장소에 커밋된 오래된 사본이 라이브를 되돌리지 않는다. push 로 돌 때는 페이지 파일만 바뀌므로 피드를 새로 만들지 않고, 라이브 피드를 그대로 받아 다시 낸다.

피드 만들기(`build feed`)가 실패하면 그 자리에서 실행이 실패로 끝나고 배포하지 않는다. 라이브에는 어제 만든 피드가 그대로 남는다. (예전에는 실패해도 배포해서, 저장소 `site/` 의 2026-11-16 사본이 라이브 피드를 그 날짜로 되돌렸다.)

공공데이터포털 키는 저장소 Settings → Secrets and variables → Actions 의 `DATA_GO_KR_KEY` 에 둔다 (코드에 넣지 않는다).
