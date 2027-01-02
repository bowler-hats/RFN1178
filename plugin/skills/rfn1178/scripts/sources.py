"""Where a name may already live. Each source is tested against a known name and an invented one before being believed."""
import concurrent.futures as cf, re, threading, time
from collections import namedtuple
import marks, net
from domains import TAKEN, USED, CLOSE, FREE, UNKNOWN, WITNESS
from net import q
from wording import flat, slug

WEIGHT = {TAKEN: 4, USED: 3, CLOSE: 2, UNKNOWN: 1, FREE: 0}
MINE = set()  # the person's own accounts: their repositories do not count against them
Source = namedtuple("Source", "channel check known any_alphabet test account readers", defaults=("", None, {}))
# test: name of its self-test, when not its own. account: a reader that comes with the person's account; what it finds counts, its silence never does, so it needs no self-test and changes nothing else
# readers: the self-tests of a source that several readers answer, one each, or the first to know the name would vouch for the others


def mine(x):
    return "/" in str(x) and str(x).split("/")[0].lower() in MINE


def sort_out(n, names, exact=USED):
    names = [str(x) for x in names if x and not mine(x)]
    same = [x for x in names if flat(x.split("/")[-1].split(" (")[0]) == flat(n)]
    around = [x for x in names if flat(n) in flat(x) and x not in same]
    if same:
        return exact, ", ".join(dict.fromkeys(same[:4]))
    return (CLOSE, ", ".join(dict.fromkeys(around[:4]))) if around else (FREE, "")


def page(url, missing=(404,), see=None):
    """An address that answers yes or no for an exact name."""
    def f(n):
        s, _ = net.fetch(url.format(n=q(n)))
        return (TAKEN, (see or "").format(n=q(n))) if s == 200 else (FREE, "") if s in missing else (UNKNOWN, f"status {s}")
    return f


def by_hand(url, hyphens=True):
    """A site whose rules leave out such a reading, or that answers the same to any name: the person gets the address, and nothing is asked.
    hyphens: False where the names of the site admit none."""
    return lambda n: (UNKNOWN, "to look at by hand: " + url.format(n=q(n if hyphens else flat(n))))


def search(url, pick, exact=USED):
    """A search. An exact hit is "used" where names belong to an owner, "taken" where the name itself is unique."""
    def f(n):
        s, j = net.fetch_json(url.format(n=q(n)))
        if s != 200 or j is None:
            return UNKNOWN, f"status {s}"
        try:
            return sort_out(n, pick(j), exact)
        except (KeyError, TypeError, AttributeError):
            return UNKNOWN, "unexpected answer"
    return f


def catalogue(file, url, pattern):
    """A catalogue downloaded whole, then searched locally."""
    def f(n):
        b = net.cached(file, url)
        names = re.findall(pattern, b.decode("utf-8", "ignore")) if b else []
        return sort_out(n, names) if len(names) > 20 else (UNKNOWN, "catalogue unreachable")
    return f


FOLLOWED = 10  # stars: a repository nobody follows blocks nothing
_repos = {}  # answers fetched for several names at once


def _read_repos(names, followed=False):
    """One search for up to five names, most followed first. {name: (state, detail)} for those it settles.
    followed: leave out the repositories nobody follows, which fill the answers and block nothing."""
    url = ("https://api.github.com/search/repositories?q=" + "+OR+".join(f"{q(n)}+in:name" for n in names)
           + "+is:public" + (f"+stars:%3E%3D{FOLLOWED}" if followed else "") + "&sort=stars&order=desc&per_page=100")
    s, j = net.fetch_json(url)
    if s != 200 or not j or "items" not in j:
        return {n: (UNKNOWN, f"status {s}") for n in names}
    items, total = j["items"], j.get("total_count")
    if not isinstance(items, list) or type(total) is not int:
        return {n: (UNKNOWN, "unexpected answer") for n in names}
    partial = j.get("incomplete_results") or total and not items  # GitHub ran out of time, or counts repositories it does not list
    if followed and 100 < total <= 300:  # the next pages cost less than asking again with fewer names
        for page in range(2, -(-total // 100) + 1):
            items += (net.fetch_json(f"{url}&page={page}")[1] or {}).get("items") or []
    all_seen = total <= len(items)
    if items and not all_seen and items[-1]["stargazers_count"] >= FOLLOWED and len(names) > 1:
        return {}  # followed repositories may be hidden further down: ask again with fewer names
    out = {}
    for n in names:
        around = [r for r in items if flat(n) in flat(r["name"]) and not r.get("private")]
        same = [r for r in around if flat(r["name"]) == flat(n) and not mine(r["full_name"])]
        count = total if len(names) == 1 else len(around) if all_seen else None
        tail = "" if count is None else f", {count} contain it{' among the followed ones' if followed else ''}" + ("" if all_seen else f" (the {len(items)} most followed were read)")
        if not same and partial:
            out[n] = UNKNOWN, "GitHub gave an incomplete answer"
            continue
        if not same and not all_seen and len(names) == 1:
            own = " but yours" if any(flat(r["name"]) == flat(n) for r in around) else ""
            out[n] = CLOSE, f"{total}{' followed' if followed else ''} repositories contain it; none of that name{own} among the {len(items)} most followed, the others were not read"
            continue
        if not same and followed:  # the small ones were not asked for: "free" would say too much
            out[n] = CLOSE, (f"{len(around)} followed repositories contain it" if around else "no followed repository of that name") + "; smaller ones not looked for"
            continue
        if not same:
            out[n] = (CLOSE, f"{count} repositories contain it") if around else (FREE, "")
            continue
        top = ", ".join(f"{r['full_name']} ({r['stargazers_count']} stars)" for r in same[:3])
        known = same[0]["stargazers_count"] >= FOLLOWED
        out[n] = (USED if known else CLOSE), f"{len(same)} of the same name{'' if known else ', none followed'}{tail}; {top}"
    return out


def ahead(names):
    """Ask GitHub about many names five at a time, followed repositories only: its searches are the scarcest."""
    def read(batch):
        try:
            got = _read_repos(batch, True)
        except (KeyError, TypeError, AttributeError, ValueError):  # not the answer expected: each name is asked again alone, where it reads "?"
            return
        _repos.update({n: v for n, v in got.items() if v[0] != UNKNOWN})
        if not got:
            read(batch[:len(batch) // 2])
            read(batch[len(batch) // 2:])
    todo = [n for n in names if n.isascii() and n not in _repos]
    with cf.ThreadPoolExecutor(3) as ex:
        list(ex.map(read, [todo[i:i + 5] for i in range(0, len(todo), 5)]))


def github_repos(n):
    return _repos.get(n) or _read_repos([n])[n]


def npm(n):
    s, _ = net.fetch(f"https://registry.npmjs.org/{q(n)}")
    if s not in (200, 404):
        return UNKNOWN, f"status {s}"
    _, j = net.fetch_json(f"https://registry.npmjs.org/-/v1/search?text={q(n)}&size=20")
    hits = [o["package"]["name"] + (f": {net.clean(o['package'].get('description'), 80)}" if flat(o["package"]["name"]) == flat(n) else "")
            for o in (j or {}).get("objects", []) if flat(n) in flat(o["package"]["name"])]
    return (TAKEN if s == 200 else CLOSE if hits else FREE), ", ".join(hits[:4])


def pypi(n):
    s, j = net.fetch_json(f"https://pypi.org/pypi/{q(n)}/json")
    if s == 404:
        return FREE, ""
    return (TAKEN, f"https://pypi.org/project/{n} {net.clean(j['info'].get('summary'), 100)}") if s == 200 and j else (UNKNOWN, f"status {s}")


def crates(n):
    p = {1: "1/", 2: "2/", 3: f"3/{n[0]}/"}.get(len(n), f"{n[:2]}/{n[2:4]}/")
    return page("https://index.crates.io/" + p + "{n}", see="https://crates.io/crates/{n}")(n)


def _companies(n, rows, more=False):
    """rows: (name, town, activity, still active). more: the site holds others that it did not send."""
    say = lambda r: f"{r[0]} ({r[1] or '?'}, activity {r[2] or '?'}{'' if r[3] else ', ceased'})"
    rows = sorted((r for r in rows if flat(n) in flat(r[0])), key=lambda r: not r[3])
    same = [r for r in rows if flat(r[0]) == flat(n)]
    plus = "+" if more else ""
    if same:
        return USED, f"{len(same)}{plus} of the same name: " + "; ".join(map(say, same[:3]))
    if rows:
        return CLOSE, f"{len(rows)}{plus} containing it: " + "; ".join(map(say, rows[:3]))
    return (UNKNOWN, "too many answers to read them all") if more else (FREE, "")


def companies_state(n):
    """The search of companies run by the French State, on INSEE's Sirene register. Identical names come first (seen on 2026-12-23, not documented), but people of that name are among them."""
    s, j = net.fetch_json(f"https://recherche-entreprises.api.gouv.fr/search?q={q(n)}&per_page=25&minimal=true&include=siege")
    if s != 200 or not j or "results" not in j:
        return UNKNOWN, f"status {s}"
    rows = [(r["nom_raison_sociale"], (r.get("siege") or {}).get("libelle_commune"), r["activite_principale"], r["etat_administratif"] == "A")
            for r in j["results"] if r["nom_raison_sociale"]]  # the others are people, found by their own name
    return _companies(n, rows, j["total_results"] > len(j["results"]))


def companies_copy(n):
    """The weekly public copy of the same register on Opendatasoft, head offices only: 10,000 questions a day for all its readers together."""
    where = q(f'denominationunitelegale like "{n}" and etablissementsiege="oui"')
    s, j = net.fetch_json("https://data.opendatasoft.com/api/explore/v2.1/catalog/datasets/economicref-france-sirene-v3@public/records"
                          "?limit=50&select=denominationunitelegale,etatadministratifunitelegale,activiteprincipaleunitelegale,"
                          f"libellecommuneetablissement&where={where}")
    if s != 200 or not j or "results" not in j:
        return UNKNOWN, f"status {s}"
    rows = [(x["denominationunitelegale"], x["libellecommuneetablissement"], x["activiteprincipaleunitelegale"], x["etatadministratifunitelegale"] == "Active") for x in j["results"]]
    return _companies(n, rows, j["total_count"] > len(rows))


def trademarks_fr(classes):
    """French marks in force, compared in writing and by ear, from INPI's public data."""
    def f(n):
        r = net.mcp("https://pareil-au-meme.fr/mcp", "search_trademarks", {"nom": n, **({"classes": classes} if classes else {})})
        try:
            level, date = {x["level"]: x for x in r["levels"]}, r["dataDates"]["inpiUpdatedOn"]
        except (KeyError, TypeError):
            return UNKNOWN, "no answer"

        # this site calls "identical" any mark one word of which is the name, and hears "balai" in "Balt"; it gives the marks, and the measure of every other register decides
        rows, whole = [], True
        for k in ("identique", "sonnePareil", "contient", "ressemble"):
            found = level.get(k) or {}
            listed = sorted(found.get("trademarks") or [], key=lambda t: not t.get("sameClass"))
            rows += [(t["name"], t["classes"], True) for t in listed]
            if k in ("identique", "sonnePareil"):  # an identical one may hide among those left out
                whole &= (found.get("inYourClasses" if classes else "total") or 0) <= sum(bool(t.get("sameClass")) or not classes for t in listed)
        state, detail = marks.weigh(n, rows, classes, whole)
        return state, "; ".join(x for x in (detail, f"INPI data of {date}, French marks only") if x)
    return f


def first(*readers):
    """The next reader is asked only when the one before has no answer."""
    def f(n):
        for read in readers:
            try:
                out = read(n)
            except net.OutOfTime:
                raise
            except Exception as e:  # an answer of another shape than expected
                out = UNKNOWN, type(e).__name__
            if out[0] != UNKNOWN:
                break
        return out
    return f


QUICK_US = "trademarks-us, quick"
LIST_FR = "trademarks-fr, list"
MARKMESH = {k: k + ", MarkMesh" for k in ("trademarks-fr", "trademarks-us")}  # self-test of this reader, where it is not alone


def tested(readers):
    """Each reader behind its own self-test: the one that fails it is silent, the others still answer."""
    return [lambda n, k=k, src=src: src.check(n) if believed(k, src) else (UNKNOWN, "source failed its self-test") for k, src in readers.items()]


def worst(*readers, tell=False):
    """Readers are asked until one says the worst, and the weightiest answer is kept: each lists only the nearest marks, not the same ones ("Siclo" may be missing from one of them for "Cyclo").
    Silence erases nothing, and two answers of the same weight are both told, marks in the classes asked for first.
    tell: a "free" says when one of them could not tell."""
    def f(n):
        said = []
        for read in readers:
            said.append(first(read)(n))
            if said[-1][0] == TAKEN:  # nothing weighs more, and the next reader may be slow
                return said[-1]
        state = max([s for s, _ in said if s != UNKNOWN] or [UNKNOWN], key=WEIGHT.get)
        told = sorted(dict.fromkeys(d for s, d in said if s == state and d and d != "not applicable"), key=lambda d: "in your classes" not in d)[:1 if state == FREE else None]
        if tell and state == FREE and UNKNOWN in [s for s, _ in said]:
            told = ["; ".join([marks.MISSING, *told])]
        return state, " / ".join(net.clean(d, (net.DETAIL - 30) // len(told)) for d in told)  # an even share each, or the last one is cut off; the rest is for the spelling asked
    return f


def all_sources(classes=(), offices=(), quick=False, professional=True):
    """offices: trade mark registers of the markets aimed at (EU, US, CA, WO for international marks, and some thirty others).
    quick: a register that several readers know is asked of the one that answers in a second.
    professional: False leaves MarkMesh alone, whose terms admit no other use; the registers that it alone reads then answer "?". True leaves DefiLlama alone, for the opposite reason."""
    S = {}

    def add(name, channel, check, known, any_alphabet=False, test="", account=None, readers={}):
        S[name] = Source(channel, check, known, any_alphabet, test, account, readers)

    def each(known, checks):
        return {k: Source("", first(check), known, True) for k, check in checks.items()}
    add("github-repos", "github", github_repos, "immich", True)
    add("github-accounts", "github", search("https://api.github.com/search/users?q={n}+in:login&per_page=50", lambda j: [r["login"] for r in j["items"]], TAKEN), "mozilla")
    add("gitlab", "git-hosts", search("https://gitlab.com/api/v4/users?username={n}", lambda j: [r["username"] for r in j], TAKEN), "gitlab-bot")
    add("codeberg", "git-hosts", page("https://codeberg.org/api/v1/users/{n}", see="https://codeberg.org/{n}"), "forgejo")
    add("npm", "npm", npm, "express")
    add("npm-organisation", "npm", page("https://registry.npmjs.org/-/org/{n}/package", see="https://www.npmjs.com/org/{n}"), "babel")
    add("pypi", "pypi", pypi, "requests")
    add("crates", "crates", crates, "serde")
    add("rubygems", "rubygems", page("https://rubygems.org/api/v1/gems/{n}.json", see="https://rubygems.org/gems/{n}"), "rails")
    add("homebrew", "os-packages", page("https://formulae.brew.sh/api/formula/{n}.json", see="https://formulae.brew.sh/formula/{n}"), "wget")
    add("homebrew-cask", "os-packages", page("https://formulae.brew.sh/api/cask/{n}.json", see="https://formulae.brew.sh/cask/{n}"), "firefox")
    add("aur", "os-packages", search("https://aur.archlinux.org/rpc/v5/search/{n}?by=name", lambda j: [r["Name"] for r in j["results"]], TAKEN), "yay")
    add("debian", "os-packages", search("https://sources.debian.org/api/search/{n}/",
        lambda j: [(j["results"].get("exact") or {}).get("name")] + [r["name"] for r in j["results"]["other"]], TAKEN), "curl")
    add("dockerhub-account", "docker", page("https://hub.docker.com/v2/users/{n}/", see="https://hub.docker.com/u/{n}"), "linuxserver")
    add("dockerhub-images", "docker", search("https://hub.docker.com/v2/search/repositories/?query={n}&page_size=50", lambda j: [r["repo_name"] for r in j["results"]]), "nginx")
    add("artifacthub", "docker", search("https://artifacthub.io/api/v1/packages/search?ts_query_web={n}&limit=50", lambda j: [r["name"] for r in j["packages"]]), "immich")
    add("awesome-selfhosted", "homelab", catalogue("awesome.md", "https://raw.githubusercontent.com/awesome-selfhosted/awesome-selfhosted/master/README.md", r"(?m)^- \[([^\]]+)\]\("), "immich")
    add("selfh.st", "homelab", catalogue("selfhst.json", "https://raw.githubusercontent.com/selfhst/icons/main/index.json", r'"Name":\s*"([^"]+)"'), "immich")
    add("unraid", "homelab", catalogue("unraid.json", "https://raw.githubusercontent.com/Squidly271/AppFeed/master/applicationFeed.json", r'"Name":\s*"([^"]+)"'), "immich")
    add("home-assistant", "homelab", catalogue("hacs.json", "https://data-v2.hacs.xyz/integration/repositories.json", r'"([\w.-]+/[\w.-]+)"'), "hacs")
    add("linuxserver", "homelab", catalogue("lsio.json", "https://api.linuxserver.io/api/v1/images", r'"name":\s*"([^"]+)"'), "plex")
    add("umbrel", "homelab", page("https://apps.umbrel.com/app/{n}", see="https://apps.umbrel.com/app/{n}"), "immich")
    add("proxmox-scripts", "homelab", page("https://community-scripts.org/scripts/{n}", see="https://community-scripts.org/scripts/{n}"), "immich")
    add("mcp-registry", "mcp", search("https://registry.modelcontextprotocol.io/v0/servers?search={n}&limit=50", lambda j: [s.get("server", s)["name"] for s in j["servers"]]), "filesystem")
    add("huggingface-organisation", "huggingface", page("https://huggingface.co/api/organizations/{n}/overview", see="https://huggingface.co/{n}"), "openai")
    add("huggingface-account", "huggingface", page("https://huggingface.co/api/users/{n}/overview", see="https://huggingface.co/{n}"), "julien-c")
    for kind in ("models", "datasets", "spaces"):
        add("huggingface-" + kind, "huggingface", search("https://huggingface.co/api/" + kind + "?search={n}&limit=50", lambda j: [r["id"] for r in j]), "whisper")
    add("vscode", "app-stores", by_hand("https://marketplace.visualstudio.com/publishers/{n}"), None)
    add("firefox", "app-stores", search("https://addons.mozilla.org/api/v5/addons/search/?q={n}",
        lambda j: [next((v for v in r["name"].values() if v), "") if isinstance(r["name"], dict) else r["name"] for r in j["results"]]), "bitwarden")
    add("app-store", "app-stores", search("https://itunes.apple.com/search?term={n}&entity=software&limit=50",
        lambda j: [re.split(r"\s*[-:–|]\s", r["trackName"])[0] for r in j["results"]]), "signal")
    add("x", "social", by_hand("https://x.com/{n}", hyphens=False), None)
    add("bluesky", "social", page("https://public.api.bsky.app/xrpc/com.atproto.identity.resolveHandle?handle={n}.bsky.social", missing=(400,), see="https://bsky.app/profile/{n}.bsky.social"), "jay")
    add("mastodon.social", "social", page("https://mastodon.social/api/v1/accounts/lookup?acct={n}", see="https://mastodon.social/@{n}"), "mastodon")
    add("youtube", "social", by_hand("https://www.youtube.com/@{n}"), None)
    add("discord", "social", page("https://discord.com/api/v10/invites/{n}", see="https://discord.gg/{n}"), "midjourney")
    add("telegram", "social", by_hand("https://t.me/{n}", hyphens=False), None)
    add("defillama", "web3", by_hand("https://defillama.com/protocol/{n}") if professional else page("https://api.llama.fi/protocol/{n}", missing=(400, 404), see="https://defillama.com/protocol/{n}"), None if professional else "aave")  # its terms: personal, non-commercial use
    add("coingecko", "web3", search("https://api.coingecko.com/api/v3/search?query={n}", lambda j: [c["name"] for c in j["coins"]] + [c["symbol"] for c in j["coins"]]), "bitcoin")
    add("hacker-news", "always", search("https://hn.algolia.com/api/v1/search?query={n}&tags=story&hitsPerPage=50",
        lambda j: [re.split(r"\s*[-:–,(]\s*", re.sub(r"(?i)^show hn:\s*", "", h.get("title") or ""))[0] for h in j["hits"]]), "excalidraw", True)
    add("word-en", "always", page("https://en.wiktionary.org/wiki/{n}", see="https://en.wiktionary.org/wiki/{n}"), "cat", True)
    add("word-fr", "always", page("https://fr.wiktionary.org/wiki/{n}", see="https://fr.wiktionary.org/wiki/{n}"), "chat", True)
    readers = each("carrefour", {"companies-fr, State": companies_state, "companies-fr, copy": companies_copy})
    add("companies-fr", "legal-fr", first(*tested(readers)), "carrefour", True, readers=readers)
    listed, nice = trademarks_fr(list(classes)), list(classes)

    def account(office):
        """INPI looks for the word and not for its sound: its "free" proves nothing."""
        def f(n):
            try:
                state, detail = marks.reserve(office, marks.inpi(n, office, nice))
            except net.OutOfTime:  # its queue is not the queue of the others
                return UNKNOWN, "INPI not reached in this run"
            return (UNKNOWN, "sound not looked for at INPI; " + detail) if state == FREE else (state, detail)
        return f if marks.has_inpi() and not quick else None
    readers = each("carrefour", {LIST_FR: listed, **({MARKMESH["trademarks-fr"]: marks.register("FR", nice)} if professional else {})})
    french = tested(readers) + ([] if professional or quick else [marks.reserved])  # in the quick check, it would hide a passing silence of the list
    add("trademarks-fr", "legal-fr", (first(*french) if quick else worst(*french, tell=True)), "carrefour", True, account=account("FR"), readers=readers)
    for o in offices:
        if quick and o == "US":
            add("trademarks-us", "legal", lambda n: marks.markbase(n, "US", nice), "swatch", True, test=QUICK_US)  # this reader alone is asked, and tested
        elif o == "US":
            readers = each("swatch", {**({MARKMESH["trademarks-us"]: lambda n: marks.markmesh(n, "US", nice)} if professional else {}), QUICK_US: lambda n: marks.markbase(n, "US", nice)})
            add("trademarks-us", "legal", marks.register("US", nice, ([] if professional else [marks.reserved]) + tested(readers)), "swatch", True, readers=readers)
        elif o != "FR":  # French marks have readers of their own
            add("trademarks-" + o.lower(), "legal", marks.register(o, nice, None if professional else [marks.reserved]), "swatch" if professional else None, True, account=account(o) if o in ("EU", "WO") else None)
    add("companies-world", "legal", search("https://api.gleif.org/api/v1/lei-records?page[size]=25&filter[entity.legalName]={n}",
        lambda j: [f"{r['attributes']['entity']['legalName']['name']} ({r['attributes']['entity']['legalAddress']['country']})" for r in j["data"]]), "siemens", True)
    return S


def address(key, name, state, detail):
    """Where a person can look at what was found, or "". The address given by the source first."""
    if m := re.search(r"https?://[^\s\]]+", detail or ""):
        return m[0]
    m = re.match(r"\[([^\]]+)\] ", detail or "")
    n, repo = q(m[1] if m else slug(name)), re.search(r"[\w.-]+/[\w.-]+", re.sub(r"^\[[^\]]+\] ", "", detail or ""))
    if key.startswith("huggingface-") and repo:
        return "https://huggingface.co/" + {"huggingface-datasets": "datasets/", "huggingface-spaces": "spaces/"}.get(key, "") + repo[0]
    if key == "github-repos":
        return "https://github.com/" + repo[0] if repo else f"https://github.com/search?type=repositories&q={n}+in:name"
    if key == "dockerhub-images" and repo:
        return "https://hub.docker.com/r/" + repo[0]
    known = {"github-accounts": "https://github.com/{n}", "gitlab": "https://gitlab.com/{n}", "npm": "https://www.npmjs.com/package/{n}", "pypi": "https://pypi.org/project/{n}",
             "aur": "https://aur.archlinux.org/packages/{n}", "debian": "https://packages.debian.org/search?keywords={n}", "artifacthub": "https://artifacthub.io/packages/search?ts_query_web={n}",
             "firefox": "https://addons.mozilla.org/firefox/search/?q={n}", "coingecko": "https://www.coingecko.com/en/search?query={n}"}
    return known[key].format(n=n) if key in known else f"https://{key}" if re.fullmatch(r"[\w-]+(\.[\w-]+)+", key) else ""


_testing, _guard = {}, threading.Lock()


def believed(name, src):
    """Self-test, kept for a day. A source that cannot tell a known name from an invented one is not believed.
    Names checked at the same time wait for one test instead of each making their own."""
    with _guard:
        lock = _testing.setdefault(name, threading.Lock())
    with lock:
        return _believed(name, src)


def _believed(name, src):
    kept = net.shared_state("selftest.json", lambda d: d.get(name))
    if kept and kept[1] > time.time():
        return kept[0]
    (known, _), (invented, said) = src.check(src.known), src.check(WITNESS)
    nothing = invented == FREE or marks.TOO_OLD in said  # an old copy was read, and does not hold the invented name: it works, and says by itself that it proves no name free
    ok = known in (TAKEN, USED, CLOSE) and nothing
    silent = known == UNKNOWN or invented == UNKNOWN and not nothing  # it did not answer, which proves nothing: the next run may ask it again
    net.shared_state("selftest.json", lambda d: d.__setitem__(name, [ok, time.time() + (86400 if ok else 60 if silent else 900)]))
    return ok


def spellings(n):
    """The name as typed and without hyphens: 'my-tool' and 'mytool' are two packages."""
    return list(dict.fromkeys((n, flat(n))))


def ask(name, src, n):
    """Check every spelling of the name; keep the worst."""
    try:
        if not n.isascii() and not src.any_alphabet:
            return UNKNOWN, "needs a romanised form"
        def sure(x):
            if src.known and not src.readers and not believed(src.test or name, src):  # nothing to test where nothing is asked
                return UNKNOWN, "source failed its self-test"
            return src.check(x)
        def account(x):
            silent.append(x)  # until it answers: an error counts as silence
            out = src.account(x)
            if out[0] != UNKNOWN or not out[1].startswith("INPI"):
                silent.remove(x)
            return out
        silent, check = [], worst(sure, account) if src.account else sure  # the account last: the time it takes is not taken from the others
        seen = [(check(x), x) for x in spellings(n)]
        (state, detail), which = max(seen, key=lambda v: (WEIGHT[v[0][0]], marks.MISSING in v[0][1]))  # of two "free", the one that lacks a reader
        said = (f"[{which}] " if len(seen) > 1 and state != FREE else "") + detail
        return state, "; ".join(x for x in (net.clean(said, net.DETAIL - 30), "INPI gave no answer") if x) if silent else net.clean(said, net.DETAIL)
    except net.OutOfTime:
        raise
    except Exception as e:  # a broken source must neither stop the run nor pass for "free"
        return UNKNOWN, type(e).__name__
