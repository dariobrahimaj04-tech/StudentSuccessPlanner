"""
build_presentation.py - makes the downloadable versions of the presentation.

Run it from the project folder after you change docs/presentation.html:

    python layers-of-kindness/build_presentation.py

It creates three files in docs/downloads/ (the deck's Download button links to them):

  1. Layers-of-Kindness-Presentation.html
     The same interactive deck squeezed into ONE file that works with no
     internet: the QR-code library, the fonts and the logo are copied inside it.

  2. Layers-of-Kindness-Presentation.pdf
     One page per slide, with every part of each slide showing.

  3. Layers-of-Kindness-Presentation.pptx
     A PowerPoint with one picture per slide and the speaker notes filled in.
     (The slides are pictures, so edit the words in presentation.html and run
     this script again rather than editing them in PowerPoint.)

How it works, step by step:
  * Step 1 is plain Python: it reads presentation.html and swaps each outside
    file (<script src=...>, the font link, the icon) for its actual contents.
  * Step 2 needs a real browser to draw the slides. This computer controls the
    browser from Node.js, so Python runs the small helper tools/render_slides.js,
    which saves a picture of each slide plus the speaker notes.
  * Step 3 is Python again: Pillow glues the pictures into a PDF and
    python-pptx puts them into a PowerPoint.

Needs: pip install pillow python-pptx   (plus Node.js with Playwright for step 2)
"""

import base64
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.util import Inches

ROOT = Path(__file__).resolve().parent.parent          # the project folder
DOCS = ROOT / "docs"
DECK = DOCS / "presentation.html"
OUT = DOCS / "downloads"
NAME = "Layers-of-Kindness-Presentation"
RENDERER = Path(__file__).resolve().parent / "tools" / "render_slides.js"


# ---------------------------------------------------------------------------
# Step 1: one self-contained HTML file
# ---------------------------------------------------------------------------
def fetch(url: str, user_agent: str = "Mozilla/5.0") -> bytes:
    """Download a URL and return its bytes."""
    # Use the computer's certificate bundle if one is set (needed behind some proxies).
    cafile = os.environ.get("SSL_CERT_FILE") or os.environ.get("REQUESTS_CA_BUNDLE")
    context = ssl.create_default_context(cafile=cafile) if cafile else ssl.create_default_context()
    request = urllib.request.Request(url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(request, context=context, timeout=30) as response:
        return response.read()


def embed_fonts(css_url: str) -> str:
    """Download the Google Fonts stylesheet and put the font files inside it.

    Each font file becomes a "data URL" (the file's bytes written as text),
    so the browser never needs the internet to show the fonts. Only the
    Latin character sets are kept, which covers English and keeps the file small.
    """
    # A modern browser name makes Google send the small .woff2 font format.
    chrome = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
    css = fetch(css_url, chrome).decode()
    # The stylesheet is a list of blocks like:  /* latin */ @font-face { ... }
    blocks = re.findall(r"/\* ([\w-]+) \*/\s*(@font-face \{.*?\})", css, re.S)
    kept = []
    for charset, block in blocks:
        if charset != "latin":
            continue
        font_url = re.search(r"url\((.*?)\)", block).group(1)
        data = base64.b64encode(fetch(font_url)).decode()
        kept.append(block.replace(font_url, "data:font/woff2;base64," + data))
    return "\n".join(kept)


def build_offline_html() -> Path:
    html = DECK.read_text(encoding="utf-8")

    # The QR-code library: replace <script src="qrcode.js"> with its code.
    qr_code = (DOCS / "qrcode.js").read_text(encoding="utf-8")
    html = html.replace('<script src="qrcode.js"></script>', "<script>\n" + qr_code + "\n</script>")

    # The browser-tab icon: put the logo file inside the page.
    logo = base64.b64encode((DOCS / "logo-mark.svg").read_bytes()).decode()
    html = html.replace('href="logo-mark.svg"', 'href="data:image/svg+xml;base64,' + logo + '"')

    # The fonts: swap the Google Fonts link for the font files themselves.
    font_link = re.search(r'<link rel="stylesheet" href="(https://fonts\.googleapis\.com/[^"]+)">', html)
    try:
        fonts_css = embed_fonts(font_link.group(1).replace("&amp;", "&"))
        html = html.replace(font_link.group(0), "<style>\n" + fonts_css + "\n</style>")
        html = html.replace('<link rel="preconnect" href="https://fonts.googleapis.com">\n', "")
    except OSError as error:
        # No internet right now: keep the link; the deck falls back to Georgia/Arial offline.
        print("  ! could not download fonts, keeping the online link:", error)

    # Download menu: inside a downloaded file, "downloads/..." would point at
    # nothing, so send those links to the live website instead.
    site = re.search(r'siteUrl:\s*"([^"]+)"', html).group(1).rstrip("/")
    html = html.replace('href="downloads/', 'href="' + site + '/downloads/')

    target = OUT / (NAME + ".html")
    target.write_text(html, encoding="utf-8")
    return target


# ---------------------------------------------------------------------------
# Step 2: draw every slide (done by the Node helper)
# ---------------------------------------------------------------------------
def render_slides(offline_html: Path, work: Path) -> tuple[list[Path], list[str]]:
    # Rendering the offline file (not the online one) also proves it works by itself.
    subprocess.run(["node", str(RENDERER), offline_html.as_uri(), str(work)], check=True)
    pictures = sorted(work.glob("slide-*.png"))
    notes = json.loads((work / "notes.json").read_text(encoding="utf-8"))
    return pictures, notes


# ---------------------------------------------------------------------------
# Step 3: PDF and PowerPoint
# ---------------------------------------------------------------------------
def build_pdf(pictures: list[Path]) -> Path:
    pages = [Image.open(p).convert("RGB") for p in pictures]   # PDF pages can't be see-through
    target = OUT / (NAME + ".pdf")
    # resolution = pixels per inch. 2560 px / 192 = 13.33 in wide: a normal 16:9 slide size.
    pages[0].save(target, save_all=True, append_images=pages[1:], resolution=192, quality=90,
                  title="Layers of Kindness", author="Layers of Kindness (COMA 105)")
    return target


def build_pptx(pictures: list[Path], notes: list[str]) -> Path:
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)   # 16:9 widescreen
    blank = deck.slide_layouts[6]                                       # layout 6 = empty slide
    for picture, note in zip(pictures, notes):
        # Save a JPEG copy first: same look, about 10x smaller than the PNG.
        jpeg = picture.with_suffix(".jpg")
        Image.open(picture).convert("RGB").save(jpeg, quality=90)
        slide = deck.slides.add_slide(blank)
        slide.shapes.add_picture(str(jpeg), 0, 0, width=deck.slide_width, height=deck.slide_height)
        slide.notes_slide.notes_text_frame.text = note                  # shows under "Notes" in PowerPoint
    target = OUT / (NAME + ".pptx")
    deck.save(target)
    return target


def main() -> None:
    OUT.mkdir(exist_ok=True)
    print("1/3  Making the offline HTML file...")
    offline = build_offline_html()

    print("2/3  Drawing the slides in a browser...")
    work = Path(tempfile.mkdtemp(prefix="slides-"))
    try:
        pictures, notes = render_slides(offline, work)
        print("3/3  Making the PDF and PowerPoint...")
        made = [offline, build_pdf(pictures), build_pptx(pictures, notes)]
    finally:
        shutil.rmtree(work, ignore_errors=True)   # remove only the temporary pictures folder

    for path in made:
        print(f"  done  {path.relative_to(ROOT)}  ({path.stat().st_size / 1_000_000:.1f} MB)")


if __name__ == "__main__":
    sys.exit(main())
