"""Network layer: pacing per host, time budget, cache, untrusted text. Standard library only."""
import gzip, http.client, json, os, re, shutil, subprocess, sys, tempfile, threading, time, unicodedata
import urllib.error, urllib.parse, urllib.request

try:
    import fcntl

    def hold(f):
        """Wait for this file, and keep it until it is closed: runs at the same time do not erase one another."""
        fcntl.flock(f, fcntl.LOCK_EX)
except ImportError:  # Windows
    import msvcrt

    def hold(f):
        f.seek(0)
        while True:
            try:
                return msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
            except OSError:  # gives up after ten seconds: ask again
                continue

AGENT = "Mozilla/5.0 (compatible; name-checker/2.0; +https://github.com/bowler-hats/RFN1178)"
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
GH = [None]  # None: not looked for yet; else whether the gh program is signed in

# Per host: (calls at most, window in seconds, minimum gap). Always below the known limit, because a shared
# address (cloud, VPN) has already spent part of it. Where each figure comes from: references/pacing.md.
PACE = {
    "rdap.identitydigital.services": (4, 60, 12),
    "rdap.verisign.com": (60, 60, .5), "tld-rdap.verisign.com": (30, 60, 1), "pubapi.registry.google": (40, 60, 1),
    "rdap.centralnic.com": (120, 900, 1), "rdap.denic.de": (30, 60, 1),
    "api.github.com": (8, 60, .5),  # 25 with a token or gh, see wait_turn
    "huggingface.co": (250, 300, .1), "hub.docker.com": (90, 60, .2), "mastodon.social": (150, 300, .3),
    "registry.npmjs.org": (240, 60, .05), "pypi.org": (240, 60, .05), "gitlab.com": (10, 60, 1), "codeberg.org": (6, 60, 2), "itunes.apple.com": (12, 60, 1),
    "pareil-au-meme.fr": (18, 60, .5), "markmesh.com": (8, 60, 1), "api.markbase.co": (20, 60, 1),
    "api-gateway.inpi.fr": (8, 60, 1), "mcp.godaddy.com": (60, 60, .5), "api.coingecko.com": (5, 60, 2), "api.gleif.org": (30, 60, .5),
    "en.wiktionary.org": (20, 60, 1), "fr.wiktionary.org": (20, 60, 1),
    "recherche-entreprises.api.gouv.fr": (180, 60, .2),
    "discord.com": (10, 60, 2),
    "dns.google": (600, 60, .02), "cloudflare-dns.com": (300, 60, .05),
}
DEFAULT_PACE = (60, 60, .34)
LONGEST_REST_WAITED = 20  # a host asking for more is left alone: its checks answer "?"
BREATH = 2  # seconds before a second try, after a failure that is no refusal
DEADLINE = [float("inf")]
USED = {}  # host: [calls of this run, when the last one was allowed to leave]
_lock = threading.Lock()


class Resting(Exception):
    """The host asked us to stop."""


class OutOfTime(Exception):
    """Waiting for this host would exceed the time budget of the run."""


def cache_dir():
    """Private folder, not a predictable path in a shared /tmp."""
    base = os.environ.get("NAMING_CACHE") or os.path.join(
        os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "rfn1178")
    try:
        os.makedirs(base, mode=0o700, exist_ok=True)
        if not os.access(base, os.W_OK):
            raise OSError
    except OSError:
        base = os.environ["NAMING_CACHE"] = tempfile.mkdtemp(prefix="rfn1178-")
    return base


def write_file(path, data):
    """All or nothing, with the rights the file had; safe when several runs write the same one."""
    path = os.path.realpath(path)  # a link stays a link
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    with open(tmp, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8", "replace"))
    if os.path.exists(path):
        shutil.copymode(path, tmp)
    os.replace(tmp, path)


def shared_state(name, change):
    """Read-modify-write a small JSON file under a lock, so that parallel runs share the same counters."""
    with _lock, open(os.path.join(cache_dir(), name), "a+") as f:
        hold(f)
        f.seek(0)
        try:
            d = json.load(f)
        except ValueError:
            d = {}
        out = change(d)
        f.seek(0)
        f.truncate()
        json.dump(d, f)
        return out


def gh_ready():
    """Is the person signed in to GitHub through gh? Asked once; the token it prints is thrown away, never read."""
    if GH[0] is None:
        try:
            GH[0] = bool(shutil.which("gh")) and subprocess.run(["gh", "auth", "token", "--hostname", "github.com"], stdin=subprocess.DEVNULL,
                                                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15).returncode == 0
        except (OSError, subprocess.SubprocessError):
            GH[0] = False
    return GH[0]


def through_gh(url):
    """(status, body, headers) of a read made by gh itself: its rights are often wide, so they stay with it."""
    try:
        out = subprocess.run(["gh", "api", "--include", "--method", "GET", "--hostname", "github.com", url.split("api.github.com/", 1)[1]],
                             stdin=subprocess.DEVNULL, capture_output=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return 0, b"", {}
    head, _, body = out.replace(b"\r\n", b"\n").partition(b"\n\n")
    status = re.match(rb"HTTP/\S+ (\d{3})", head)
    said = {k.strip().title(): v.strip() for k, _, v in (l.partition(":") for l in head.decode("utf-8", "replace").splitlines()[1:])}
    return int(status[1]) if status else 0, body, said


def told_to_wait(host, status, headers, body=b""):
    """Seconds a refusal asks us to stay away, or None when it is no limit. GitHub says so with a 403 as well as a 429
    (docs.github.com, "Rate limits for the REST API"); a 403 that names no limit is a refusal for good."""
    after, github = headers.get("Retry-After") or "", host == "api.github.com"
    spent = github and headers.get("X-Ratelimit-Remaining") == "0"
    if status != 429 and not (status == 403 and (after or spent or github and b"rate limit" in body.lower())):
        return None
    if after.isdigit():
        return int(after)
    reset = headers.get("X-Ratelimit-Reset") or ""
    return max(1, int(reset) - int(time.time()) + 1) if spent and reset.isdigit() else 60


def wait_turn(host):
    n, window, gap = PACE.get(host, DEFAULT_PACE)
    if host == "api.github.com" and (TOKEN or gh_ready()):
        n, gap = 25, .3

    def reserve(d):
        now, h = time.time(), d.setdefault(host, {"starts": [], "rest": 0})
        if h["rest"] > now:
            raise Resting
        h["starts"] = [t for t in h["starts"] if t > now - window]
        t = max(now, h["starts"][-1] + gap) if h["starts"] else now
        if len(h["starts"]) >= n:
            t = max(t, h["starts"][-n] + window)
        if t > DEADLINE[0]:
            raise OutOfTime
        h["starts"].append(t)
        return t - now
    pause = shared_state("pacing.json", reserve)
    with _lock:
        u = USED.setdefault(host, [0, 0])
        USED[host] = [u[0] + 1, max(u[1], time.time() + pause)]
    time.sleep(max(0, pause))


def slowest():
    """(host, calls, calls allowed a minute) that held the run longest, or None when nothing had to wait."""
    if not USED:
        return None
    host, (n, _) = max(USED.items(), key=lambda kv: kv[1][1])
    most, window, _gap = PACE.get(host, DEFAULT_PACE)
    if host == "api.github.com" and (TOKEN or gh_ready()):
        most = 25
    return (host, n, round(most * 60 / window)) if n > most / 2 else None


def rest(host, seconds):
    def put(d):
        d.setdefault(host, {"starts": [], "rest": 0})["rest"] = time.time() + seconds
    shared_state("pacing.json", put)
    print(f"! {host} is left alone for {seconds:.0f} s; until then another source answers, or '?'", file=sys.stderr, flush=True)


def _said(error):
    """The beginning of the page that comes with a refusal, or nothing."""
    try:
        return error.read(2000)
    except (OSError, http.client.HTTPException):
        return b""


def fetch(url, data=None, headers=None, timeout=20, tries=2):
    """(status, bytes). 0: no answer. 429: limit reached or host resting. Raises OutOfTime."""
    host, status = urllib.parse.urlsplit(url).netloc, 0
    for attempt in range(tries):
        try:
            wait_turn(host)
        except Resting:
            return 429, b""
        req = urllib.request.Request(url, data=data, headers={"User-Agent": AGENT, "Accept": "*/*", **(headers or {})})
        if TOKEN and host == "api.github.com":
            req.add_unredirected_header("Authorization", f"Bearer {TOKEN}")  # never follows a redirection
        if host == "api.github.com" and not TOKEN and data is None and gh_ready():
            status, body, said = through_gh(url)
            if (pause := told_to_wait(host, status, said, body)) is not None:
                rest(host, pause)
                return 429, b""
            if status not in (0, 401):
                return status, body if status == 200 else b""
            GH[0] = False  # signed out, or broken: go on without an account
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read()
                return r.status, gzip.decompress(body) if r.headers.get("Content-Encoding") == "gzip" else body
        except urllib.error.HTTPError as e:
            status = e.code
            if (pause := told_to_wait(host, status, e.headers, _said(e) if host == "api.github.com" else b"")) is not None:
                if pause > LONGEST_REST_WAITED or attempt == tries - 1 or time.time() + pause > DEADLINE[0]:
                    rest(host, pause)
                    return 429, b""
                time.sleep(pause)
                continue
            if status not in (502, 503):
                return status, b""
        except Exception:
            status = 0
        if attempt < tries - 1:
            time.sleep(BREATH)
    return status, b""


def fetch_json(url, **k):
    status, body = fetch(url, **k)
    try:
        return status, json.loads(body)
    except ValueError:
        return status, None


def mcp(url, tool, arguments):
    """Call a tool of a public MCP server over plain HTTP. Returns its answer as a dict, or None."""
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}
    status, b = fetch(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}, timeout=40)
    try:
        text = b.decode()
        r = json.loads(next((l[5:] for l in text.splitlines() if l.startswith("data:")), text))["result"]
        return None if r.get("isError") else r.get("structuredContent") or json.loads(r["content"][0]["text"])
    except (ValueError, KeyError, TypeError, IndexError, AttributeError):
        return None


def cached(name, url, days=7, keep=None):
    """Large public list kept for a while instead of being downloaded for each name. keep: reduces it to what is used."""
    path = os.path.join(cache_dir(), name)
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < days * 86400:
        with open(path, "rb") as f:
            return f.read()
    status, body = fetch(url, timeout=90, headers={"Accept-Encoding": "gzip"})
    try:
        body = keep(body) if keep and status == 200 and body else body
    except (ValueError, KeyError, TypeError, AttributeError):  # not the list expected
        return None
    if status != 200 or not body or not _as_expected(name, body):
        return None
    write_file(path, body)
    return body


def _as_expected(name, body):
    """The sign-in page of a hotel network must not be kept for a week in place of the list."""
    if not name.endswith(".json"):
        return b"<html" not in body[:1000].lower()
    try:
        return bool(json.loads(body))
    except ValueError:
        return False


DETAIL = 400  # characters kept of what a source says


def clean(text, size=170):
    """Third-party text, made harmless to a terminal and kept on one line. It stays data, never instructions."""
    text = "".join(" " if unicodedata.category(c)[0] in "CZ" else c for c in str(text or ""))
    text = re.sub(r"\s+", " ", text.replace("⟦", "[").replace("⟧", "]").replace("|", "/")).strip()
    return text[:size - 1] + "…" if len(text) > size else text


def q(s):
    return urllib.parse.quote(s, safe="")
