"""Domains: DNS first, then a registrar for many at once or the registry of the extension. 'free' only when one of the last two says so."""
import concurrent.futures as cf, json, os, sys, threading, time, urllib.parse
import net

TAKEN, USED, CLOSE, FREE, UNKNOWN = "taken", "used", "close", "free", "?"
# Registries that answer but are missing from IANA's list (checked 2026-12-18).
UNLISTED = {t: "https://rdap.identitydigital.services/rdap/" for t in ("io", "sh", "ac", "me")}
UNLISTED.update(ch="https://rdap.nic.ch/", li="https://rdap.nic.li/", de="https://rdap.denic.de/")
SLOW = "identitydigital"  # hundreds of extensions (.io, .sh, .tools…), and addresses paused for hours: asked last
DEAR = 200  # dollars for the first year: beyond, a name on sale is not "free"
SHOP = "https://mcp.godaddy.com"  # official public service of a registrar, no account, 50 domains a call
MUTE, DARK = "the registrar did not answer, and no registry confirms", "no DNS resolver answered, and nothing else confirms"
REFUSED = "refused by a registrar"  # the quick check stops there; the full one asks the registry too
RESOLVERS = "https://dns.google/resolve,https://cloudflare-dns.com/dns-query"  # asked in this order, unless NAMING_RESOLVERS names others
WITNESS = "zqxvkormel"  # an invented name: whoever calls it taken, or not for sale, is not to be believed


def registries():
    """(map, whether IANA's list was readable)."""
    body, m = net.cached("iana-rdap.json", "https://data.iana.org/rdap/dns.json"), dict(UNLISTED)
    if body:
        for tlds, urls in json.loads(body).get("services", []):
            m.update({t: urls[0] if urls[0].endswith("/") else urls[0] + "/" for t in tlds})
    return m, bool(body)


def real_tlds():
    """Extensions of the official root. Some shops also sell alternative roots that ordinary browsers cannot open."""
    b = net.cached("iana-tlds.txt", "https://data.iana.org/TLD/tlds-alpha-by-domain.txt")
    return {l.strip().lower() for l in b.decode().splitlines() if l and l[0] != "#"} if b else set()


def brand_tlds():
    """Extensions reserved to one company, per ICANN: nobody else can register there."""
    b = net.cached("icann-gtlds.json", "https://www.icann.org/resources/registries/gtlds/v2/gtlds.json", days=30)
    try:
        return {g["gTLD"] for g in json.loads(b)["gTLDs"] if g.get("specification13") or g.get("contractTerminated")} if b else set()
    except (ValueError, KeyError):
        return set()


def _paid(price):
    """A price above 0; 0 is a hole in the list, not a price."""
    try:
        return float(str(price).replace(",", "")) > 0
    except ValueError:
        return False


def prices():
    """{tld: (first year, renewal)} in USD, from one registrar's public list. Indicative."""
    b, real = net.cached("prices.json", "https://api.porkbun.com/api/json/v3/pricing/get", days=2), real_tlds()
    try:
        return {t: (v["registration"], v["renewal"]) for t, v in json.loads(b)["pricing"].items()
                if t in real and _paid(v["registration"]) and _paid(v["renewal"])} if b else {}
    except (ValueError, KeyError):
        return {}


_asked, _trying = [None], threading.Lock()  # the resolvers of this run, once tried


def lookup(resolver, domain, **limits):
    """(what this resolver says, as in 'delegated'; why it says nothing)."""
    status, j = net.fetch_json(f"{resolver}?name={domain}&type=NS", headers={"Accept": "application/dns-json"}, **limits)
    if status != 200:
        return None, f"refuses, status {status}" if status else "does not answer"
    try:
        if j["Status"] in (0, 3):
            return any(r["type"] == 2 and r["name"].rstrip(".").lower() == domain for r in j.get("Answer") or []), ""
        if isinstance(j["Status"], int):
            return None, f"fails, DNS status {j['Status']}"
    except (KeyError, TypeError, AttributeError):
        pass
    return None, "answers something else than the DNS in JSON"


def chosen():
    """The addresses of the resolvers, in order; stops everything when one cannot be asked."""
    def good(u):
        try:
            parts = urllib.parse.urlsplit(u)
            return u.isascii() and u.isprintable() and not set(" ?#\\") & set(u) and u.startswith("https://") and bool(parts.hostname) and parts.port != 0
        except ValueError:
            return False
    urls = [u.strip() for u in (os.environ.get("NAMING_RESOLVERS") or RESOLVERS).split(",") if u.strip()]
    wrong = [u for u in urls if not good(u)]
    if wrong or not urls:
        sys.exit(f"NAMING_RESOLVERS: {', '.join(wrong) or 'empty'}: https addresses are expected, separated by commas, without '?', '#' or space, such as {RESOLVERS}")
    return urls


def resolvers():
    """The DNS resolvers to ask, each tried once a run on a domain that exists: one that refuses, keeps silent or does
    not know it is named and left out. When all fail, all are kept: the network may come back."""
    with _trying:
        if _asked[0] is None:
            urls = chosen()
            with cf.ThreadPoolExecutor(len(urls)) as ex:
                said = list(ex.map(lambda u: lookup(u, "example.com", timeout=5, tries=1), urls))
            good = [u for u, (there, _) in zip(urls, said) if there]
            for u, (there, why) in zip(urls, said):
                if not there:
                    print(f"! DNS resolver {urllib.parse.urlsplit(u).hostname} {why or 'does not find example.com'}"
                          + (": left out of this run" if good else ""), file=sys.stderr, flush=True)
            _asked[0] = good or urls
    return _asked[0]


def delegated(domain):
    """True: in the DNS, hence registered. False: absent, which proves nothing. None: no resolver answered."""
    for resolver in resolvers():
        there = lookup(resolver, domain)[0]
        if there is not None:
            return there
    return None


def resting(base):
    h = net.shared_state("pacing.json", lambda d: d.get(base.split("/")[2]) or {})
    return h.get("rest", 0) > time.time()


_testing, _guard = {}, threading.Lock()


def trusted(base):
    """Many domains at once wait for one test of their registry instead of each making their own."""
    with _guard:
        lock = _testing.setdefault(base, threading.Lock())
    with lock:
        return _trusted(base)


def _trusted(base):
    """A registry is believed when it answers its own standard help page (RFC 9082): a filtering proxy that
    answers 404 to everything would otherwise make every name look free."""
    known = net.shared_state("registries.json", lambda d: d.get(base))
    if known and known[1] > time.time():
        return known[0]
    status, j = net.fetch_json(base + "help")
    ok = status == 200 and isinstance(j, dict) and "rdapConformance" in j
    if status != 429:
        net.shared_state("registries.json", lambda d: d.__setitem__(base, [ok, time.time() + (86400 if ok else 900)]))
    return ok


def shop(names):
    """{domain: (for sale, kind, first year, renewal)} at a registrar, in USD. {} when it is silent."""
    out = {}
    for i in range(0, len(names), 50):
        r = net.mcp(SHOP, "check_domain_availability", {"domains": ", ".join(names[i:i + 50])})
        try:
            for g in r["domainGroups"]:
                d = next(x for x in g["domains"] if x["name"].lower() == g["searchedDomain"].lower())
                p = d.get("priceInfo") or {}
                out[d["name"].lower()] = (bool(d["available"]), str(d.get("inventoryType") or ""), p.get("currentPrice"), p.get("renewalPrice"))
        except (KeyError, TypeError, AttributeError, StopIteration):
            continue
    return out


def sold(tlds, extra=()):
    """(which of these extensions the registrar sells, its answers for 'extra'). It says "not available" for extensions
    it does not sell, so each one is first tried with an invented name, which must be for sale. Kept for a day."""
    tlds = list(dict.fromkeys(tlds))
    known = net.shared_state("sold.json", lambda d: {t: v[0] for t, v in d.items() if v[1] > time.time()})
    new = [t for t in tlds if t not in known]
    got = shop([f"{WITNESS}.{t}" for t in new] + list(extra)) if new or extra else {}
    fresh = {t: got[f"{WITNESS}.{t}"][0] for t in new if f"{WITNESS}.{t}" in got}
    if fresh:
        net.shared_state("sold.json", lambda d: d.update({t: [ok, time.time() + 86400] for t, ok in fresh.items()}))
    return {t: {**known, **fresh}.get(t) for t in tlds}, got


def settle(results):
    """Second opinion on {domain: (state, detail)}: lifts '?', and catches names the registry does not list but will not sell."""
    ask = {}
    for d, (state, _) in results.items():
        if state in (FREE, UNKNOWN):
            try:
                ask[d.encode("idna").decode().lower()] = d
            except UnicodeError:  # alphabets that may not be mixed in one label
                continue
    if not ask:
        return {}
    sells, got = sold([a.rsplit(".", 1)[-1] for a in ask], ask)
    out = {}
    for a, d in ask.items():
        if a not in got or not sells.get(a.rsplit(".", 1)[-1]):
            continue
        ok, kind, first, then = got[a]
        if ok and kind.lower() in ("standard", ""):
            out[d] = FREE, ("unknown to the registry, " if results[d][0] == FREE else "") + "for sale at a registrar"
        elif ok:
            first, then = first or None, then or None  # 0 is not a price
            price = "at a special price, not given" if first is None else f"at a special price ({net.clean(kind, 20)}): ${first}, then {f'${then}/year' if then else 'a renewal price not given'} at GoDaddy"
            out[d] = (UNKNOWN if first is None else FREE if first <= DEAR else TAKEN), price
        elif results[d][0] == FREE:
            out[d] = UNKNOWN, "unknown to the registry, but a registrar refuses it: reserved, or registered just now"
        elif a.split(".")[-2].startswith("xn--"):  # the trial name is plain Latin: it says nothing of the alphabets this registrar takes
            continue
        else:
            out[d] = TAKEN, REFUSED + " that sells this extension: registered or reserved"
    return out


def puny(domain):
    """The domain as the DNS writes it, or None."""
    try:
        return domain.encode("idna").decode()
    except UnicodeError:
        return None


def check(label, tld, rdap, listed=True, quick=False):
    d = puny(f"{label}.{tld}")
    if not d:
        return UNKNOWN, "not a valid domain label"
    return (TAKEN, "in the DNS") if delegated(d) else registry(d, rdap, listed, quick)


def survey(wanted, rdap, listed=True, registrar=True):
    """Many domains, stage by stage: the DNS for all, one registrar fifty at a time for what is absent from it, and the
    registries, which bear few questions, only for what is left. ({domain: [state, detail, time]}, time ran out)."""
    out, late, mute = {}, False, {}

    def stage(work, todo):
        with cf.ThreadPoolExecutor(16) as ex:
            ft = {ex.submit(work, d): d for d in todo}
            for f in cf.as_completed(ft):
                try:
                    state, detail = f.result()
                    out[ft[f]] = [state, net.clean(detail, 240), int(time.time())]
                except net.OutOfTime:
                    missed([ft[f]])

    def missed(domains):  # said so, for the next run to ask them again
        nonlocal late
        late = True
        out.update({d: [UNKNOWN, "not reached in this run", 0] for d in domains})
    names = {d: puny(d) for d in wanted}

    def resolve(d):
        if not names[d]:
            return UNKNOWN, "not a valid domain label"
        there = delegated(names[d])
        if there is None:
            mute[d] = DARK
        return (TAKEN, "in the DNS") if there else (UNKNOWN, "absent from the DNS; not confirmed")
    stage(resolve, wanted)
    left = lambda: [d for d in wanted if names[d] and out[d][0] == UNKNOWN and out[d][2]]
    if registrar:
        todo = left()
        for i in range(0, len(todo), 40):  # what one call answered is kept when time runs out at the next
            try:
                said = settle({d: out[d][:2] for d in todo[i:i + 40]})
                for d, (state, detail) in said.items():
                    out[d] = [state, net.clean(detail, 240), int(time.time())]
                sells = net.shared_state("sold.json", lambda d: {t: v[0] for t, v in d.items()})
                mute.update({d: MUTE for d in todo[i:i + 40] if d not in said and sells.get(names[d].rsplit(".", 1)[-1]) is not False and "xn--" not in names[d]})
            except net.OutOfTime:
                missed(todo[i:])
                break
    stage(lambda d: registry(names[d], rdap, listed, True), left())
    for d in mute:  # a passing silence, unlike an extension that this registrar does not sell
        if out[d][0] == UNKNOWN and out[d][2]:
            out[d][1] = mute[d]
    return out, late


def registry(d, rdap, listed=True, quick=False):
    """What the registry of the extension says of a domain absent from the DNS."""
    base = rdap.get(d.rsplit(".", 1)[-1])
    if not base:
        return UNKNOWN, "no public registry lookup: confirm with a registrar" if listed else "IANA's registry list could not be read"
    if quick and SLOW in base:
        return UNKNOWN, "absent from the DNS; not confirmed"
    if not trusted(base):
        if resting(base):
            return UNKNOWN, "absent from the DNS, and this registry asked us to pause: confirm with a registrar"
        return UNKNOWN, "registry unreachable or not answering as a registry"
    status, _ = net.fetch(base + "domain/" + d)
    if status == 200:
        return TAKEN, "registered"
    if status != 404:
        return UNKNOWN, f"registry silent (status {status})"
    if "pubapi.registry.google" in base:  # this registry also tells reserved and premium names apart
        s, j = net.fetch_json(f"https://pubapi.registry.google/check?domain={d}")
        if s == 200 and j and j.get("available") is False:
            return TAKEN, f"not registered but not for sale: {net.clean(j.get('reason'), 80)}"
        if s == 200 and j and j.get("tier") not in (None, "standard"):
            return FREE, f"at a {net.clean(j['tier'], 20)} price: ask a registrar"
    return FREE, "unknown to the registry"


# Who may register, for the extensions read at their registry on 2026-12-18 (details: references/regions).
WHO = {"eu": "citizens or residents of the EU, Iceland, Liechtenstein, Norway", "fr": "residents of the EU, Iceland, Liechtenstein, Norway, Switzerland",
       "ca": "Canadian presence", "us": "genuine link with the United States"}


def warnings(tlds, rdap, sells):
    """What to know before relying on these extensions."""
    for t in tlds:
        if t in WHO:
            yield f".{t}: reserved to {WHO[t]}"
        elif len(t) == 2:
            yield f".{t}: country extension, look up who may register at its registry"
        if not sells.get(t) and (t not in rdap or resting(rdap[t])):
            yield f".{t}: neither its registry nor the registrar answers for it, a free name will stay '?' until another registrar confirms"


def splits(word, tlds):
    """Extensions that finish the word itself: 'exampl.es'."""
    return [(word[:-len(t)], t) for t in sorted(tlds, key=len) if word.endswith(t) and len(word) - len(t) >= 2]


def show_tlds(ceiling):
    """False when the official list cannot be read."""
    groups, price, real = {}, prices(), real_tlds()
    for t in real - brand_tlds():
        if t.startswith("xn--"):
            continue
        r = float(str(price[t][1]).replace(",", "")) if t in price else None
        if r is not None and r > ceiling:
            continue
        kind = "countries and territories" if len(t) == 2 else "generic"
        top = 10**9 if r is None else next(p for p in (10, 15, 20, 30, 40, 60, 100, 10**8) if r <= p)
        title = f"{kind}, price to look up on tld-list.com" if r is None else f"{kind}, renewal up to ${top}/year"
        groups.setdefault((kind, top, title), []).append(t)
    for (_, _, title), ts in sorted(groups.items()):
        print(f"\n[{title}] {len(ts)}\n" + " ".join(sorted(ts)))
    return bool(real)
