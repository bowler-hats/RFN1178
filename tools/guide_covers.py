"""The guide keeps up with the tool, and the links hold. Run by tools/tests.py; no network. Fails when:
- a command of names.py has no place in the guide (a "covers:" comment says which page answers for it), or a page names one that is gone;
- a button, a reason or a result of the choice page is missing from the guide, in English or in French;
- the page changed since the pictures were taken;
- a relative link of the README, of docs/ or of the guide leads nowhere, or a link of the guide leaves the skill, the only folder an installed copy receives.
It does not say that the text is true."""
import glob, hashlib, json, os, re, sys, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "plugin", "skills", "rfn1178")
CODE, GUIDE = os.path.join(SKILL, "scripts"), os.path.join(SKILL, "guide")
STAMP = os.path.join(ROOT, "docs", "guide", "taken-from.txt")  # beside the pictures
# how the guide names what is outside the skill: a page, and a picture
OWN = ("https://github.com/bowler-hats/RFN1178/blob/main/", "https://raw.githubusercontent.com/bowler-hats/RFN1178/main/")
# Words of the choice page that the guide explains, and the reasons a name is ruled out ("k_…": only what comes before the detail).
WORDS = ("copy", "export", "comment", "second", "weak", "free", "taken", "used", "unknown")
BUTTONS = ("v_no", "v_maybe", "v_yes", "v_accept", "pruned", "full")
REASONS = ("k_worn", "k_neighbour", "k_form", "k_field", "k_mark")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def stamp():
    """What the pictures were taken from: the files that draw the page (left out: export.js, which no picture shows, and the font, so take the pictures again by hand if it changes)."""
    return hashlib.sha256("".join(read(p) for p in sorted(glob.glob(os.path.join(CODE, "board*")))).encode()).hexdigest()[:16]


def reason(text):
    """'Too close to {d}' and 'Trop proche de {d}' are both explained without what follows."""
    return re.split(r" ?:|\{", text)[0].strip().removesuffix(" de")


def commands(guide):
    known = set(re.findall(r'^    command\("([a-z]+)"', read(os.path.join(CODE, "names.py")), re.M))
    covered = set(" ".join(re.findall(r"<!-- covers: (.*?) -->", guide)).split())
    if not known:
        yield "no command found in names.py: this check reads it wrongly"
    yield from (f"command without a place in the guide: {c}" for c in sorted(known - covered))
    yield from (f"command of the guide that is gone: {c}" for c in sorted(covered - known))


def words(guide):
    seen = re.sub(r"<!--.*?-->", "", guide, flags=re.S).lower()
    for lang, t in json.loads(read(os.path.join(CODE, "board-text.json"))).items():
        for w in [t[k] for k in WORDS] + [t["js"][k] for k in BUTTONS] + [reason(t[k]) for k in REASONS]:
            if not re.search(rf"(?<!\w){re.escape(w.lower())}(?!\w)", seen):
                yield f"word of the page missing from the guide, {lang}: {w}"


def anchors(path):
    """The anchors GitHub gives to the titles of a page."""
    titles = re.findall(r"^#+ +(.+?) *$", re.sub(r"^```.*?^```", "", read(path), flags=re.M | re.S), re.M)
    return {re.sub(r"[^\w\- ]", "", re.sub(r"\]\(.*?\)", "", t).lower()).replace(" ", "-") for t in titles}


def links(pages):
    for page in pages:
        text = re.sub(r"^```.*?^```", "", read(page), flags=re.M | re.S)
        for link in re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'(?:src|srcset|href)="([^"]+)"', text):
            here, base = f"{os.path.relpath(page, ROOT)}: {link}", os.path.dirname(page)
            if own := next((o for o in OWN if link.startswith(o)), ""):
                link, base = link[len(own):], ROOT
            elif re.match(r"[a-z]+:", link):
                continue
            elif page.startswith(GUIDE) and os.path.relpath(os.path.join(base, link.split("#")[0]), SKILL).startswith(".."):
                yield f"{here} leaves the skill, an installed copy does not have it"
            file, _, anchor = link.partition("#")
            path = os.path.normpath(os.path.join(base, urllib.parse.unquote(file))) if file else page
            if not os.path.exists(path):
                yield f"{here} leads nowhere"
            elif anchor and anchor not in (anchors(path) if path.endswith(".md") else ()):
                yield f"{here}: no such title"


def main():
    pages = sorted(glob.glob(os.path.join(GUIDE, "*.md")))
    guide = "\n".join(map(read, pages))
    wrong = [*commands(guide), *words(guide), *links([os.path.join(ROOT, "README.md"), *sorted(glob.glob(os.path.join(ROOT, "docs", "*.md"))), *pages])]
    if read(STAMP).strip() != stamp():
        wrong.append("the choice page changed since the pictures were taken: run tools/guide_pictures.py, and look at them")
    for w in wrong:
        print("GUIDE " + w)
    return bool(wrong) or not pages


if __name__ == "__main__":
    sys.exit(main())
