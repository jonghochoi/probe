---
description: 지정한 연구 축들을 한 회차로 스카우팅해 연구 축별 리포트(tracks/scouting/P#/<날짜>.md)와 회차 파일(tracks/scouting/runs/<날짜>.md)을 커밋 하나로 남긴다
argument-hint: "[연구 축 번호 … 예: 1 3 — 비우면 전체]"
---

- **실행** — `.claude/prompts/scout.txt` 를 읽고 마스터로 그대로 실행. 출력 형식의 정본은 `tracks/scouting/AUTHORING.md`.
- **인자** — `$ARGUMENTS` = 연구 축 번호 (`1 3`, `P1 P3`). 비어 있으면 `context/P#.md` 가 있는 모든 축.
