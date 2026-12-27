---
description: 바구니의 관심 논문들을 비공개 방법론·코드베이스와 맞대어 맞대기·점수판·회차 보고, 또는 코드 맞대기를 비공개 폴더에만 쓴다 (커밋 없음)
argument-hint: "[<arXiv id | alias> | --all | --audit | <arXiv id | alias> --code <scope>]"
---

- **실행** — `.claude/prompts/distinguish.txt` 를 읽고 그대로 실행. 출력 형식의 정본은 `tracks/distinction/AUTHORING.md`.
- **인자** — `$ARGUMENTS` = (빈 값) 델타 · `<논문>` · `--all` · `--audit` · `<논문> --code <범위>`. 각 모드의 뜻은 프롬프트.
- **어디서** — 코드베이스가 있는 로컬 머신, `PROBE_PRIVATE_DIR` 아래에만 쓴다
  (준비는 `tracks/distinction/SETUP.md`).
