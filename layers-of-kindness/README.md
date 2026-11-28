# Layers of Kindness — website

COMA 105 group project: a Metro Detroit nonprofit giving warm winter clothing,
each item paired with a personalized note from the donor.

Team: Lenny Merro, Oliver Wiest, Lamar Gentry Jr., Dario Brahimaj

## Run it
```
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

## Files
| File | What it does |
|------|--------------|
| `app.py` | The Flask app: pages, donate form checks, saving to SQLite |
| `make_logo.py` | Draws the logo with Python and writes `static/logo.svg` + `static/logo-mark.svg` |
| `templates/` | HTML for each page (`base.html` is the shared header/footer) |
| `static/style.css` | Colors and layout (same colors as the logo) |
| `static/logo.png`, `logo-mark.png` | Logo images for the presentation slides |

## Still to do
- Fill in the three "Why It Matters" stats in `templates/index.html` with real numbers from our sources.
- Add drop-off locations/dates once we decide them.
