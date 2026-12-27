---
description: 재작성본 한 편을 NotebookLM 으로 슬라이드·인포그래픽·오디오·마인드맵으로 각색하고 원문 대조 점검 노트를 붙여 레포 밖 폴더에 남긴다 (커밋 없음)
argument-hint: <arXiv id | alias> [slide-deck,infographic,audio,mind-map]
---

- **실행** — `.claude/prompts/adapt.txt` 를 읽고 그대로 실행. 출력 형식의 정본은
  `tracks/adaptation/AUTHORING.md`.
- **인자** — `$ARGUMENTS` = 논문 하나(arXiv id 또는 alias)와 쉼표로 이은 종류. 종류가 없으면 `slide-deck`. 비어 있으면 어느 논문인지 묻고 멈춘다.
- **어디서** — NotebookLM 에 로그인한 로컬 머신, `PROBE_ADAPT_DIR` 아래에만 쓴다 (준비는 `tracks/adaptation/SETUP.md`). 비공개 폴더(`PROBE_PRIVATE_DIR`)는 읽지도 올리지도 않는다.
