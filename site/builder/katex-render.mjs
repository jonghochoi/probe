// With `throwOnError: false` a parse error neither throws nor reaches `strict`; it returns a `katex-error` span.

import { readFileSync } from "node:fs";
import katex from "katex";

const input = JSON.parse(readFileSync(0, "utf8"));
const html = {};
const warnings = [];

for (const { h, tex, display } of input.items) {
  let out;
  try {
    out = katex.renderToString(tex, {
      displayMode: !!display,
      throwOnError: false,
      strict: (code, msg) => {
        warnings.push({ h, tex, code, msg });
        return "ignore";
      },
      output: "html",
      trust: false,
    });
    const parseError = out.match(/<span class="katex-error" title="([^"]*)"/);
    if (parseError) {
      warnings.push({ h, tex, code: "parse", msg: parseError[1] });
    }
  } catch (err) {
    warnings.push({ h, tex, code: "fatal", msg: String(err && err.message) });
    out = `<code class="math-error">${tex.replace(/[&<>]/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]
    )}</code>`;
  }
  html[h] = out;
}

process.stdout.write(JSON.stringify({ html, warnings }));
