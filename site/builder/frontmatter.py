from __future__ import annotations

FENCE = "---"
_BLOCK = {">": " ", "|": "\n"}


def parse(text: str) -> tuple[dict[str, str], str]:
    lines = text.split("\n")
    if not lines or lines[0].strip() != FENCE:
        return {}, text

    front: dict[str, str] = {}
    block_key = ""
    block_join = " "
    block_lines: list[str] = []

    def close_block() -> None:
        nonlocal block_key
        if block_key:
            front[block_key] = block_join.join(block_lines).strip()
            block_key = ""

    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == FENCE:
            close_block()
            return front, "\n".join(lines[i + 1:]).lstrip("\n")

        # Must precede the flat-key branch: an indented block line may contain a colon.
        if block_key and (not line.strip() or line[:1] in " \t"):
            block_lines.append(line.strip())
            continue
        close_block()

        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if ":" not in stripped:
            raise ValueError(f"front-matter line is not `key: value`: {line!r}")
        key, _, value = stripped.partition(":")
        key = key.strip()
        value = value.strip()
        if not key or key.startswith("-"):
            raise ValueError(f"front-matter supports flat keys only: {line!r}")
        if value in _BLOCK:
            block_key, block_join, block_lines = key, _BLOCK[value], []
            continue
        front[key] = value.strip("'\"")

    raise ValueError("front-matter opened with `---` but never closed")


def as_list(value: str) -> list[str]:
    inner = (value or "").strip().lstrip("[").rstrip("]")
    return [item.strip().strip("'\"") for item in inner.split(",") if item.strip()]
