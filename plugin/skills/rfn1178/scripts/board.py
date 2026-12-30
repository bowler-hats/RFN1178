"""The search on one page: names to weigh, reactions, rejected ones and why. Written by the script after each command,
from the campaign alone, as a web page and as plain text. Nobody edits it; a copy is enough to take the search up again."""
import base64, hashlib, html, json, os, re, time, zlib
import net, sources
from domains import FREE, TAKEN, UNKNOWN, USED
from wording import flat

HERE = os.path.dirname(os.path.abspath(__file__))


def _file(name, mode="r"):
    with open(os.path.join(HERE, name), mode, encoding=None if "b" in mode else "utf-8") as f:
        return f.read()


TEXT = json.loads(_file("board-text.json"))  # one block a language; a language added there is offered by the brief
HUGE = 50_000_000  # bytes; a page may come from anyone
ORDER = (TAKEN, USED, FREE, UNKNOWN)  # "close" says too little to be read here
LABEL = {"github-repos": "GitHub", "github-accounts": "GitHub (account)", "npm-organisation": "npm (@)", "pypi": "PyPI", "mcp-registry": "MCP", "crates": "crates.io",
         "coingecko": "CoinGecko (Powered by CoinGecko)", "defillama": "DefiLlama"}  # the mention is asked for by the terms of its API, art. 4.3


def texts(c):
    return TEXT.get(c["brief"].get("language"), TEXT["en"])


def _when(c, T, plain=True):
    """The machine that writes the board is often on another clock than the person: the page tells the time of its reader, the plain text names its own."""
    now = time.time()
    when = time.strftime(T["time"] + " %Z", time.localtime(now))
    if not plain:
        when = f'<time datetime="{time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now))}" data-form="{T["time"]}">{when}</time>'
    return T["sub"].format(wave=c.get("wave", 1), when=when)


def _weak(x, parts, T):
    """Its weak point, and what the registers read before an opinion have to say."""
    return "; ".join([w for w in [net.clean(x.get("weak"), 400)] if w] + [T["l_" + k].format(d=net.clean(told(d, T), 160)) for k, d in parts.get("legal", lambda x: ())(x)])


def told(detail, T):
    """What a check found, in the language of the page: the sentences of the script are replaced, the names found stay as they are."""
    for said, here in T.get("said", ()):
        detail = re.sub(said, here, detail or "")
    return detail or ""


SAME = {"almost": "maybe", "option": "maybe"}  # words of earlier versions


def opinion(x):
    """(verdict, why, when): adopt, yes, maybe, no, note (a comment alone) or nothing."""
    v, why, at = (list(x.get("reaction") or ()) + ["", "", 0])[:3] if len(x.get("reaction") or ()) != 2 else [*x["reaction"], 0]
    return SAME.get(v, v), why or "", at or 0


def ident(x):
    """A name as an address: letters, digits and dashes only, whatever its script."""
    k = flat(x["name"])
    return k if re.fullmatch(r"[a-z0-9_-]{1,80}", k) else "x" + hashlib.sha256(k.encode()).hexdigest()[:20]


def places(c, parts):
    """{key: where the name stands}: adopt, yes, maybe, no (the person's word), out (ruled out by the checks), rest (not fully
    checked), new or old (waiting for an opinion, from the latest wave or before). The page and its plain text share it."""
    out, S = {r["name"]: r["kind"] for r in parts["rejected"]}, {}
    for k, x in c["names"].items():
        said = opinion(x)[0]
        S[k] = "out" if out.get(x["name"], "no") != "no" else said if said in ("adopt", "yes", "maybe", "no") else "rest" if parts["held"](x) else "new"
    last = max((c["names"][k].get("wave", 1) for k, v in S.items() if v == "new"), default=1)  # it answers the last opinions
    return {k: "old" if v == "new" and c["names"][k].get("wave", 1) != last else v for k, v in S.items()}


def families(c):
    """{parent's key or "": [names it gave]}; a parent that is missing or turns in circles counts for nothing."""
    N, out = c["names"], {}
    for k, x in N.items():
        up, seen = flat(x.get("from") or ""), {k}
        while up in N and up not in seen:
            seen.add(up)
            up = flat(N[up].get("from") or "")
        direct = flat(x.get("from") or "")
        out.setdefault(direct if direct in N and up not in seen else "", []).append(x)
    return out


def _state(x, parts):
    """[(state, places)] in plain words, most serious first; the registers of marks are left to the verdict."""
    full = parts["known"](x) if "known" in parts else x.get("full") or x.get("screen") or {}
    r = {k: v[0] for k, v in full.items() if not k.startswith(("trademarks", "companies", "word-", "hacker"))}
    if parts["own"]:
        r.pop("github-accounts", None)
    return [(s, [[LABEL.get(k, k), sources.address(k, x["name"], *full[k][:2]) if s in (TAKEN, USED) or s == UNKNOWN and "https://" in full[k][1] else ""] for k, v in r.items() if v == s]) for s in ORDER if s in r.values()]


def because(r, T):
    return T["k_" + r["kind"]].format(d=(told(r["detail"], T) if r["kind"] in ("mark", "form") else r["detail"]) or T["noreason"])


def _view(c, parts, T):
    """Each name as the page shows it. Plain text only: the page never reads it as markup."""
    S, why = places(c, parts), {r["name"]: r for r in parts["rejected"]}
    up = {flat(x["name"]): k for k, xs in families(c).items() for x in xs}
    ids = {k: ident(x) for k, x in c["names"].items()}
    # an address that is only the domain itself is left for the page to write: a long search holds thousands of them
    short = lambda found: [n if url == "https://" + n else [n, url] if url else [n] for n, url in found]
    rows = []
    for k, x in c["names"].items():
        (said, comment, at), homonym = opinion(x), x.get("homonym") or {}
        ruled = S[k] == "out"
        r = why[x["name"]] if ruled else None
        if S[k] == "no" and (more := parts.get("behind", lambda x: None)(x)):  # turned down, and ruled out all the same if the person changes their mind
            r = {"kind": more[0], "detail": more[1]}
        idle = "out" if r else S[k] if S[k] in ("out", "rest", "new", "old") else "rest" if parts["held"](x) else "new"  # what it is when its opinion is withdrawn
        text = lambda f, n=400: net.clean(x.get(f), n)
        rows.append({
            "id": ids[k], "name": text("name", 60), "from": ids.get(up.get(k), ""), "origin": "" if up.get(k) else text("from", 60), "wave": x.get("wave", 1),
            "v": "" if said == "note" or ruled else said, "was": said if ruled and said in ("yes", "maybe") else "", "c": comment, "at": int(at), "idle": idle,
            "label": T["short"][r["kind"]] if r else T["js"]["s_" + idle], "reason": net.clean(because(r, T), 400) if r else T["nodomain"] if idle == "rest" and parts.get("crowded", lambda x: False)(x) else "",
            "acts": ["no", "maybe", "yes"] if not r else ["no"] * (not ruled) + ["accept"] * (r["kind"] != "form"),
            "surface": text("surface"), "acronym": text("acronym"), "second": text("second"), "source": x.get("source") or "", "weak": _weak(x, parts, T),
            "places": [["soft" if s == UNKNOWN else s, short(found)] for s, found in _state(x, parts)],
            "elsewhere": net.clean(homonym.get("evidence"), 400) if homonym.get("verdict") == "other-field" else "",
            "near": net.clean(homonym.get("near"), 200), "searched": homonym.get("verdict") not in (None, "not-searched"),
        })
    return rows


def notes(c):
    """[(text, day)] of the general notes, the latest first."""
    day = texts(c)["time"].split()[0]
    return [(net.clean(t, 1000), time.strftime(day, time.localtime(at / 1000))) for t, at in reversed(c.get("notes") or [])]


def _pack(c):
    """The campaign, whole, for the next session: what a check found (a special price, the nearest marks) is written nowhere else.
    The page itself never reads it, so it travels compressed."""
    return base64.b64encode(zlib.compress(json.dumps(c, ensure_ascii=False, separators=(",", ":")).encode(), 9)).decode()


def _unpack(s):
    d = zlib.decompressobj()
    out = d.decompress(base64.b64decode(s, validate=True), HUGE)
    if not d.eof:
        raise ValueError("cut short, or too large")
    return out.decode()


def page(c, parts):
    """The web page: board.html, with everything it needs inside, so that it calls nobody."""
    T, b = texts(c), c["brief"]
    facts = [(T["gesture"], b["gesture"]), (T["character"], b["character"]), *([(T["unique"], b["unique"])] if b.get("unique") else []), (T["neighbours"], ", ".join(b["neighbours"])), (T["marks"], T[parts["weight"]])]
    data = lambda v: json.dumps(v, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    words = {**T["js"], **{k: T[k] for k in ("comment", "none", "why", "second", "acronym", "source", "unverified", "weak", "elsewhere", "near", "notes")},
             "found": {"soft": T["unknown"], **{s: T[s] for s in ORDER if s != UNKNOWN}}}
    if parts["weight"] == "block":
        words["h_judge"] = T["h_brand"]
    project = net.clean(b["project"], 80)
    fill = {k: html.escape(T[k]) for k in ("copy", "brief", "export", "png", "pdf")}
    before, after = T["title"].split("{project}")
    said, part = notes(c), lambda kind, s: f'<span class="{kind}">{html.escape(s)}</span>'
    fill.update(
        heading=(part("lead", before) if before else "") + html.escape(project) + (part("lead", after) if after else ""),
        count=html.escape(T["note1" if len(said) == 1 else "noteN"].format(n=len(said))) if said else "",
        notes=(f'<dt class="note">{html.escape(T["notes"])}</dt>' + "".join(f'<dd class="note"><span class="soft">{day}</span> {html.escape(t)}</dd>' for t, day in said)) if said else "",
        lang=b.get("language") if b.get("language") in TEXT else "en",
        title=html.escape(T["title"].format(project=project)),
        when=_when(c, T, False),
        facts="".join(f"<dt>{html.escape(k)}</dt><dd>{html.escape(net.clean(v, 400))}</dd>" for k, v in facts),
        font=base64.b64encode(_file("literata.woff2", "rb")).decode(),
        css=_file("board.css"),
        js=_file("board.js").replace("/*EXPORTS*/", _file("export.js")),
        campaign=_pack(c),
        view=data({"T": words, "project": project, "notes": said, "names": _view(c, parts, T)}),
    )
    return re.sub(r"\{\{(\w+)\}\}", lambda m: fill[m[1]], _file("board.html"))


def _cell(s, size=300):
    """Text for a Markdown file: no tag, no link, no picture but ours."""
    return re.sub(r"([\[\]<])", r"\\\1", net.clean(s, size))


def _branches(c, S, T, why):
    """The same tree as a nested list, names without an opinion nor descendants counted only."""
    kin, out = families(c), []

    def down(key, depth):
        others = 0
        for x in kin.get(key, ()):
            k, (said, comment, _) = flat(x["name"]), opinion(x)
            if k in kin or said:
                stands = T["short"][why[x["name"]]] if S[k] == "out" else T["js"]["s_" + S[k]]
                out.append("  " * depth + f"- {_cell(x['name'], 60)}, {stands}" + (f"{T['js']['colon']}{_cell(comment, 200)}" if comment else ""))
                down(k, depth + 1)
            else:
                others += 1
        if others:
            out.append("  " * depth + "- " + T["others"].format(n=others))
    down("", 0)
    return "\n".join(out)


def plain(c, parts):
    T, S = texts(c), places(c, parts)
    at = lambda *which: [x for k, x in c["names"].items() if S[k] in which]
    table = lambda head, rows: "\n".join("| " + " | ".join(r) + " |" for r in [head, ["---"] * len(head), *rows]) if rows else T["none"]
    source = lambda x: f" ([{T['source']}]({x['source']}))" if x.get("source") else f" ({T['unverified']})"
    names = lambda L: ", ".join(_cell(x["name"], 60) for x in L)
    comments = lambda L: table([T["name"], T["comment"]], [[_cell(x["name"]), (_cell(opinion(x)[1], 1000) or T["noreason"]) + other(x)] for x in L])
    behind = parts.get("behind", lambda x: None)  # what else rules out a name turned down
    other = lambda x: f" ({_cell(because({'kind': b[0], 'detail': b[1]}, T))})" if opinion(x)[0] == "no" and (b := behind(x)) else ""
    out = [f"# {T['title'].format(project=_cell(c['brief']['project']))}", _when(c, T)]
    if said := notes(c):
        out += [f"## {T['notes']}", "\n".join(f"- {day}{T['js']['colon']}{_cell(t, 1000)}" for t, day in said)]
    out += [f"## {T['tree']}", _branches(c, S, T, {r["name"]: r["kind"] for r in parts["rejected"]})]
    out += [f"## {T['weigh']} ({len(at('new'))})", table([T["name"], T["second"], T["weak"]], [[_cell(x["name"]), (_cell(x["acronym"]) + ". " if x.get("acronym") else "") + _cell(x["second"]) + source(x), _cell(_weak(x, parts, T), 600)] for x in at("new")])]
    if at("old"):
        out += [f"## {T['older']}", names(at("old"))]
    for k in ("adopt", "yes", "maybe", "no"):
        if at(k):
            out += [f"## {T['js']['t_' + k].capitalize()} ({len(at(k))})", comments(at(k))]
    ruled = [r for r in parts["rejected"] if r["kind"] != "no"]
    out += [f"## {T['out']} ({len(ruled)})", table([T["name"], T["why"], T["back"]], [[_cell(r["name"]), _cell(because(r, T)), T["b_" + r["kind"]]] for r in ruled])]
    if at("rest"):
        out += [f"## {T['wait']}", names(at("rest"))]
    return "\n\n".join(out) + "\n"


def write(c, parts, campaign):
    """Both forms, beside the campaign file."""
    folder, name = os.path.split(os.path.splitext(campaign)[0])
    base = os.path.join(folder, name.replace("campaign", "board") if "campaign" in name else name + "-board")
    net.write_file(base + ".html", page(c, parts))
    net.write_file(base + ".md", plain(c, parts))
    return base


def recover(path):
    """The campaign carried by a board page, or None."""
    with open(path, encoding="utf-8", errors="replace") as f:  # any file may be given: one that is no text holds no campaign
        m = re.search(r'<script type="(?:application/json|text/plain)" id="campaign">(.*?)</script>', f.read(), re.S)
    try:
        c = json.loads(m[1] if m[1].lstrip().startswith("{") else _unpack(m[1])) if m else None  # in clear in the pages of earlier versions
    except (ValueError, zlib.error, RecursionError):
        return None
    return c if isinstance(c, dict) and isinstance(c.get("brief"), dict) and isinstance(c.get("names"), dict) else None
