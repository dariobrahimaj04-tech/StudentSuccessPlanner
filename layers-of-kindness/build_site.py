"""
build_site.py - turns the website (layers-of-kindness/artifact/index.html)
into a normal standalone web page at docs/index.html for GitHub Pages.

Why this script exists:
  The claude.ai version saves donations in a shared database that only
  works on claude.ai. GitHub Pages only hosts plain files (no Python server,
  no database), so this script swaps that part of the page for a simple
  version that saves notes in the visitor's own browser (localStorage).

Run it after changing the main page:
    python layers-of-kindness/build_site.py
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "layers-of-kindness" / "artifact" / "index.html"
OUT = ROOT / "docs" / "index.html"

# The JavaScript that replaces the claude.ai database code.
BROWSER_STORAGE_JS = """// ---- Saving: notes are kept in this visitor's browser (localStorage) ----
const KEY = "layers-of-kindness-notes";
function loadNotes() {
  try { return JSON.parse(localStorage.getItem(KEY) || "[]"); } catch (e) { return []; }
}
function saveNotes(list) {
  try { localStorage.setItem(KEY, JSON.stringify(list)); } catch (e) { /* private window: skip */ }
}
let notes = loadNotes();

$("donate-form").addEventListener("submit", (ev) => {
  ev.preventDefault();
  const { data, errors } = readForm();
  showErrors(errors);
  if (errors.length) return;
  notes.unshift({ ...data, createdAt: new Date().toISOString() });
  saveNotes(notes);
  renderNotes(notes);
  showDone(data.name, false);
});

renderNotes(notes);
if (!notes.length) $("notes-empty-text").textContent = "Write one in the form above and it will appear here.";
"""

START_MARKER = "// ---- Shared storage"


def build() -> None:
    page = SOURCE.read_text(encoding="utf-8")

    # 1. Swap the database code (from the marker up to </script>).
    start = page.index(START_MARKER)
    end = page.index("</script>", start)
    page = page[:start] + BROWSER_STORAGE_JS + page[end:]

    # 2. Drop a claude.ai-only setting that means nothing on a normal site.
    page = page.replace('<meta name="claude:viewport-fit-sides" content="cover">\n', "")

    # 3. Load the QR-code library (a file shipped next to the page) before our script.
    page = page.replace("<script>\n// ---- Content", '<script src="qrcode.js"></script>\n<script>\n// ---- Content', 1)

    # 4. The claude.ai page is wrapped in <html>/<head>/<body> automatically.
    #    A normal web page needs those tags itself, so we add them here.
    head_end = page.index("</style>") + len("</style>")
    head, body = page[:head_end], page[head_end:]
    page = (
        "<!doctype html>\n<html lang=\"en\">\n<head>\n"
        "<meta charset=\"utf-8\">\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">\n"
        "<meta name=\"description\" content=\"Layers of Kindness collects winter clothing for unhoused "
        "neighbors in Metro Detroit, each item paired with a personal note.\">\n"
        "<link rel=\"icon\" href=\"logo-mark.svg\">\n"
        "<style>body{margin:0}img{max-width:100%}</style>\n"
        + head + "\n</head>\n<body>\n" + body + "\n</body>\n</html>\n"
    )

    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(page, encoding="utf-8")
    # Logo files for the browser tab and for sharing.
    for name in ("logo-mark.svg", "logo.svg", "logo.png", "qrcode.js"):
        (OUT.parent / name).write_bytes((ROOT / "layers-of-kindness" / "static" / name).read_bytes())
    print(f"Built {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
