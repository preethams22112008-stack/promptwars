"""Build a 100% self-contained root index.html for GitHub Pages and update the GitHub zip."""

from __future__ import annotations

import pathlib
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent


def main() -> None:
    css = (ROOT / "frontend/styles.css").read_text(encoding="utf-8")
    scripts = [
        (ROOT / "frontend/i18n.js").read_text(encoding="utf-8"),
        (ROOT / "frontend/personas.js").read_text(encoding="utf-8"),
        (ROOT / "frontend/engine.js").read_text(encoding="utf-8"),
        (ROOT / "frontend/components/ui.js").read_text(encoding="utf-8"),
        (ROOT / "frontend/components/OnboardingForm.js").read_text(encoding="utf-8"),
        (ROOT / "frontend/components/DailyPlanView.js").read_text(encoding="utf-8"),
        (ROOT / "frontend/components/WhatIfSimulatorView.js").read_text(encoding="utf-8"),
        (ROOT / "frontend/components/ChatView.js").read_text(encoding="utf-8"),
        (ROOT / "frontend/components/CommunityView.js").read_text(encoding="utf-8"),
        (ROOT / "frontend/app.js").read_text(encoding="utf-8"),
    ]

    template = """<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>CleanAir Companion — Winter Smog & Urban Air Action Guide</title>
  <meta name="theme-color" content="#0f766e" />
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
__CSS__
  </style>
  <script crossorigin src="https://unpkg.com/react@18.3.1/umd/react.production.min.js"></script>
  <script crossorigin src="https://unpkg.com/react-dom@18.3.1/umd/react-dom.production.min.js"></script>
  <script crossorigin src="https://unpkg.com/htm@3.1.1/dist/htm.umd.js"></script>
</head>
<body class="bg-slate-50 text-slate-900 min-h-screen">
  <div id="root">
    <div class="max-w-3xl mx-auto p-6 text-center text-slate-600">
      Loading CleanAir Companion...
    </div>
  </div>
__SCRIPTS__
</body>
</html>
"""
    script_tags = "  <script>window.__CLEANAIR_STATIC_ONLY__ = true;</script>\n" + "\n".join(
        f"  <script>\n{code}\n  </script>" for code in scripts
    )
    html = template.replace("__CSS__", css).replace("__SCRIPTS__", script_tags)
    (ROOT / "index.html").write_text(html, encoding="utf-8")

    out_zip = ROOT.parent / "cleanair-companion-github.zip"
    skip = {".venv", ".pytest_cache", "__pycache__", ".env"}
    files = [
        p for p in ROOT.rglob("*") if p.is_file() and not (set(p.parts) & skip)
    ]
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.relative_to(ROOT).as_posix())

    print(
        f"STANDALONE_INDEX_BYTES={(ROOT / 'index.html').stat().st_size} "
        f"ZIP_FILES={len(files)} ZIP_KB={round(out_zip.stat().st_size / 1024, 1)}"
    )


if __name__ == "__main__":
    main()
