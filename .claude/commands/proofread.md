---
description: 기존 재작성본(tracks/analysis/<arxiv-id>.md)을 원문과 공개 코드에 다시 대조해 /loop 로 최소 N회(기본 2, 최대 2N) 교정
argument-hint: "[<arXiv id | alias>] [--rounds N]"
---

- **실행** — `loop` 스킬을 간격 없이 호출하고 루프 프롬프트로 한 줄을 넘긴다: `.claude/prompts/proofread.txt 를 읽고 tracks/analysis/<id>.md 에 교정 한 회차를 그대로 실행 (최소 <N>회)`. 문장 형식의 정본은 `tracks/analysis/AUTHORING.md`.
- **인자** — `$ARGUMENTS` = 재작성본 하나(arXiv id 또는 alias — `python3 site/query.py show <alias>`), `--rounds N` 은 최소 회차. 비어 있으면 이 세션에서 쓰거나 고친 재작성본이 정확히 하나일 때 그것, 아니면 묻고 멈춘다.
