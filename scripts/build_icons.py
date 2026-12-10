"""Build a small Font Awesome icon font with ONLY the icons the website uses.

Why: the full Font Awesome CSS + font is about 250 KB. Farmers on slow mobile internet should not download
icons we never show. This script scans the templates, JS and Python of the website, finds every "fa-..." icon
name, and writes:
  src/chashibondhu/web/static/icons/fa-solid.woff2     solid icons in use
  src/chashibondhu/web/static/icons/fa-regular.woff2   outline icons in use (only where "regular" is used)
  src/chashibondhu/web/static/icons/icons.css          the classes for those icons

Run it again after you use a NEW icon in a template (tests/test_ui1_design_system.py fails until you do).

Needs: pip install fonttools brotli   and the free Font Awesome 6 package, for example:
  npm install @fortawesome/fontawesome-free@6.5.0     (then --fa-dir node_modules/@fortawesome/fontawesome-free)
  or the "Free for Web" zip from https://fontawesome.com/download (unzip it, pass that folder)

Usage:
  python scripts/build_icons.py --fa-dir <font-awesome-free folder>
  python scripts/build_icons.py --fa-dir <folder> --check      # only list icons, write nothing
Licence: Font Awesome Free icons CC BY 4.0, font SIL OFL 1.1 (kept in the CSS header).
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "src" / "chashibondhu" / "web"
OUT = WEB / "static" / "icons"
log = logging.getLogger("build_icons")

ICON_RE = re.compile(r"fa-([a-z0-9]+(?:-[a-z0-9]+)*)")
STYLE_WORDS = {"solid", "regular", "brands", "fw", "spin", "pulse", "lg", "xl", "xs", "sm", "2x", "3x"}
FONT_FAMILY = "CB Icons"


def source_files() -> list[Path]:
    files = list((WEB / "templates").rglob("*.html")) + list((WEB / "static").glob("*.js"))
    files += list(WEB.glob("*.py"))
    return [f for f in files if f.is_file()]


def used_icons(files: list[Path]) -> tuple[set[str], set[str]]:
    """(solid names, regular names). An icon is 'regular' when it shares a line with the word regular."""
    solid, regular = set(), set()
    for f in files:
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            names = {n for n in ICON_RE.findall(line) if n not in STYLE_WORDS}
            # template tricks like fa-{{ 'user-check' if x else 'user-plus' }}
            for a, b in re.findall(r"fa-\{\{\s*'([a-z0-9-]+)'\s+if[^}]*else\s+'([a-z0-9-]+)'\s*\}\}", line):
                names |= {a, b}
            names -= STYLE_WORDS
            if not names:
                continue
            solid |= names
            if "regular" in line:
                regular |= names
    return solid, regular


def load_meta(fa_dir: Path) -> dict:
    meta = fa_dir / "metadata" / "icon-families.json"
    if not meta.is_file():
        raise SystemExit(f"not a Font Awesome Free folder (missing {meta})")
    data = json.loads(meta.read_text(encoding="utf-8"))
    out = {}
    for name, info in data.items():
        styles = {s["style"] for s in info.get("familyStylesByLicense", {}).get("free", [])
                  if s.get("family") == "classic"}
        entry = {"unicode": info["unicode"], "styles": styles}
        out[name] = entry
        for alias in info.get("aliases", {}).get("names", []):
            out.setdefault(alias, entry)
    return out


def subset(font: Path, codepoints: list[int], dest: Path) -> int:
    from fontTools import subset as fts
    opts = fts.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["*"]
    opts.notdef_outline = True
    f = fts.load_font(str(font), opts)
    s = fts.Subsetter(opts)
    s.populate(unicodes=codepoints)
    s.subset(f)
    fts.save_font(f, str(dest), opts)
    return dest.stat().st_size


def css(solid: dict[str, str], regular: set[str], version: str) -> str:
    lines = [f"/* Font Awesome Free {version} subset for ChashiBondhu (built by scripts/build_icons.py).",
             "   Icons: CC BY 4.0, font: SIL OFL 1.1, code: MIT. https://fontawesome.com/license/free */",
             f'@font-face{{font-family:"{FONT_FAMILY}";font-style:normal;font-weight:900;font-display:block;'
             'src:url(/static/icons/fa-solid.woff2) format("woff2")}']
    if regular:
        lines.append(f'@font-face{{font-family:"{FONT_FAMILY}";font-style:normal;font-weight:400;font-display:block;'
                     'src:url(/static/icons/fa-regular.woff2) format("woff2")}')
    lines += [
        f'.fa-solid,.fas,.fa-regular,.far{{font-family:"{FONT_FAMILY}";display:var(--fa-display,inline-block);'
        "font-style:normal;font-variant:normal;line-height:1;text-rendering:auto;"
        "-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale}",
        ".fa-solid,.fas{font-weight:900}.fa-regular,.far{font-weight:400}",
        ".fa-fw{text-align:center;width:1.25em}",
        ".fa-spin{animation:fa-spin 2s linear infinite}@keyframes fa-spin{to{transform:rotate(360deg)}}",
        "@media (prefers-reduced-motion:reduce){.fa-spin{animation:none}}",
    ]
    for name in sorted(solid):
        lines.append(f'.fa-{name}::before{{content:"\\{solid[name]}"}}')
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("fontTools").setLevel(logging.WARNING)
    p = argparse.ArgumentParser(description="Build the Font Awesome subset used by the website.")
    p.add_argument("--fa-dir", required=True, type=Path, help="folder of the Font Awesome Free 6 package")
    p.add_argument("--check", action="store_true", help="list icons only, write nothing")
    a = p.parse_args(argv)
    meta = load_meta(a.fa_dir)
    solid_names, regular_names = used_icons(source_files())
    known = {n: meta[n]["unicode"] for n in solid_names if n in meta}
    unknown = sorted(solid_names - set(known))
    if unknown:
        log.warning("not Font Awesome icon names (ignored): %s", ", ".join(unknown))
    regular = {n for n in regular_names if n in known and "regular" in meta[n]["styles"]}
    no_solid = sorted(n for n in known if "solid" not in meta[n]["styles"])
    if no_solid:
        log.warning("icons without a free solid style: %s", ", ".join(no_solid))
    log.info("icons in use: %d solid, %d regular (%s)", len(known), len(regular), ", ".join(sorted(regular)))
    if a.check:
        return 0
    version = json.loads((a.fa_dir / "package.json").read_text(encoding="utf-8")).get("version", "6") \
        if (a.fa_dir / "package.json").is_file() else "6"
    OUT.mkdir(parents=True, exist_ok=True)
    cps = sorted(int(known[n], 16) for n in known)
    size = subset(a.fa_dir / "webfonts" / "fa-solid-900.woff2", cps, OUT / "fa-solid.woff2")
    log.info("fa-solid.woff2: %d bytes", size)
    if regular:
        size = subset(a.fa_dir / "webfonts" / "fa-regular-400.woff2", sorted(int(known[n], 16) for n in regular),
                      OUT / "fa-regular.woff2")
        log.info("fa-regular.woff2: %d bytes", size)
    (OUT / "icons.css").write_text(css(known, regular, version), encoding="utf-8")
    log.info("icons.css written with %d icons", len(known))
    return 0


if __name__ == "__main__":
    sys.exit(main())
