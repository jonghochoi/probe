---
description: 재작성본이 이미 있는 논문 2–3편을 한 질문 아래 놓고 갈리는 자리만 쓰는 비교문(tracks/comparison/<slug>.md)을 생성
argument-hint: <arXiv id> <arXiv id> [<arXiv id>] [--refresh]
---

- **실행** — `.claude/prompts/compare.txt` 를 읽고 그대로 실행. 출력 형식의 정본은 `tracks/comparison/AUTHORING.md`.
- **인자** — `$ARGUMENTS` = arXiv id 2–3개, 준 순서가 열·카드 순서 (`--refresh` 는 덮어쓰기). 비어 있으면 후보 조합을 제안하고 멈춘다 (절차는 프롬프트).
