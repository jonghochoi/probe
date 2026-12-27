"""KaTeX as a build step: pages carry placeholders, one node call renders every formula missing from the cache."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

KATEX_VERSION = "0.16.22"

_HERE = Path(__file__).resolve().parent

_PLACEHOLDER = re.compile(r"<!--K:([0-9a-f]{16})-->")


def _key(tex: str, display: bool) -> str:
    raw = f"{'D' if display else 'I'}|{tex}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


class KatexRenderer:
    def __init__(self, cache_dir: Path):
        self._cache_file = cache_dir / "katex.json"
        self._cache: dict[str, str] = {}
        self._pending: dict[str, tuple[str, bool]] = {}
        self.warnings: list[dict] = []
        self._warned: set[str] = set()
        self.rendered = 0
        try:
            self._cache = json.loads(self._cache_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass

    def save_cache(self) -> None:
        self._cache_file.parent.mkdir(parents=True, exist_ok=True)
        self._cache_file.write_text(json.dumps(self._cache), encoding="utf-8")

    def _emit(self, tex: str, display: bool) -> str:
        h = _key(tex, display)
        if h not in self._cache:
            self._pending[h] = (tex, display)
        elif h not in self._warned and 'class="katex-error"' in self._cache[h]:
            # A cached render skips the node call that would have reported the parse error.
            self._warned.add(h)
            self.warnings.append({"h": h, "tex": tex, "code": "parse",
                                  "msg": "KaTeX parse error (cached render)"})
        return f"<!--K:{h}-->"

    def inline(self, tex: str) -> str:
        return self._emit(tex, False)

    def block(self, tex: str) -> str:
        return f'<div class="math-display">{self._emit(tex, True)}</div>'

    def flush(self) -> None:
        if not self._pending:
            return
        payload = {
            "items": [
                {"h": h, "tex": tex, "display": display}
                for h, (tex, display) in sorted(self._pending.items())
            ]
        }
        node = shutil.which("node") or "node"
        # ESM ignores NODE_PATH: katex must sit in builder/node_modules.
        try:
            proc = subprocess.run(
                [node, str(_HERE / "katex-render.mjs")],
                input=json.dumps(payload),
                capture_output=True,
                text=True,
                check=True,
            )
        except FileNotFoundError as exc:
            raise KatexUnavailable(f"node not found ({node}). Install Node 20+.") from exc
        except subprocess.CalledProcessError as exc:
            raise KatexUnavailable(
                f"katex render failed. Install it next to the package:\n"
                f"  npm install --no-save --prefix {_HERE} katex@{KATEX_VERSION}\n"
                f"stderr: {exc.stderr.strip()[:500]}"
            ) from exc

        result = json.loads(proc.stdout)
        self._cache.update(result["html"])
        for warning in result.get("warnings", []):
            self._warned.add(warning["h"])
            self.warnings.append(warning)
        self.rendered += len(self._pending)
        self._pending.clear()

    def splice(self, html: str) -> str:
        return _PLACEHOLDER.sub(lambda m: self._cache.get(m.group(1), ""), html)


class KatexUnavailable(RuntimeError):
    pass
