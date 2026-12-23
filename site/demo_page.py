"""Shared by every Northwind page; the same file in each repository (checked in the platform's CI).

Builds the page, and is the one function the page calls once it runs in a browser:

    python site/demo_page.py --out _site
    python site/demo_page.py --check      # try every option of every control, for CI

demo.py, next to this file, says what can be changed and works out the result with the
repository's own code.
"""
from __future__ import annotations

import argparse
import html
import json
import shutil
import sys
import zipfile
from pathlib import Path

SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
SKIP = {"__pycache__", "results"}


def answer(state: str) -> str:
    """Called by app.js: the visitor's choices in, what to show out."""
    import demo

    return json.dumps(demo.view(json.loads(state)), ensure_ascii=False)


def page() -> dict:
    import demo

    book = json.loads((SITE / "chapters.json").read_text(encoding="utf-8"))
    chapter = next((c for c in book["chapters"] if c["repo"] == demo.REPO), None)
    return {"repo": demo.REPO, "question": chapter["question"] if chapter else demo.QUESTION, "book": book,
            "about": demo.ABOUT, "controls_title": demo.CONTROLS_TITLE, "controls": demo.CONTROLS,
            "presets": getattr(demo, "PRESETS", {}), "state": demo.STATE, "first": demo.view(dict(demo.STATE))}


def build(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    data = page()
    text = (SITE / "index.html").read_text(encoding="utf-8")
    values = {"title": html.escape(f"{data['question']} {data['repo']}"), "description": html.escape(data["about"]),
              "first": json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")}
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    (out / "index.html").write_text(text, encoding="utf-8")
    for name in ("app.js", "style.css"):
        shutil.copy(SITE / name, out / name)
    import demo

    with zipfile.ZipFile(out / "app.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for folder in ("site", *demo.FILES):
            source = ROOT / folder
            for path in [source] if source.is_file() else sorted(source.rglob("*")):
                if path.is_file() and not SKIP & set(path.relative_to(source).parts):
                    z.write(path, path.relative_to(ROOT))


def check() -> int:
    """Every option of every control, from every example, has an answer that can be shown."""
    import demo

    presets = [{**demo.STATE, name: value, **sets} for name, by_value in getattr(demo, "PRESETS", {}).items()
               for value, sets in by_value.items()]
    tried = 0
    for start in [dict(demo.STATE), *presets]:
        for c in demo.CONTROLS:
            choices = {"toggle": [True, False], "text": ["", "a <b> & 612 345 678"]}.get(c["type"])
            if c["type"] == "range":
                choices = [c["min"], c["max"]]
            elif c["type"] == "select":
                choices = [o["value"] for o in c["options"]]
            for value in choices or []:
                shown = json.loads(answer(json.dumps({**start, c["name"]: value})))
                if not shown["answer"] or not shown["blocks"]:
                    raise SystemExit(f"nothing to show for {c['name']} = {value!r}")
                tried += 1
    return tried


def main() -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--out", type=Path, default=ROOT / "_site")
    ap.add_argument("--check", action="store_true", help="also try every option of every control")
    args = ap.parse_args()
    if args.check:
        print(f"{check()} combinations answered")
    build(args.out)
    print(f"built {args.out}")
    return 0


sys.path[:0] = [str(ROOT / "src"), str(SITE), str(ROOT)]

if __name__ == "__main__":
    sys.exit(main())
