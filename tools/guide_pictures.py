"""Takes the pictures of the README and of the user guide from the real choice page, on a made-up search: light and dark. All show the same search, so that no two pictures contradict each other.
Run it again when the page changes; nothing is drawn by hand. No network, no account.
Needs what the page tests need (tests/requirements.txt); CHROMIUM names another browser program."""
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "tests"), os.path.join(ROOT, "plugin", "skills", "rfn1178", "scripts")]
import alone  # noqa: E402,F401 (first: nothing reaches the accounts nor the network)
import board  # noqa: E402
import guide_covers  # noqa: E402
import test_page  # noqa: E402
from wording import flat, review  # noqa: E402

time.time = lambda: 1798534800  # the page shows when it was written: the same minute at each run
FREE, TAKEN = ["free", "", 1], ["taken", "https://example.org", 1]
# name, what is understood at once, second layer, weak point, name it comes from, opinion, npm
NAMES = [
    ("Cloche", "the glass bell that shelters a young plant", "it watches over, and lets the light through", "read as “bell” in French", "", ["yes", "short, and I can see it", 5], FREE),
    ("Trellis", "what a climbing plant leans on", "support that asks for nothing", "already used by several tools", "", ["maybe", "", 5], TAKEN),
    ("Loam", "the good soil", "everything starts there", "hard to hear on the phone", "", ["no", "too heavy", 5], FREE),
    ("Windowsill", "where the pots live", "at home, not in a greenhouse", "ten letters", "", None, FREE),
    ("Bell Jar", "the same shelter, in plain English", "a jar one lifts to look", "two words", "Cloche", None, FREE),
    ("Cold Frame", "the box that protects seedlings", "patience until spring", "two words", "Cloche", None, FREE),
    ("Handlight", "the gardener's old word for a small cloche", "a light one carries", "may be read as a torch", "Cloche", None, FREE),
    ("Lantern Cloche", "a cloche with a top that opens", "it lets the plant breathe", "long", "Cloche", None, FREE),
]
search = test_page.search()
model = search["names"]["cubier"]
search["brief"].update(project="Plant diary", gesture="look after", character="quiet, homely")
search["names"] = {}
for name, surface, second, weak, parent, opinion, npm in NAMES:
    one = dict(model, name=name, surface=surface, second=second, weak=weak, wave=2 if parent else 1, source="https://example.org",
               screen={"github-repos": FREE, "npm": npm}, **{"from": parent})
    one.pop("reaction", None)
    if opinion:
        one["reaction"] = opinion
    else:  # as a name is first presented: neither its second layer nor the same name elsewhere has been looked for
        one.update(source="", homonym=None)
    search["names"][flat(name)] = one
# what the "ruled out" list shows, one name a reason, judged by the script itself; and one card where every kind of result is found
search["brief"]["neighbours"] = ["Pottings", "Garden Log", "Sprout Book"]
for name, change in [
    ("Nova", {}),
    ("Potting", {}),
    ("Greenhouse", {"homonym": {"verdict": "same-field", "evidence": "another plant diary", "near": ""}}),
]:
    blocked = review(name, search["brief"]["neighbours"])["blocked"]
    if not blocked and not change:
        sys.exit(f"{name} is no longer ruled out: the picture would show a reason that the script does not give")
    search["names"][flat(name)] = dict(search["names"]["windowsill"], name=name, blocked=blocked, **change)
search["names"]["belljar"].update(screen={"belljar.garden": FREE, "bell-jar.garden": FREE, "github-repos": ["used", "https://example.org", 1], "npm": TAKEN, "pypi": ["?", "", 1]})
from PIL import Image  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

BADGES = """marks => { for (const [n, where, x, y] of marks) {
  const at = document.querySelector(where) || [...document.querySelectorAll("button")].find(e => e.textContent === where), r = at.getBoundingClientRect(), b = document.createElement("b"); b.textContent = n;
  b.style.cssText = `position:fixed;z-index:99;left:${r.left + r.width * x - 13}px;top:${r.top + r.height * y - 13}px;width:26px;height:26px;border-radius:50%;` +
    "background:#b3261e;color:#fff;font:700 15px/26px system-ui;text-align:center;box-shadow:0 0 0 2px #fff"; document.body.append(b); } }"""
PARTS = [(1, ".list .acts", -0.2, 0.5), (2, ".card h2", 2.4, 0.5), (3, ".card textarea", 0.9, 0.5), (4, "Pruned", -0.3, 0.5), (5, ".tabs .s-rest", 1.12, 0.5), (6, ".out-menu", 1.0, 1.35)]


GUIDE = os.path.join("docs", "guide")  # outside the skill, which names them by their address on GitHub: an installed copy stays light


def shoot(page, name, scheme, folder=GUIDE, **more):
    page.mouse.move(0, 0)
    path = os.path.join(ROOT, folder, f"{name}-{scheme}.png")
    page.screenshot(path=path, **more)
    Image.open(path).convert("RGB").quantize(256, dither=Image.Dither.NONE).save(path, optimize=True)  # 256 colours keep them light


def box(page, where):
    return {"clip": page.locator(where).bounding_box()}


os.makedirs(os.path.join(ROOT, GUIDE), exist_ok=True)
with tempfile.TemporaryDirectory() as folder, sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None)
    for scheme in ("light", "dark"):
        def opened(content, height=640):
            path = os.path.join(folder, "index.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(board.page(content, test_page.parts(content)))
            page = browser.new_page(viewport={"width": 1100, "height": height}, device_scale_factor=2, color_scheme=scheme, timezone_id="UTC")
            page.goto("file://" + path)
            page.click(".s-new")
            return page
        page = opened(search)
        shoot(page, "choice-page", scheme, "docs")
        page.evaluate(BADGES, PARTS)
        shoot(page, "the-page", scheme)
        page = opened(search)
        shoot(page, "results", scheme, **box(page, ".card"))
        page.click(".tabs .s-out")
        shoot(page, "ruled-out", scheme, clip={"x": 0, "y": 40, "width": 540, "height": 280})
    browser.close()
with open(guide_covers.STAMP, "w", encoding="utf-8") as f:  # guide_covers.py compares: the page may change, not in silence
    f.write(guide_covers.stamp() + "\n")
