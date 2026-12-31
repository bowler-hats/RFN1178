"""The preferences file: found wherever an earlier session left it, merged, and put back everywhere that lasts.

Each copy ends with a line holding the fingerprints of its earlier versions. A copy that descends from another
replaces it; two copies that grew apart are merged (logged names are united, the newest rules win, the others are set aside)."""
import datetime, glob, hashlib, html, os, re, time
import net

FILE, APP = "naming-preferences.md", "rfn1178"  # the mark at the end of a copy is read whatever name it carries
MARK = re.compile(r"\n*<!-- [\w-]+:sync (\S+) text=([0-9a-f,]*) rows=([0-9a-f,]*) -->\s*")
HEAD = "## Reactions\n\n| Date | Project | Name | Verdict | Reason |\n|---|---|---|---|---|"
TEMPLATE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "references", "preferences-template.md")
UPLOADS = "/mnt/user-data/uploads"
SESSIONS = "/sessions"  # where Claude Desktop runs its sessions
PAGE = "Naming preferences (RFN1178)"  # title of the private web page, by which a later session finds it
OLD_BLANKS = ("e61db26f49",)  # the untouched model of earlier versions
OLD_LINES = ("The reason teaches more than the name. Reactions are logged by the script; the rest changes only with the person's agreement.",)


def passing():
    """True where files vanish with the conversation."""
    return bool(os.environ.get("CLAUDE_CODE_REMOTE")) or os.path.isdir("/mnt/user-data") or os.path.expanduser("~").startswith(SESSIONS + "/")


def places():
    """[(path, lasts, writable, whose)]. The first one is the copy to edit. Never a project folder, nor the files
    of a claude.ai project: others may read them, and their content may come from someone else."""
    if os.environ.get("NAMING_PREFS"):
        return [(os.environ["NAMING_PREFS"], True, True, "NAMING_PREFS")]
    home, out = os.path.expanduser("~"), []
    config = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    out.append((os.path.join(config, APP, FILE), not passing(), True, "this session" if passing() else "Claude Code and terminal"))
    if not passing():
        for base in (os.path.join(home, "Claude"), os.path.join(home, "Documents", "Claude")):
            if os.path.isdir(base):
                out.append((os.path.join(base, APP, FILE), True, True, "Claude Desktop"))
                out.append((os.path.join(base, FILE), True, False, "left beside"))  # put there by hand: read, never written
    for m in sorted(glob.glob(os.path.join(home, "mnt", "*")) + glob.glob(os.path.join(SESSIONS, "*", "mnt", "*"))):  # folders connected to a Desktop session
        name = os.path.basename(m)  # a connected project is not a place for personal data: only Claude's own folders are
        if not os.path.isdir(m) or name in ("uploads", "outputs", "skills"):
            continue
        if name in ("Claude", ".config"):
            out.append((os.path.join(m, APP, FILE), True, True, "folder of the computer"))
            out.append((os.path.join(m, FILE), True, False, "left beside"))
        elif name == APP:
            out.append((os.path.join(m, FILE), True, True, "folder of the computer"))
        elif name == "Documents" and os.path.isdir(os.path.join(m, "Claude")):
            out.append((os.path.join(m, "Claude", APP, FILE), True, True, "folder of the computer"))
            out.append((os.path.join(m, "Claude", FILE), True, False, "left beside"))
    if os.path.isdir(UPLOADS):
        out += [(p, False, False, "file given in the conversation") for deep in ("", "*/", "*/*/", "*/*/*/") for p in glob.glob(f"{UPLOADS}/{deep}naming-preferences*.md")]
    seen = set()
    return [x for x in out if not (os.path.realpath(x[0]) in seen or seen.add(os.path.realpath(x[0])))]


def _print(s):
    return hashlib.sha1(s.encode()).hexdigest()[:10]


def _tidy(s):
    return re.sub(r"\n{3,}", "\n\n", "\n".join(l.rstrip() for l in s.replace("\r\n", "\n").split("\n"))).strip()


STYLE = """
:root{color-scheme:light dark;--bg:light-dark(#e3e8ee,#071b2f);--card:light-dark(#fafbfc,#0a2139);--ink:light-dark(#0b2239,#e9f2fb);--soft:light-dark(#4b627b,#93b4d2);--rule:light-dark(#cfdbe8,#1f3d5b);--head:light-dark(#0a3d66,#7fd4ff)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;padding:24px 16px 48px;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,"Segoe UI",sans-serif;overflow-wrap:break-word}
main{max-width:60rem;margin:0 auto;padding:24px clamp(16px,4vw,44px) 36px;background:var(--card);border:1px solid var(--rule);border-radius:10px}
h1,h2,h3{line-height:1.25;color:var(--head);text-wrap:balance}
h1{margin:0 0 12px;font-size:1.75rem}h2{margin:36px 0 10px;padding-top:18px;border-top:1px solid var(--rule);font-size:1.3rem}h3{margin:24px 0 8px;font-size:1.05rem}
p,ul{margin:0 0 12px;max-width:72ch}p{white-space:pre-line}ul{padding-left:1.25em}li{margin:0 0 6px}li::marker{color:var(--soft)}
a{color:var(--head)}
code{font:.9em ui-monospace,Menlo,Consolas,monospace;background:var(--bg);padding:1px 5px;border-radius:4px}
table{width:100%;border-collapse:collapse;margin:0 0 12px;font-size:.94rem}
th,td{padding:8px 12px 8px 0;text-align:left;vertical-align:top;border-bottom:1px solid var(--rule)}th{color:var(--soft);font-weight:600}td:first-child{font-weight:600}
span{word-break:break-all}
@media(max-width:720px){thead:not(:has(+tbody:empty)){display:none}tr,td{display:block}tr{padding:10px 0;border-bottom:1px solid var(--rule)}td{padding:2px 0;border:0}td:empty{display:none}td:not(:first-child)::before{content:attr(data-label) ": ";color:var(--soft)}}
"""


def _inline(s):
    """Bold, italics, code and links, in a text made harmless first."""
    done = []  # what is finished is set apart: no later rule reads inside it
    keep = lambda x: done.append(x) or f"\0{len(done) - 1}\0"
    s = re.sub(r"`([^`]+)`", lambda m: keep(f"<code>{html.escape(m[1])}</code>"), s.replace("\0", ""))
    s = html.escape(s)
    s = re.sub(r"\[([^\[\]]+)\]\((https?://[^\s()\0]+)\)", lambda m: keep(f'<a href="{m[2]}" rel="noopener">') + m[1] + "</a>", s)
    s = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", s, flags=re.S)
    s = re.sub(r"(?<![\w*])\*(?=\S)([^*]+?)(?<=\S)\*(?![\w*-])", r"<em>\1</em>", s)
    s = re.sub("\0(\\d+)\0", lambda m: done[int(m[1])], s)
    return re.sub(r"<[^>]*>|(?:&[^;\s]+;|[^\s<&]){25,}", lambda m: m[0] if m[0][0] == "<" else f"<span>{m[0]}</span>", s)  # an address: may break anywhere, so that no other word has to


def _cells(line):
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", re.sub(r"(?<!\\)\|$", "", line.strip().removeprefix("|")))]


def _html(text):
    """The few forms this file uses: titles, lists, tables, paragraphs. Anything else stays as it was typed."""
    L = [l.rstrip() for l in MARK.sub("\n", text).split("\n")]
    title, item, row = re.compile(r"\s*(#{1,6})\s+(.*)"), re.compile(r"\s*[-*]\s+(.*)"), lambda k: k < len(L) and L[k].lstrip().startswith("|")
    table = lambda k: row(k) and k + 1 < len(L) and re.fullmatch(r"\s*\|[\s:|-]*-[\s:|-]*", L[k + 1])
    out, i = [], 0
    while i < len(L):
        if not L[i]:
            i += 1
        elif m := title.match(L[i]):
            n = min(len(m[1]), 3)
            out.append(f"<h{n}>{_inline(m[2])}</h{n}>")
            i += 1
        elif table(i):
            head, rows, i = _cells(L[i]), [], i + 2
            labels = [html.escape(re.sub(r"\]\(\S*\)|[*`\[]", "", h)) for h in head]
            while True:
                k = i
                while k < len(L) and not L[k]:  # a row added by hand after a blank line belongs to the table
                    k += 1
                if not row(k) or k > i and table(k):
                    break
                cells = _cells(L[k])
                cells = cells[:len(head) - 1] + [" | ".join(c for c in cells[len(head) - 1:] if c)]
                rows.append("<tr>" + "".join(f'<td data-label="{label}">{_inline(c)}</td>' for label, c in zip(labels, cells)) + "</tr>")
                i = k + 1
            out.append("<table><thead><tr>" + "".join(f"<th>{_inline(h)}</th>" for h in head) + "</tr></thead><tbody>" + "".join(rows) + "</tbody></table>")
        elif item.match(L[i]):
            items = []
            while i < len(L) and L[i]:
                if m := item.match(L[i]):
                    items.append(m[1])
                elif L[i][0].isspace():  # the item goes on
                    items[-1] += " " + L[i].strip()
                else:
                    break
                i += 1
            out.append("<ul>" + "".join(f"<li>{_inline(x)}</li>" for x in items) + "</ul>")
        else:
            words = [L[i].strip()]
            i += 1
            while i < len(L) and L[i] and not (title.match(L[i]) or item.match(L[i]) or table(i)):
                words.append(L[i].strip())
                i += 1
            out.append(f"<p>{_inline(chr(10).join(words))}</p>")
    return "\n".join(out)


def page(text):
    """The preferences as a web page, for the person alone: laid out for them, and hidden in it the file word for word,
    which a session that has no access to their computer reads there."""
    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>{PAGE}</title>
<meta name="claude:search" content="Tastes in names, read by the naming skill at the start of a search. Text only. Also: naming preferences, naming rules.">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>{STYLE}</style>
</head>
<body><main>
{_html(text)}
</main>
<div hidden><pre id="preferences">{html.escape(text)}</pre></div></body>
</html>
"""


def parse(raw, when):
    """{'text', 'rows', 'old': {'text': [...], 'rows': [...]}, 'date': {...}}"""
    if m := re.search(r'<pre id="preferences">(.*?)</pre>', raw, re.S):  # the web page above
        raw = html.unescape(m[1])
    raw = re.sub(r"\A\s*---\n.*?\n---\n", "", raw.replace("\r\n", "\n"), flags=re.S)  # header added by some memories
    m = MARK.search(raw)
    raw = MARK.sub("\n", raw)
    text, rows, inside = [], [], False
    for l in raw.split("\n"):
        if l.startswith("#"):
            inside = l.strip().lower() == "## reactions"
        if not inside:
            text.append(l)
        elif re.match(r"\|\s*Date\s*\|\s*Project\b|\|[\s:|-]+$", l.strip()) or l.strip().lower() == "## reactions":
            continue
        elif l.count("|") >= 3:
            rows.append(l.strip() if l.strip().startswith("|") else "| " + l.strip())
        else:  # a remark written there by hand is kept with the rules
            text.append(l)
    c = {"text": _tidy("\n".join(text)), "rows": rows, "old": {}, "date": {}}
    try:
        stamp = time.mktime(time.strptime(m[1], "%Y-%m-%dT%H:%M:%S")) if m else 0
    except (ValueError, OverflowError):
        stamp = 0
    for k, kept, now in (("text", m and m[2], _print(c["text"])), ("rows", m and m[3], _print("\n".join(rows)))):
        line = [x for x in (kept or "").split(",") if x]
        edited = not line or line[0] != now
        c["old"][k] = [now] + line if edited else line
        c["date"][k] = when if edited else stamp
    return c


def _latest(copies, k):
    """Copies that no other one descends from, newest first."""
    heads = []
    for c in sorted(copies, key=lambda c: -c["date"][k]):
        me = c["old"][k][0]
        if any(h["old"][k][0] == me for h in heads):
            continue
        if not any(me in o["old"][k][1:] for o in copies if o["old"][k][0] != me):
            heads.append(c)
    return heads or [max(copies, key=lambda c: c["date"][k])]


def merge(copies):
    """(merged copy, texts set aside)."""
    blank = blanks()
    full = [c for c in copies if c["text"]] or copies  # an emptied file is an accident, not a rule
    real = [c for c in full if len(c["old"]["text"]) > 1 or c["old"]["text"][0] not in blank] or full  # the untouched model either; going back to it counts
    texts, rows = _latest(real, "text"), _latest(copies, "rows")
    out = {"text": texts[0]["text"], "rows": list(dict.fromkeys(r for c in reversed(rows) for r in c["rows"])), "old": {}}
    if len(rows) > 1:
        out["rows"].sort(key=lambda r: r.split("|")[1].strip())
    for k, now, heads in (("text", _print(out["text"]), texts), ("rows", _print("\n".join(out["rows"])), rows)):
        before = [x for c in heads for x in c["old"][k]] + [x for c in copies for x in c["old"][k]]
        out["old"][k] = list(dict.fromkeys([now] + before))[:40]
    return out, [c["text"] for c in texts[1:]]


def render(c):
    now = time.strftime("%Y-%m-%dT%H:%M:%S")
    return (f"{c['text']}\n\n{HEAD}\n" + "".join(r + "\n" for r in c["rows"])
            + f"\n<!-- {APP}:sync {now} text={','.join(c['old']['text'])} rows={','.join(c['old']['rows'])} -->\n")


def _template():
    with open(TEMPLATE, encoding="utf-8") as f:
        return parse(f.read(), 0)


def blanks():
    return {_print(_template()["text"]), *OLD_BLANKS}


def tastes(text):
    """What the person wrote of their tastes: neither the model's own sentences, nor the settings."""
    model, out, on = {l.strip() for l in _template()["text"].split("\n")} | set(OLD_LINES), [], True
    for l in text.split("\n"):
        if l.startswith("#"):
            on = l.strip().lower() != "## settings"
        if on:
            out.append(l)
    return _tidy("\n".join(out)) if any(l.strip() and l.strip() not in model and not l.startswith("#") for l in out) else ""


def setting(label):
    """What follows 'label:' in the settings of the copy to edit; an empty text when it is not there."""
    for path, *_ in places():
        try:
            with open(path, encoding="utf-8-sig", errors="replace") as f:
                text = f.read()
        except OSError:
            continue
        if m := re.search(rf"^[ \t]*[-*]?[ \t*_]*{label}\b[^:\n]*:[ \t*_]*(.*)$", text, re.I | re.M):
            return m[m.lastindex].strip()
    return ""


def sync(rows=(), extra=None):
    """Find, merge, add the adopted name if any, write back. Returns what was done; 'known': were tastes written there?"""
    def work(_):
        P, copies, read, failed, shut = places(), [], [], [], set()
        for path in ([extra] if extra else []) + [p[0] for p in P]:
            try:
                with open(path, "rb") as f:
                    raw = f.read()
                try:
                    raw = raw.decode("utf-8-sig")
                except UnicodeDecodeError:
                    raw = raw.decode("cp1252", "replace")
                copies.append(parse(raw, os.path.getmtime(path)))
                read.append(path)
            except FileNotFoundError:
                if path == extra:
                    raise
            except OSError as e:
                shut.add(path)  # what cannot be read is not overwritten
                failed.append(f"{path}: {e.strerror}")
        out = {"copies": read, "failed": failed, "written": [], "lasting": [], "aside": [], "text": "", "known": False, "tastes": ""}
        if not copies and not rows:
            return out
        c, apart = merge(copies or [_template()])
        out["tastes"] = "\n".join([t for t in [tastes(c["text"])] if t] + c["rows"][-40:]) if copies else ""
        out["known"] = bool(out["tastes"])
        if rows:
            c["rows"] += rows
            c["old"]["rows"] = [_print("\n".join(c["rows"]))] + c["old"]["rows"]
        s = out["text"] = render(c)
        for path, lasts, writable, _who in P:
            if not writable or path in shut:
                continue
            try:
                with open(path, encoding="utf-8") as f:
                    there = f.read()
                prints = lambda t: (MARK.sub("", t).strip(), (MARK.search(t) or [0, 0, 0, 0])[2], (MARK.search(t) or [0, 0, 0, 0])[3])
                same = prints(there) == prints(s)
            except (OSError, UnicodeDecodeError):
                same = False
            try:
                if not same or rows:
                    net.write_file(path, s)
                out["written"].append(path)
                if lasts:
                    out["lasting"].append(path)
            except OSError as e:
                failed.append(f"{path}: {e.strerror}")
        for i, t in enumerate(apart):
            if out["written"]:
                aside = os.path.join(os.path.dirname(out["written"][0]), f"set-aside-{datetime.datetime.now():%Y%m%d-%H%M%S}-{i + 1}.md")
                net.write_file(aside, t + "\n")
                out["aside"].append(aside)
        return out
    return net.shared_state("prefs.lock", work)


def say(r):
    """What the assistant must know, and do where the script cannot reach."""
    if r["copies"]:
        print("Found and merged: " + "; ".join(r["copies"]))
    if r["lasting"]:
        print("Up to date in: " + "; ".join(r["lasting"]))
    for x in r["failed"]:
        print("! not reachable: " + x)
    for x in r["aside"]:
        print(f"! Two versions of the rules had grown apart: the newest is kept, the other is in {x}. Show the difference and let the person choose.")
    if r["lasting"]:
        return
    if not r["text"] and not passing():
        return print("No preferences on this computer. Before calling it a first use, look for an earlier copy, without asking the person where it is: "
                     f"among their published web pages (artifacts), the one titled \"{PAGE}\"; then in the assistant's own memory, if it has one.\n"
                     "Found: save it as a file (the index.html of the page, without copying it by hand), then 'prefs --import FILE', which keeps it here.\n"
                     "Nothing found, or no way to list those pages: say so with 'prefs --none \"where it was looked for\"' once the search is started.\n"
                     f"Once they agree to what is to be written: {places()[0][0]}, on the model of references/preferences-template.md.")
    desk = f"~/Claude/{APP}/{FILE} (or ~/Documents/Claude/{APP}/{FILE})"
    if not r["text"]:
        print(f"""No preferences here, and files of this session do not outlive it. Look for an earlier copy, without asking the person where it is:
1. among their published web pages (artifacts), the one titled "{PAGE}": save its index.html as a file, without copying it by hand;
2. in the assistant's own memory, if it has one: anything filed about naming or taste in names;
3. on the person's computer, if it is connected, or if its folder can be asked for: {desk}, ~/.config/{APP}/{FILE}.
Write what is found to a file, then 'prefs --import FILE'. Nothing found: this is a first use, say so with 'prefs --none "where it was looked for"' once the search is started.""")
    else:
        print(f"""Files of this session do not outlive it. When it has changed, keep the text printed by 'prefs' (last line included, it lets copies merge):
1. as a web page of theirs, private: 'prefs --page OUT.html', published as "{PAGE}" (the same address each time). Every later session finds it by its title;
2. in the assistant's own memory, if it has one and the person accepts it;
3. on the person's computer, if one of its folders is connected: {desk}. Claude Code finds it there by itself.
None of them is possible: give the file to the person.""")
