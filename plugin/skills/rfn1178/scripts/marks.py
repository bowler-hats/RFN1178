"""Trade marks by market, without an account. The person's own INPI account, when there is one, is one more reader."""
import datetime, difflib, functools, html, html.entities, http.client, json, os, re, subprocess, sys, threading, urllib.error, urllib.request
import net
from domains import TAKEN, CLOSE, FREE, UNKNOWN
from wording import alike, alike_in_french, flat, strip_accents

MARKMESH, COVERAGE = "https://markmesh.com/mcp", "https://api.markmesh.com/v1/coverage"
INPI, KEYCHAIN = ["https://api-gateway.inpi.fr"], "rfn1178-inpi"
# A mark is over when its status says so in these words alone, in the registers' English or in INPI's French (its list: DocTech_Marques, section 7.1); accents are taken off first.
OVER = re.compile(r"abandon(?:ed|nee?)|(?:refus|reject)ed|refusee?|rejetee?|expir(?:ed|ee?s?)|cancell?ed|withdrawn|retiree?|invalid(?:ated|ee?)?|revoked|surrendered|lapsed|ended|dead|removed|annulee?|radiee?|dechue?|irrecevable")
BESIDE = set("the a trade mark trademark registration application totally from register by owner applicant holder "
             "demande marque marques enregistrement totalement inscrite au registre des".split())
GIVEN_UP = re.compile(r"(?:marque ayant fait l objet d une? )?(?:retrait total|renonciation totale)")
# USPTO status codes of dead marks, from the office's own table (read on 2026-12-22); any other code is taken for a living mark.
US_DEAD = {*range(400, 407), 411, 412, *range(414, 418), *range(600, 611), 612, 614, 618, 626, 632, *range(709, 715), 781, 782, 783, 900, 901, 968}
TOO_OLD = "too old to prove a name free"
MISSING = "one reader could not tell"
RESERVED = "MarkMesh not asked: its terms reserve it to professional use"
OLDEST = 200  # days: an older copy may still show a conflict, but no longer proves there is none


def in_force(status):
    """A status nobody foresaw counts as in force: a false alarm is read by a person, a false "free" by nobody.
    So "Suspended", "Invalidity proceeding pending" (WIPO ST.66), "Opposition rejected" or "Cancelled (class 9)" do: one word that is not in these lists is enough."""
    words = re.findall(r"[^\W_]+", strip_accents(status or "").casefold())
    over = {w for w in words if OVER.fullmatch(w)}
    return not (over and set(words) - over <= BESIDE or GIVEN_UP.fullmatch(" ".join(words)))


def weigh(n, rows, classes, complete=True):
    """rows: (mark, Nice classes, in force). Only what is in force counts; unknown classes count as the same."""
    live = [(net.clean(m, 60), c) for m, c, alive in rows if alive and m]
    ours = lambda c: not classes or not c or bool(set(c) & set(classes))
    say = lambda L: ", ".join(f"{m} (cl. {'/'.join(map(str, c)) or '?'})" for m, c in L[:3])
    same = [(m, c) for m, c in live if flat(m) == flat(n)]
    heard = [(m, c) for m, c in live if flat(m) != flat(n) and alike(m, n)]
    if hit := [x for x in same if ours(x[1])]:
        return TAKEN, "identical: " + say(hit)
    if hit := [x for x in heard if ours(x[1])]:
        return TAKEN, "same sound: " + say(hit)
    if not complete:
        return UNKNOWN, "too many marks of that name to read them all: open the register"

    def holds(m):
        """The name is some of its words in a row ("Hotel Zinc Bleu" for "Zinc"), or, when long enough to be no accident, a part of one ("Drissestudio", "Zincographe")."""
        w = [flat(x) for x in re.split(r"[^\w]+", m) if flat(x)]
        return any("".join(w[i:j]) == flat(n) for i in range(len(w)) for j in range(i + 1, len(w) + 1)) or len(flat(n)) > 4 and flat(n) in flat(m) or len(flat(n)) == 4 and any(x.startswith(flat(n)) for x in w)
    # a longer mark that holds the name is for a person to read: the same trade makes a conflict, another meaning does not, and no spelling tells which
    near = [(m, c) for m, c in live if ours(c) and (holds(m) or alike_in_french(m, n) or difflib.SequenceMatcher(None, flat(n), flat(m)).ratio() >= .84)]
    near.sort(key=lambda x: not flat(x[0]).startswith(flat(n)))  # the name in first place weighs most
    if near or same or heard:  # a longer mark in the classes is told before an identical one elsewhere, which would hide it
        return CLOSE, "; ".join(say_so + say(L) for say_so, L in (("close, in your classes: ", near), ("identical or same sound, in other classes: ", same + heard)) if L)
    return FREE, ("nearest: " + say(live)) if live else ""


def coverage():
    """{office: date of the copy} for the registers that can be read without an account."""
    b = net.cached("marks-coverage.json", COVERAGE, days=1)
    try:
        return {o["jurisdiction"].upper(): o["as_of"] for o in json.loads(b)["offices"] if o.get("as_of") and o.get("availability") != "realtime"} if b else {}
    except (ValueError, KeyError, TypeError):
        return {}


_asked, _turn = {}, threading.Lock()


def _ask(n, office):
    """One register at a time: ten marks are shown for a question, so one about two registers often had to be asked again for each."""
    key = n, office
    with _turn:
        lock = _asked.setdefault(key, [threading.Lock(), None])
    with lock[0]:
        if lock[1] is None:
            lock[1] = net.mcp(MARKMESH, "search_trademarks", {"input": {"query": n, "offices": [office]}})
        return lock[1]


def markmesh(n, office, classes):
    as_of = coverage().get(office)
    if not as_of:
        return UNKNOWN, "register not readable without an account"
    r = _ask(n, office)
    try:
        rows = [(html.unescape(x["mark_text"] or ""), [int(c) for c in x.get("nice_classes") or []], in_force(x["status"])) for x in r["results"]]
        hidden = r["total"] > len(rows) and rows and flat(rows[-1][0]) == flat(n)  # ten shown, and the next may be identical too
    except (KeyError, TypeError, ValueError):
        return UNKNOWN, "no answer"
    state, detail = weigh(n, rows, classes, not hidden)
    old = (datetime.date.today() - datetime.date.fromisoformat(as_of)).days > OLDEST
    unproven = old and state == FREE
    return UNKNOWN if unproven else state, "; ".join(x for x in (detail, f"copy of {as_of[:7]}" + (", " + TOO_OLD) * unproven) if x)


def markbase(n, office, classes):
    """United States only, refreshed daily: alone in the quick check, then when MarkMesh is silent or says "free"."""
    s, j = net.fetch_json(f"https://api.markbase.co/search?q={net.q(n)}")
    if s != 200 or not j or "hits" not in j:
        return UNKNOWN, f"status {s}"
    rows = []
    for h in j["hits"]:
        cls = [int(c) for c in re.findall(r"\d+", str(h.get("international_codes") or "")) if 1 <= int(c) <= 45]
        rows.append((h.get("word_mark"), cls, int(h.get("status_code") or 0) not in US_DEAD))
    hidden = j.get("total_hits", 0) > len(rows) and rows and flat(rows[-1][0]) == flat(n)
    return weigh(n, rows, classes, not hidden)


# ------------------------------------------------------------------ INPI, with the person's own free account

class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):  # credentials go to one address and follow nothing
        return None


@functools.lru_cache(None)
def _keychain(secret=False):
    """Login, or password, kept in the macOS keychain under this name, so that neither is written in a file."""
    if sys.platform != "darwin":
        return None
    try:
        said = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN] + ["-w"] * secret, capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    if secret:
        return said.rstrip("\n") or None
    login = re.search(r'"acct"<blob>="([^"]+)"', said)
    return login[1] if login else None


def inpi_account():
    """(login, password). The password is read only here, to sign in."""
    env = os.environ.get("INPI_USERNAME"), os.environ.get("INPI_PASSWORD")
    return env if all(env) else (_keychain(), _keychain(True))


def has_inpi():
    return bool(os.environ.get("INPI_USERNAME") and os.environ.get("INPI_PASSWORD") or _keychain())


_session, _signing = {}, threading.Lock()


_calling = threading.Lock()  # one call at a time: names checked together would otherwise go on after a refusal
PAUSE = 600  # seconds without INPI after a refusal or a failure


def _inpi(path, body=None, **headers):
    host = INPI[0].split("/")[2]
    with _calling:
        for _ in range(2):  # 522: INPI's front door could not reach the server behind it, and says so after 20 s (seen in December 2026, between calls that worked). No refusal: one second try
            try:
                net.wait_turn(host)
                req = urllib.request.Request(INPI[0] + path, data=None if body is None else json.dumps(body).encode(),
                                             headers={"User-Agent": net.AGENT, "Content-Type": "application/json", "Accept": "application/json, text/plain, */*", **headers})
                with urllib.request.build_opener(_Stay).open(req, timeout=25) as r:  # longer than that 522 takes
                    return r.status, r.read(), r.headers.get_all("Set-Cookie") or []
            except net.Resting:
                return 429, b"", []
            except urllib.error.HTTPError as e:
                status, cookies = e.code, e.headers.get_all("Set-Cookie") or []
            except (OSError, http.client.HTTPException):  # an answer cut short is no answer
                status, cookies = 0, []
            if status != 522:
                break
        if status in (0, 405, 429) or status >= 500:  # 405: INPI's search answers it by spells, cause unknown (references/pacing.md)
            net.rest(host, PAUSE)
        return status, b"", cookies


def inpi_login():
    """Headers of a session, or None. Flow of INPI's 'Documentation technique API PI', sections 3.6 and 3.7."""
    if _session:
        return _session if "Authorization" in _session else None  # a refused password is not sent again in this run
    with _signing:
        return _session if "Authorization" in _session else None if _session else _sign_in()


def _sign_in():
    jar, (login, word) = {}, inpi_account()
    if not word:
        return None

    def keep(cookies):
        jar.update(c.split(";")[0].split("=", 1) for c in cookies if "=" in c.split(";")[0])
    keep(_inpi("/services/uaa/api/authenticate")[2])  # answers 401 and sets the cookie, by design
    if "XSRF-TOKEN" not in jar:
        return None
    head = lambda: {"X-XSRF-TOKEN": jar["XSRF-TOKEN"], "Cookie": "; ".join(f"{k}={v}" for k, v in jar.items())}
    s, b, cookies = _inpi("/auth/login", {"username": login, "password": word, "rememberMe": True}, **head())
    if s != 200:
        if s in (400, 401, 403):
            _session["refused"] = True
        return None
    keep(cookies)
    try:
        token = json.loads(b).get("access_token") or jar.get("access_token")
    except (ValueError, AttributeError):
        token = jar.get("access_token")
    if not token:
        return None
    _session.update(head(), Authorization=f"Bearer {token}")
    return _session


HOMES = {"FMARK": "FR", "CTMARK": "EU", "TMINT": "WO"}  # the register, from INPI's own identifiers: EU confirmed by a link of INPI, FR by a published answer, all three by asking each register alone (2026-12-27)
_found, _finding = {}, threading.Lock()


def _search(n, offices, classes=()):
    """(count, [(register, mark, classes, in force)]) in one call, or the status of the failure. An answer is asked once."""
    key = n, offices, classes
    with _finding:
        lock = _found.setdefault(key, [threading.Lock(), None])
    with lock[0]:
        if lock[1] is None:
            got = _read(n, offices, classes)
            if isinstance(got, int):
                return got
            lock[1] = got
        return lock[1]


def _plain(text):
    """INPI escapes some marks more than once ("L&amp;apos;Atelier"). Only whole entities are read: "Pen&notes" holds none."""
    while (clear := re.sub(r"&(#?\w+;)", lambda m: html.unescape(m[0]) if m[1][0] == "#" or m[1] in html.entities.html5 else m[0], text)) != text:
        text = clear
    return text


def _read(n, offices, classes):
    today = datetime.date.today().strftime("%Y%m%d")
    term = re.sub(r"[^\w -]", " ", n).upper()
    only = " OU ".join(f"[ClassNumber={c}]" for c in classes)
    s, b, _ = _inpi("/services/apidiffusion/api/marques/search", {
        "collections": list(offices), "query": f"[Mark={term}] ET [ExpiryDate={today}:99991231]" + (f" ET ({only})" if len(classes) > 1 else f" ET {only}" if only else ""), "size": 200,
        "fields": ["ApplicationNumber", "Mark", "ClassNumber", "MarkCurrentStatusCode", "ukey"]}, **{**inpi_login(), "Accept": "application/xml"})
    text = b.decode("utf-8", "ignore")
    count = re.search(r"<count>(\d+)</count>", text)
    if s != 200 or not count:
        return s
    rows = []
    for r in re.findall(r"<result\b.*?</result>", text, re.S):
        f = {k: [_plain(v) for v in re.findall(r"<value>(.*?)</value>", body, re.S)] for k, body in re.findall(r'<field name="(\w+)">(.*?)</field>', r, re.S)}
        cls = [int(c) for v in f.get("ClassNumber", []) for c in re.findall(r"\d+", v)]
        home = offices[0] if len(offices) == 1 else HOMES.get("".join(f.get("ukey", [])).split("|")[0])
        rows.append((home, " ".join(f.get("Mark", [])), cls, in_force(" ".join(f.get("MarkCurrentStatusCode", [])))))
    return int(count[1]), rows


def inpi(n, office, classes):
    """The three registers are read in one call: INPI's search refuses by spells, the fewer the better.
    A very common word fills the answer: it is asked again in the classes alone, which shows what matters but not the same mark elsewhere, so that is no "free".
    One register is asked alone only when none of this settles it, or does not say where each mark comes from."""
    if office not in ("FR", "EU", "WO") or not has_inpi():
        return UNKNOWN, "not applicable"
    if not inpi_login():
        return UNKNOWN, "INPI sign-in refused" if "refused" in _session else "INPI not reached"
    all_three, cut = ("FR", "EU", "WO"), False
    for offices, only in ((all_three, ()), (all_three, tuple(classes)), ((office,), tuple(classes)), ((office,), ())):
        if only and not cut:
            continue
        got = _search(n, offices, only)
        if isinstance(got, int):
            return UNKNOWN, f"INPI, status {got}"
        count, rows = got
        cut = count > len(rows)
        state, detail = weigh(n, [row for home, *row in rows if home == office], classes, not cut and all(home for home, *_ in rows))
        if state == FREE and only:
            state, detail = UNKNOWN, "too many marks of that name to read them all: open the register"
        if state != UNKNOWN:
            break
    return state, "; ".join(x for x in (detail, "INPI, this week") if x)


def reserve(office, out):
    """An international mark binds only the countries it designates."""
    return (CLOSE, "international mark, see which countries it designates: " + out[1]) if office == "WO" and out[0] == TAKEN else out


def reserved(n):
    """Stands for MarkMesh in a search that is not professional: nothing is sent."""
    return UNKNOWN, RESERVED


def register(office, classes, readers=None):
    """One source per market, without an account: the first reader that answers is kept."""
    def f(n):
        out, silent = (UNKNOWN, "no reader"), False
        for read in readers or [lambda n, r=r: r(n, office, classes) for r in [markmesh] + ([markbase] if office == "US" else [])]:
            got = read(n)
            silent |= got[0] == UNKNOWN
            if got[0] != UNKNOWN:
                out = got
                if not (office == "US" and got[0] == FREE):  # the daily copy has the last word before saying "free"
                    break
            elif out[0] == UNKNOWN:
                out = got
        return reserve(office, (FREE, "; ".join(x for x in (MISSING, out[1]) if x)) if silent and out[0] == FREE else out)
    return f
