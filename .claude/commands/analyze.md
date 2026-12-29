---
description: 논문 한 편의 arXiv 원문을 읽어 사이트에 발행되는 한글 재작성본(tracks/analysis/<arxiv-id>.md)을 생성
argument-hint: <arXiv id> [프로젝트 페이지·코드 URL]
---

- **실행** — `.claude/prompts/analyze.txt` 를 읽고 그대로 실행. 출력 형식의 정본은
  `tracks/analysis/AUTHORING.md`.
- **인자** — `$ARGUMENTS` = arXiv id (재작성본이 있으면 그 자리에서 다시 쓴다). 함께 준 URL 은 `links:` 에 그대로 적을 주소다. 비어 있으면 묻고 멈춘다.
