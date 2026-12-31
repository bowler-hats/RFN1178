#!/usr/bin/env python3
"""Draws the diagram of the README, light and dark, from the text below: docs/how-it-works-{light,dark}.svg.

    python3 tools/diagram.py            write both files
    python3 tools/diagram.py --check    fail when they no longer match this script

Its colours are those of the choice page (scripts/board.css)."""
import html, os, sys

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs")
THEMES = {
    "light": dict(bg="#e3e8ee", card="#fafbfc", ink="#0b2239", soft="#4b627b", rule="#b9c8d8", head="#0a3d66", refuse="#b3261e",
                  taste="#735600", taste_bg="#fff0b8", search="#1b5fb8", search_bg="#dbe8fb", page="#17693f", page_bg="#d2eedd"),
    "dark": dict(bg="#071b2f", card="#0a2139", ink="#e9f2fb", soft="#93b4d2", rule="#2b4c6d", head="#0c2f4e", refuse="#ff9a94",
                 taste="#ffd95a", taste_bg="#312b10", search="#7ab8ff", search_bg="#0f3054", page="#7ee8a6", page_bg="#0d3124"),
}
STORES = {"taste": "Your tastes", "search": "The search", "page": "The choice page"}
LANES = [("You", "say what you like, and why"), ("Claude", "SKILL.md: ideas and judgement"), ("The script", "names.py; in red, its safeguards")]
# title, under it, then one cell a lane: (lines, what the script refuses, stores)
STEPS = [
    ("Brief", "and tastes", [
        (["Say what the project does;", "the first time, which names", "you like and dislike"], [], []),
        (["Reads the project, writes the", "brief, looks for ten to twenty", "neighbours"], [], []),
        (["Finds your tastes, then opens", "the search"], ["Refuses an incomplete brief"], ["taste", "search"])]),
    ("Names", "one wave", [
        None,
        (["Invents about sixty names", "from four to six angles,", "keeps the best 20 to 30"], [], []),
        (["Compares each one with the", "neighbours and earlier waves"], ["Refuses repeats and", "worn-out names"], ["taste", "search"])]),
    ("Quick check", "under a minute", [
        None,
        (["Picks 8 to 12 domain", "extensions for this project,", "then presents what passed"], [], []),
        (["Looks at GitHub; as needed,", "domains, npm, PyPI, MCP"], ["Holds back a name with", "no free domain"], ["search"])]),
    ("Your opinion", "drives the rest", [
        (["Yes, maybe or no,", "with the reason"], [], ["page"]),
        (["Learns from the reason; for", "the names you like, looks for", "namesakes on the web"], [], []),
        (["Records it, draws the page", "again"], ["Two waves without a yes: the", "brief is reviewed first"], ["search", "page"])]),
    ("Full check", "finalists only", [
        (["Keep two or three names"], [], []),
        (["Runs the check, then", "explains each verdict"], [], []),
        (["Asks each place that counts;", "for a public or paid project,", "companies, trade marks too"], ["Nobody answered: “?”,", "never “free”"], ["search"])]),
    ("Adoption", "the end", [
        (["Say which one it is"], [], []),
        (["Lists what to reserve, buys", "nothing; proposes what to", "add to your tastes"], [], []),
        (["Adds the name to your tastes"], [], ["taste", "search"])]),
]
HOMES = [
    ("taste", "naming-preferences.md", [
        ("On your computer", ["~/.config/rfn1178/", "rfn1178/ in Claude Desktop’s folder"]),
        ("In the cloud: a private page titled", ["Naming preferences (RFN1178)"])]),
    ("search", "naming-campaign.json", [
        ("In the folder of your project", ["every name, check and opinion"]),
        ("In the cloud", ["taken up from the choice page"])]),
    ("page", "naming-board.html", [
        ("Beside the search", ["opens in your browser"]),
        ("In the cloud: a private page titled", ["In search of a name: <project>", "(in French: Recherche de nom)"])]),
]
W, M, X, CW, GAP = 1000, 20, [188, 458, 728], 252, 18
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
CHIP = {"taste": 94, "search": 90, "page": 128}


def draw(t):
    out = []
    add = out.append

    def text(x, y, s, size=15, fill="ink", weight=400, anchor="start", font=SANS):
        add(f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" fill="{t[fill]}" text-anchor="{anchor}">{html.escape(s)}</text>')

    def box(x, y, w, h, fill, stroke=None, r=8, width=1):
        add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{t[fill]}"' + (f' stroke="{t[stroke]}" stroke-width="{width}"' if stroke else "") + "/>")

    def chip(x, y, k):
        box(x, y, CHIP[k], 24, k + "_bg", k, 12)
        text(x + CHIP[k] / 2, y + 16.5, STORES[k], 13, k, 600, "middle")

    for x, (who, what) in zip(X, LANES):
        box(x, M, CW, 60, "head")
        add(f'<text x="{x + 14}" y="{M + 26}" font-family="{SANS}" font-size="18" font-weight="700" fill="#fff">{who}</text>')
        add(f'<text x="{x + 14}" y="{M + 47}" font-family="{SANS}" font-size="13.5" fill="#d5e4f2">{what}</text>')
    y, middles = M + 60 + 20, []
    for n, (title, under, cells) in enumerate(STEPS, 1):
        tall = max(28 + 20 * len(c[0]) + 20 * len(c[1]) + (4 if c[1] else 0) + (34 if c[2] else 0) for c in cells if c)
        mid = y + 28
        middles.append(mid)
        for i, c in enumerate(cells):
            if not c:
                continue
            yours = title == "Your opinion" and i == 0
            box(X[i], y, CW, tall, "card", "page" if yours else "rule", width=2.5 if yours else 1)
            ty = y + 26
            for line in c[0]:
                text(X[i] + 14, ty, line)
                ty += 20
            ty += 4 if c[1] else 0
            for line in c[1]:
                text(X[i] + 14, ty, line, 14, "refuse", 600)
                ty += 20
            cx = X[i] + 14
            for k in c[2]:
                chip(cx, y + tall - 36, k)
                cx += CHIP[k] + 8
        y += tall + 16
    for n, (title, under, _) in enumerate(STEPS):
        my = middles[n]
        if n + 1 < len(STEPS):
            add(f'<path d="M58 {my + 17}V{middles[n + 1] - 22}" stroke="{t["soft"]}" stroke-width="2" marker-end="url(#a)"/>')
        add(f'<circle cx="58" cy="{my}" r="15" fill="{t["head"]}"/>')
        add(f'<text x="58" y="{my + 5.5}" font-family="{SANS}" font-size="16" font-weight="700" fill="#fff" text-anchor="middle">{n + 1}</text>')
        text(82, my - 1, title, 15, "ink", 700)
        text(82, my + 17, under, 13, "soft")
    top, low = middles[1], middles[3]  # the loop: an opinion opens a new wave
    add(f'<path d="M41 {low}H32Q24 {low} 24 {low - 8}V{top + 8}Q24 {top} 32 {top}H36" fill="none" stroke="{t["page"]}" stroke-width="2.5" marker-end="url(#b)"/>')
    ly = middles[2] + 66
    box(3, ly - 21, 46, 40, "page_bg", "page", 10)
    text(26, ly - 5, "new", 13, "page", 600, "middle")
    text(26, ly + 11, "wave", 13, "page", 600, "middle")

    y += 24
    text(M, y, "Where things live", 20, "ink", 700)
    text(M + 190, y, "The labels above show who uses what. The page file is redrawn after every step.", 14, "soft")
    y += 16
    w = (W - 2 * M - 2 * GAP) / 3
    for i, (k, file, places) in enumerate(HOMES):
        x = M + i * (w + GAP)
        box(x, y, w, 196, "card", k, width=1.5)
        chip(x + 14, y + 14, k)
        text(x + 14, y + 62, file, 14.5, "ink", 700, font=MONO)
        ty = y + 88
        for where, lines in places:
            text(x + 14, ty, where, 13.5, "soft")
            ty += 19
            for line in lines:
                text(x + 14, ty, line, 13.5, "ink", 600)
                ty += 19
            ty += 6
    y += 196 + M
    title = "How RFN1178 works"
    desc = ("Six steps, shared between you, Claude and the script: brief, names, quick check, your opinion, full check, adoption. "
            "Your opinion opens a new wave of names until one is adopted. Below, where your tastes, the search and the choice page are kept.")
    head = "".join(f'<marker id="{i}" viewBox="0 0 8 8" refX="6" refY="4" markerWidth="8" markerHeight="8" markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0L8 4L0 8Z" fill="{t[c]}"/></marker>'
                   for i, c in (("a", "soft"), ("b", "page")))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {y:g}" width="{W}" height="{y:g}" role="img" aria-labelledby="how-title how-desc">'
            f'<title id="how-title">{title}</title><desc id="how-desc">{desc}</desc><defs>{head}</defs>'
            f'<rect width="{W}" height="{y:g}" rx="12" fill="{t["bg"]}"/>\n' + "\n".join(out) + "\n</svg>\n")


def main():
    stale = []
    for name, theme in THEMES.items():
        path, new = os.path.normpath(os.path.join(OUT, f"how-it-works-{name}.svg")), draw(theme)
        if "--check" in sys.argv:
            try:
                with open(path, encoding="utf-8") as f:
                    same = f.read() == new
            except OSError:
                same = False
            stale += [] if same else [path]
        else:
            os.makedirs(OUT, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(new)
            print(path)
    if stale:
        sys.exit("out of date, run tools/diagram.py: " + ", ".join(stale))


if __name__ == "__main__":
    main()
