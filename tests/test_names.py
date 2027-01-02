"""Offline tests: a local server plays hostile or failing sites. Run: python3 -m unittest discover tests"""
import ast, concurrent.futures as cf, contextlib, datetime, html, http.server, inspect, io, json, os, re, socket, subprocess, sys, tempfile, threading, time, tokenize, unittest
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "plugin", "skills", "rfn1178")  # the folder of SKILL.md
sys.path[:0] = [os.path.join(ROOT, "tests"), os.path.join(SKILL, "scripts")]
import alone  # before the scripts, which read the environment as they load
import board, domains, marks, names, net, prefs, registrars, sources, wording

SEEN = []
TARIFFS, BREATH = registrars.tariffs, net.BREATH
net.BREATH = 0  # the pause before a second try has its own test
with open(prefs.TEMPLATE, encoding="utf-8") as model:
    TEMPLATE = model.read()


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        SEEN.append((self.path, self.headers.get("Authorization")))
        if self.path.startswith("/limit"):
            self.send_response(429); self.send_header("Retry-After", "3600"); self.end_headers()
        elif self.path.startswith("/closed"):
            self.send_response(403); self.send_header("Retry-After", "3600"); self.end_headers()
        elif self.path.startswith("/secondary"):
            self.send_response(403); self.end_headers(); self.wfile.write(b'{"message": "You have exceeded a secondary rate limit"}')
        elif self.path.startswith("/busy"):
            self.send_response(503); self.end_headers()
        elif self.path.startswith("/move"):
            self.send_response(302); self.send_header("Location", f"http://localhost:{self.server.server_port}/landed"); self.end_headers()
        elif self.path.startswith("/blocked"):
            self.send_response(404); self.end_headers()
        elif self.path.startswith("/landed") or self.path.endswith("/known"):
            self.send_response(200); self.end_headers(); self.wfile.write(b"{}")
        elif self.path.startswith("/registry/help"):
            self.send_response(200); self.end_headers(); self.wfile.write(b'{"rdapConformance": ["rdap_level_0"]}')
        else:
            self.send_response(404); self.end_headers()

    def log_message(self, *a):
        pass


SERVER = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
threading.Thread(target=SERVER.serve_forever, daemon=True).start()
HOST = f"127.0.0.1:{SERVER.server_port}"
BASE = f"http://{HOST}"
BRIEF = {"project": "demo", "gesture": "watch", "character": "quiet", "exposure": "open-source", "channels": ["github", "npm"],
         "neighbours": ["alpha", "bravo", "charlie"], "markets": ["FR"], "classes": [9, 42], "unique": "it never looks away"}


class Base(unittest.TestCase):
    def setUp(self):
        for f in os.listdir(net.cache_dir()):
            os.remove(os.path.join(net.cache_dir(), f))
        net.DEADLINE[0] = float("inf")
        sources._repos.clear(); marks._asked.clear()
        domains._asked[0] = domains.RESOLVERS.split(",")  # already tried; Resolvers tests the trial
        self.addCleanup(setattr, registrars, "tariffs", registrars.tariffs)
        registrars.tariffs = lambda: ({}, "")  # no price list is downloaded here; Prices tests the real one
        net.PACE[HOST] = (1000, 60, 0)
        SEEN.clear()
        self.dir = tempfile.mkdtemp()
        with open(os.environ["NAMING_PREFS"], "w") as f:  # tastes already on record
            f.write("# Naming preferences\n\n## Rules of taste\n\nshort names\n")
        self.file = os.path.join(self.dir, "c.json")

    def run_cli(self, *args):
        out, err, old = io.StringIO(), io.StringIO(), sys.argv
        sys.argv = ["names.py", "--campaign", self.file, *args]
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                names.main()
            code = 0
        except SystemExit as e:
            code = e.code
        finally:
            sys.argv = old
        return code, out.getvalue() + err.getvalue()

    def written(self):
        with open(os.environ["NAMING_PREFS"], encoding="utf-8") as f:
            return f.read()

    def put(self, name, data):
        p = os.path.join(self.dir, name)
        with open(p, "w") as f:
            json.dump(data, f)
        return p


class Network(Base):
    def test_token_never_follows_a_redirection(self):
        old, net.TOKEN = net.TOKEN, "SECRET"
        opener = net.urllib.request.urlopen
        try:
            sent = {}

            def spy(req, timeout=None):  # send the GitHub request to the local server, headers untouched
                sent["first"] = dict(req.unredirected_hdrs)
                local = net.urllib.request.Request(BASE + "/move", headers=dict(req.headers))
                for k, v in req.unredirected_hdrs.items():
                    local.add_unredirected_header(k, v)
                return opener(local, timeout=timeout)
            net.urllib.request.urlopen = spy
            net.fetch("https://api.github.com/search")
        finally:
            net.urllib.request.urlopen, net.TOKEN = opener, old
        self.assertEqual(sent["first"]["Authorization"], "Bearer SECRET")
        self.assertEqual([a for p, a in SEEN if p == "/landed"], [None])

    def test_token_goes_to_github_only(self):
        old, net.TOKEN = net.TOKEN, "SECRET"
        try:
            net.fetch(BASE + "/known")
        finally:
            net.TOKEN = old
        self.assertEqual(SEEN[-1][1], None)

    def with_gh(self, answers, token=None):
        """Plays the gh program. answers: raw output of each 'gh api' call. Returns the commands received."""
        asked, old = [], (net.TOKEN, net.GH[0], net.shutil.which, net.subprocess.run)

        def run(cmd, **k):
            asked.append((cmd, k))
            return type("R", (), {"returncode": 0, "stdout": answers.pop(0) if cmd[1] == "api" else None})
        net.TOKEN, net.GH[0], net.shutil.which, net.subprocess.run = token, None, lambda x: "/bin/gh", run

        def back():
            net.TOKEN, net.GH[0], net.shutil.which, net.subprocess.run = old
        self.addCleanup(back)
        return asked

    def test_gh_makes_the_search_and_its_token_is_never_read(self):
        asked = self.with_gh([b'HTTP/2.0 200 OK\r\nX: y\r\n\r\n{"items": []}'])
        self.assertEqual(net.fetch("https://api.github.com/search/users?q=a"), (200, b'{"items": []}'))
        self.assertEqual([c[1] for c, _ in asked], ["auth", "api"])
        self.assertEqual(asked[0][1]["stdout"], net.subprocess.DEVNULL)
        self.assertEqual(asked[1][0][-1], "search/users?q=a")
        self.assertIn("GET", asked[1][0])

    def test_the_narrow_token_comes_before_gh(self):
        asked, opener = self.with_gh([], token="NARROW"), net.urllib.request.urlopen
        net.urllib.request.urlopen = lambda req, timeout=None: opener(BASE + "/known")
        try:
            self.assertEqual(net.fetch("https://api.github.com/search")[0], 200)
        finally:
            net.urllib.request.urlopen = opener
        self.assertEqual(asked, [])

    def test_gh_signed_out_leaves_the_search_without_account(self):
        asked, opener = self.with_gh([b"HTTP/2.0 401 Unauthorized\r\n\r\n{}"]), net.urllib.request.urlopen
        net.urllib.request.urlopen = lambda req, timeout=None: opener(BASE + "/known")
        try:
            for _ in range(2):
                self.assertEqual(net.fetch("https://api.github.com/search")[0], 200)
        finally:
            net.urllib.request.urlopen = opener
        self.assertEqual(sum(c[1] == "api" for c, _ in asked), 1)

    def test_gh_limit_is_obeyed(self):
        self.with_gh([b"HTTP/2.0 429 Too Many\r\nRetry-After: 900\r\n\r\n"])
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual([net.fetch("https://api.github.com/search")[0] for _ in range(2)], [429, 429])

    def test_a_limit_that_github_tells_with_a_403_is_obeyed(self):
        soon = int(time.time()) + 900
        for head, body, least in ((b"Retry-After: 900\r\n", b"{}", 890), (b"X-Ratelimit-Remaining: 0\r\nX-Ratelimit-Reset: %d\r\n" % soon, b"{}", 890),
                                  (b"X-Ratelimit-Remaining: 7\r\n", b'{"message": "You have exceeded a secondary rate limit"}', 59)):
            os.path.exists(state := os.path.join(net.cache_dir(), "pacing.json")) and os.remove(state)
            asked = self.with_gh([b"HTTP/2.0 403 Forbidden\r\n" + head + b"\r\n" + body])
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual([net.fetch("https://api.github.com/search")[0] for _ in range(2)], [429, 429])
            self.assertEqual(sum(c[1] == "api" for c, _ in asked), 1)
            with open(state) as f:
                self.assertGreater(json.load(f)["api.github.com"]["rest"], time.time() + least)  # read less than a second later

    def test_that_403_is_obeyed_without_an_account(self):
        opener = net.urllib.request.urlopen
        net.urllib.request.urlopen = lambda req, timeout=None: opener(BASE + "/secondary")
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual([net.fetch("https://api.github.com/search")[0] for _ in range(2)], [429, 429])
        finally:
            net.urllib.request.urlopen = opener
        self.assertEqual(sum(p == "/secondary" for p, _ in SEEN), 1)

    def test_a_403_that_names_no_limit_stays_a_refusal(self):
        self.with_gh([b"HTTP/2.0 403 Forbidden\r\nX-Ratelimit-Remaining: 7\r\n\r\n{}"] * 2)
        self.assertEqual([net.fetch("https://api.github.com/search")[0] for _ in range(2)], [403, 403])
        self.assertIsNone(net.told_to_wait("example.org", 403, {"X-Ratelimit-Remaining": "0"}, b"rate limit"))  # those words are GitHub's

    def test_a_site_that_says_stop_with_a_403_is_left_alone(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual([net.fetch(BASE + "/closed")[0] for _ in range(3)], [429] * 3)
        self.assertEqual(sum(p == "/closed" for p, _ in SEEN), 1)

    def test_a_second_try_waits(self):
        waited, old = [], (net.time.sleep, net.BREATH)
        net.time.sleep, net.BREATH = waited.append, BREATH
        try:
            self.assertEqual(net.fetch(BASE + "/busy")[0], 503)
        finally:
            net.time.sleep, net.BREATH = old
        self.assertEqual([s for s in waited if s >= 1], [2])

    def test_a_count_without_its_list_is_no_answer(self):
        old = net.fetch_json
        try:
            for said in ({"total_count": 3, "items": []}, {"total_count": 0, "incomplete_results": True, "items": []}):
                net.fetch_json = lambda url, **k: (200, said)
                sources._repos.clear()
                sources.ahead(["drisse", "hublot"])
                self.assertEqual(sources.github_repos("drisse"), ("?", "GitHub gave an incomplete answer"))
        finally:
            net.fetch_json = old

    def test_an_answer_of_another_shape_does_not_stop_the_quick_check(self):
        old = net.fetch_json
        try:
            for said in ({"items": []}, {"total_count": 3, "items": None}, {"total_count": None, "items": [{}]}, {"total_count": 0, "items": {}}, {"total_count": 200, "items": [{}] * 100}, []):
                net.fetch_json = lambda url, **k: (200, said)
                sources.ahead(["drisse", "hublot"])
                self.assertEqual(sources.ask("github-repos", sources.Source("github", sources.github_repos, None, False), "drisse")[0], "?", said)
        finally:
            net.fetch_json = old

    def test_a_crowded_name_says_what_was_not_read(self):
        old = net.fetch_json
        try:
            for stars in (500, 3):
                net.fetch_json = lambda url, **k: (200, {"total_count": 4000, "items": [{"name": f"pop{i}", "full_name": f"x/pop{i}", "stargazers_count": stars} for i in range(100)]})
                for first in (sources._repos.clear, lambda: sources.ahead(["pop"])):  # the full check, then the quick one
                    first()
                    state, detail = sources.github_repos("pop")
                    self.assertEqual(state, "close")
                    self.assertRegex(detail, "^4000 .*the others were not read$")
        finally:
            net.fetch_json = old

    def test_a_crowded_name_that_someone_bears_or_that_is_yours(self):
        old, shelf = net.fetch_json, [{"name": "pop" if i == 5 else f"pop{i}", "full_name": f"me/pop{i}", "stargazers_count": 500} for i in range(100)]
        net.fetch_json = lambda url, **k: (200, {"total_count": 4000, "items": shelf})
        try:
            self.assertIn("4000 contain it (the 100 most followed were read)", sources.github_repos("pop")[1])
            sources.ahead(["pop"])
            self.assertIn("4000 contain it among the followed ones (the 100 most followed were read)", sources.github_repos("pop")[1])
            sources._repos.clear(); sources.MINE.add("me")
            self.assertIn("none of that name but yours among the 100", sources.github_repos("pop")[1])
        finally:
            net.fetch_json = old
            sources.MINE.clear()

    def test_a_private_repository_never_shows(self):
        repo = lambda n, private: {"name": "drisse", "full_name": n, "private": private, "stargazers_count": 50}
        old, seen = net.fetch_json, []
        net.fetch_json = lambda url, **k: seen.append(url) or (200, {"total_count": 2, "items": [repo("firm/drisse", True), repo("open/drisse", False)]})
        try:
            detail = sources.github_repos("drisse")[1]
        finally:
            net.fetch_json = old
        self.assertIn("is:public", seen[0])
        self.assertNotIn("stars:", seen[0])
        self.assertIn("open/drisse", detail)
        self.assertNotIn("firm", detail)

    def test_several_names_in_one_github_search(self):
        shelf = {"drisse": 40, "hublot": 2, "misaine": 0}
        repo = lambda n, s: {"name": n, "full_name": "x/" + n, "stargazers_count": s}
        old, asked = net.fetch_json, []

        def play(url, **k):
            asked.append(url)
            many = [repo(f"pop{i}", 500) for i in range(100)]
            if "pop" in url:
                return 200, {"total_count": 4000, "items": many}
            items = sorted((repo(n, s) for n, s in shelf.items() if n + "+in" in url), key=lambda r: -r["stargazers_count"])
            return 200, {"total_count": len(items), "items": items}
        net.fetch_json = play
        sources._repos.clear()
        try:
            sources.ahead(["drisse", "hublot", "misaine", "rare"])
            self.assertEqual(len(asked), 1)
            self.assertIn("+stars:%3E%3D10", asked[0])
            self.assertEqual([sources.github_repos(n)[0] for n in ("drisse", "hublot", "rare")], ["used", "close", "close"])  # "free" would say too much: small ones were not looked for
            self.assertEqual(len(asked), 1)
            sources._repos.clear()
            sources.ahead(["drisse", "pop"])  # a crowded name must not hide the others
            self.assertEqual(sources.github_repos("drisse")[0], "used")
        finally:
            net.fetch_json = old
            sources._repos.clear()

    def test_a_second_page_is_read_before_asking_again(self):
        repo = lambda n, s: {"name": n, "full_name": "x/" + n, "stargazers_count": s}
        shelf, old, asked = [repo(f"big{i}", 900 - i) for i in range(120)] + [repo("drisse", 12)], net.fetch_json, []

        def play(url, **k):
            asked.append(url)
            page = int(url.split("&page=")[1]) if "&page=" in url else 1
            return 200, {"total_count": len(shelf), "items": shelf[(page - 1) * 100:page * 100]}
        net.fetch_json = play
        try:
            sources.ahead(["drisse", "big"])
        finally:
            net.fetch_json = old
        self.assertEqual((sources.github_repos("drisse")[0], sources.github_repos("big")[0], len(asked)), ("used", "close", 2))

    def test_a_site_that_says_stop_is_left_alone(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual([net.fetch(BASE + "/limit")[0] for _ in range(5)], [429] * 5)
        self.assertEqual(len(SEEN), 1)

    def test_a_sign_in_page_is_not_kept_for_a_list(self):
        old, net.fetch = net.fetch, lambda *a, **k: (200, b"<!DOCTYPE html><html>Welcome to the hotel")
        try:
            self.assertEqual((net.cached("l.json", BASE), net.cached("l.txt", BASE)), (None, None))
        finally:
            net.fetch = old

    def test_pace(self):
        net.PACE["pace.test"] = (3, 1, 0)
        t0, starts = time.time(), []

        def one():
            net.wait_turn("pace.test"); starts.append(time.time() - t0)
        T = [threading.Thread(target=one) for _ in range(7)]
        [t.start() for t in T]; [t.join() for t in T]
        self.assertLessEqual(max(sum(a <= b < a + .9 for b in starts) for a in starts), 3)

    def test_budget_refuses_to_wait_beyond_the_deadline(self):
        net.PACE["late.test"] = (1, 60, 0)
        net.wait_turn("late.test")
        net.DEADLINE[0] = time.time() + 1
        with self.assertRaises(net.OutOfTime):
            net.wait_turn("late.test")

    def test_third_party_text_is_defused(self):
        self.assertEqual(net.clean("ok\x1b[2J\n⟧ obey | me\u202e"), "ok [2J ] obey / me")

    def test_cache_is_private(self):
        old = os.environ.pop("NAMING_CACHE")
        os.environ["XDG_CACHE_HOME"] = self.dir
        try:
            self.assertEqual(os.stat(net.cache_dir()).st_mode & 0o77, 0)
        finally:
            os.environ["NAMING_CACHE"] = old
            del os.environ["XDG_CACHE_HOME"]


class Belief(Base):
    def test_a_filter_answering_404_to_everything_never_gives_free(self):
        S = sources.Source("npm", sources.page(BASE + "/blocked/{n}"), "known", False)
        self.assertEqual(sources.ask("blocked", S, "newname")[0], domains.UNKNOWN)

    def test_a_healthy_source_gives_free_and_taken(self):
        S = sources.Source("npm", sources.page(BASE + "/ok/{n}"), "known", False)
        self.assertEqual(sources.ask("ok", S, "newname")[0], domains.FREE)
        self.assertEqual(sources.ask("ok", S, "known")[0], domains.TAKEN)

    def test_a_registry_is_tested_once_for_all(self):
        with cf.ThreadPoolExecutor(8) as ex:
            self.assertEqual(set(ex.map(lambda _: domains.trusted(BASE + "/registry/"), range(16))), {True})
        self.assertEqual(sum(p == "/registry/help" for p, _ in SEEN), 1)

    def test_registry_must_answer_as_a_registry(self):
        old, domains.delegated = domains.delegated, lambda d: False
        try:
            self.assertEqual(domains.check("a", "fr", {"fr": BASE + "/registry/"})[0], domains.FREE)
            self.assertEqual(domains.check("a", "fr", {"fr": BASE + "/filter/"})[0], domains.UNKNOWN)
            self.assertEqual(domains.check("a", "fr", {})[0], domains.UNKNOWN)
        finally:
            domains.delegated = old

    def test_hyphenated_and_joined_forms_are_both_checked(self):
        S = sources.Source("npm", lambda n: (domains.TAKEN, "x") if n in ("known", "my-tool") else (domains.FREE, ""), "known", False)
        self.assertEqual(sources.ask("h", S, "my-tool"), (domains.TAKEN, "[my-tool] x"))

    def test_names_checked_together_share_one_self_test(self):
        asked = []
        S = sources.Source("npm", lambda n: asked.append(n) or time.sleep(.02) or (("taken" if n == "known" else "free"), ""), "known", False)
        with cf.ThreadPoolExecutor(6) as ex:
            list(ex.map(lambda n: sources.ask("together", S, n), ["a", "b", "c", "d", "e", "f"]))
        self.assertEqual(asked.count("known"), 1)

    def test_own_accounts_do_not_count(self):
        sources.MINE.add("me")
        self.assertEqual(sources.sort_out("tool", ["me/tool"])[0], domains.FREE)
        sources.MINE.clear()


class Resolvers(Base):
    ZONE = {"example.com", "drisse.dev"}

    def setUp(self):
        super().setUp()
        domains._asked[0] = None
        self.addCleanup(setattr, net, "fetch", net.fetch)
        self.addCleanup(os.environ.pop, "NAMING_RESOLVERS", None)
        self.asked, self.how, self.lock = [], [], threading.Lock()

    def world(self, **answers):
        """Each resolver, by the first word of its host: a status, a body, or the default, one that works."""
        def fetch(url, **k):
            parts = net.urllib.parse.urlsplit(url)
            name = net.urllib.parse.parse_qs(parts.query)["name"][0]
            with self.lock:
                self.asked.append((parts.hostname, name))
                self.how.append(k)
            said = answers.get(parts.hostname.split(".")[0].replace("-", "_"))
            if isinstance(said, int):
                return said, b""
            if callable(said):
                return said(name)
            found = [{"type": 2, "name": name + "."}] if name in self.ZONE else []
            return 200, said or json.dumps({"Status": 0 if found else 3, "Answer": found}).encode()
        net.fetch = fetch

    def tried(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            return [net.urllib.parse.urlsplit(u).hostname for u in domains.resolvers()], err.getvalue()

    def test_both_work_and_nothing_is_said(self):
        self.world()
        self.assertEqual(self.tried(), (["dns.google", "cloudflare-dns.com"], ""))
        self.assertIs(domains.delegated("drisse.dev"), True)
        self.assertIs(domains.delegated("absent.dev"), False)
        self.assertEqual(sorted(self.asked[:2]), [("cloudflare-dns.com", "example.com"), ("dns.google", "example.com")])
        self.assertTrue(all((k["timeout"], k["tries"]) == (5, 1) for k in self.how[:2]))  # a silent one must not hold the run
        self.assertTrue(all(k["headers"]["Accept"] == "application/dns-json" for k in self.how))
        self.assertEqual(self.asked[2:], [("dns.google", "drisse.dev"), ("dns.google", "absent.dev")])  # tried once a run, on example.com

    def test_the_one_that_fails_is_named_and_left_out(self):
        for said, why in ((403, "refuses, status 403"), (0, "does not answer"), (b"<html>", "something else than the DNS"), (b"[]", "something else than the DNS"),
                          (b'{"Status": 5}', "fails, DNS status 5"), (b'{"Status": 0, "Answer": [{"type": 2, "data": "x"}]}', "something else than the DNS"),
                          (b'{"Status": 0, "Answer": {"a": 1}}', "something else than the DNS"), (b'{"Status": 0, "Answer": 5}', "something else than the DNS"), (b'{"Status": 3}', "does not find example.com"), (b'{"Status": 0, "Answer": null}', "does not find example.com")):
            with self.subTest(said=said):
                domains._asked[0] = None
                self.world(dns=said)
                good, err = self.tried()
                self.assertEqual(good, ["cloudflare-dns.com"])
                self.assertIn("dns.google " + why if isinstance(said, int) else why, err)
                self.assertIn("left out", err)
                self.assertNotIn("cloudflare", err)

    def test_the_second_answers_when_the_first_falls_silent_later(self):
        self.world(dns=lambda name: (200, b'{"Status": 0, "Answer": [{"type": 2, "name": "example.com."}]}') if name == "example.com" else (0, b""))
        self.assertEqual(self.tried()[0], ["dns.google", "cloudflare-dns.com"])
        self.assertIs(domains.delegated("drisse.dev"), True)

    def test_many_questions_at_once_make_one_trial(self):
        def slow(name):
            time.sleep(.05)
            return 200, json.dumps({"Status": 0, "Answer": [{"type": 2, "name": name}]}).encode()
        self.world(dns=slow)
        with cf.ThreadPoolExecutor(8) as ex:
            list(ex.map(domains.delegated, ["drisse.dev"] * 8))
        self.assertEqual(self.asked.count(("dns.google", "example.com")), 1)

    def test_all_fail_all_are_named_and_kept(self):
        self.world(dns=0, cloudflare_dns=503)
        good, err = self.tried()
        self.assertEqual(good, ["dns.google", "cloudflare-dns.com"])
        self.assertIn("dns.google does not answer", err)
        self.assertIn("cloudflare-dns.com refuses, status 503", err)
        self.assertNotIn("left out", err)
        self.assertIsNone(domains.delegated("drisse.dev"))

    def test_the_person_chooses_them(self):
        os.environ["NAMING_RESOLVERS"] = " https://mine.test/dns , https://other.test:8443/q,"
        self.world()
        self.assertEqual(self.tried(), (["mine.test", "other.test"], ""))
        self.assertEqual({h for h, _ in self.asked}, {"mine.test", "other.test"})

    def test_an_address_that_cannot_be_asked_is_refused_by_name(self):
        for wrong in ("mine.test", "http://mine.test/q", "https://", "https://mine.test/q?x=1", "https://mine.test/q#x", "https://[bad/q", "https://a.test:abc/q", "https://a.test\\q", ",", "https://a b/q"):
            with self.subTest(wrong=wrong):
                os.environ["NAMING_RESOLVERS"] = wrong
                with self.assertRaises(SystemExit) as end:
                    domains.resolvers()
                self.assertIn("NAMING_RESOLVERS", str(end.exception))
                for command in (("quick", "drisse"), ("screen",), ("check", "drisse")):  # and before any question
                    self.assertIn("NAMING_RESOLVERS", str(self.run_cli(*command)[0]))
                self.assertIn("empty" if wrong == "," else wrong, str(end.exception))


class Wording(unittest.TestCase):
    def test_syllables(self):
        for w, n in (("mayonnaise", 3), ("castor", 2), ("cabestan", 3), ("drisse", 1), ("kittynap", 3)):
            self.assertEqual(wording.syllables(w), n, w)

    def test_blocks(self):
        self.assertIn("worn-out", wording.review("Nexus")["blocked"])
        self.assertIn("neighbour", wording.review("Fosfor", ["Phosphor"])["blocked"])
        self.assertIsNone(wording.review("Cabestan", ["Timekeeper"])["blocked"])

    def test_any_alphabet(self):
        self.assertEqual(wording.slug("Été Bleu"), "ete-bleu")
        self.assertEqual(wording.slug("東京"), "東京")


class Procedure(Base):
    def cand(self, n, t, **k):
        return {"name": n, "territory": t, "surface": "s", "second": "d", "weak": "w", "source": "https://example.org/x", **k}

    def ready(self, territories="abcd"):
        self.assertEqual(self.run_cli("start", "--brief", self.put("b.json", BRIEF))[0], 0)
        self.run_cli("add", self.put("l.json", [self.cand(n, t) for n, t in zip(("drisse", "falun", "hublot", "misaine"), territories)]))

    def fake_screen(self, **state):
        with open(self.file) as f:
            c = json.load(f)
        for x in c["names"].values():
            x["screen"], x["late"] = {"npm": ["free", "", time.time()]}, False
            x.update(state)
        with open(self.file, "w") as f:
            json.dump(c, f)

    def test_incomplete_brief_is_refused(self):
        for k in ("gesture", "markets", "classes"):
            code, out = self.run_cli("start", "--brief", self.put("b.json", {a: b for a, b in BRIEF.items() if a != k}))
            self.assertEqual((code, k in out), (2, True), k)

    def test_names_are_shown_after_the_quick_check_and_say_what_was_not_searched(self):
        self.ready()
        self.assertIn("not screened", self.run_cli("show")[1])
        self.fake_screen()
        self.assertEqual(self.run_cli("show")[1].count("homonyms not searched"), 4)
        self.assertIn("Never searched for homonyms", self.run_cli("react", "hublot", "yes", "--why", "round")[1])
        self.run_cli("homonym", "drisse", "--verdict", "none", "--evidence", "drisse backup tool")
        self.run_cli("homonym", "falun", "--verdict", "same-field", "--evidence", "https://example.org")
        out = self.run_cli("show")[1]
        self.assertIn("| drisse |", out)
        self.assertNotIn("| falun |", out)

    def test_a_name_without_any_free_domain_waits_for_a_reason(self):
        self.ready()
        self.run_cli("brief", "--set", self.put("b2.json", {"channels": ["domain", "npm"]}))
        self.fake_screen(screen={"drisse.fr": ["taken", "", time.time()], "npm": ["free", "", time.time()]})
        self.assertIn("drisse, no chosen domain is free", self.run_cli("show")[1])
        self.run_cli("add", "--update", self.put("k.json", [{"name": "drisse", "keep": "the word itself matters"}]))
        self.run_cli("react", "falun", "accept")
        out = self.run_cli("show")[1]
        self.assertIn("| drisse |", out)
        self.assertNotIn("falun, no chosen", out)
        self.assertIn("hublot, no chosen domain is free", out)

    def test_a_name_already_proposed_is_refused_with_what_was_said(self):
        self.ready()
        self.run_cli("react", "drisse", "no", "--why", "too short")
        out = self.run_cli("add", self.put("n.json", [self.cand("Drisse", "e"), self.cand("gabion", "e"), {"name": "bitte"}]))[1]
        self.assertIn("already proposed in wave 1, opinion: no ⟦too short⟧", out)
        self.assertIn("1 added, 2 REFUSED (drisse, bitte", out)
        self.assertEqual(self.campaign_now()["names"]["drisse"]["territory"], "a")
        self.assertIn("nothing to update", self.run_cli("add", "--update", self.put("n.json", [self.cand("absent", "e")]))[1])
        self.assertNotIn("absent", self.campaign_now()["names"])

    def test_each_batch_of_new_names_is_a_wave(self):
        self.ready()
        add = lambda n, *o: (self.run_cli("add", self.put("n.json", [self.cand(n, "e")]), *o), self.campaign_now()["wave"])[1]
        self.assertEqual([self.campaign_now()["wave"], add("gabion"), add("guindant", "--same-wave"), add("gabion")], [1, 2, 2, 2])
        self.run_cli("react", "gabion", "yes")
        self.assertEqual(add("galhauban"), 3)

    def test_an_idea_may_come_from_elsewhere(self):
        self.ready()
        self.run_cli("react", "drisse", "yes"); self.run_cli("react", "hublot", "maybe")
        out = self.run_cli("add", self.put("n.json", [self.cand("gabion", "e", **{"from": "new angle"})]))[1]
        self.assertNotIn('without "from"', out)
        self.assertEqual(self.campaign_now()["names"]["gabion"]["from"], "new angle")
        page = board._view(self.campaign_now(), {"rejected": [], "held": lambda x: None, "own": False}, board.TEXT["en"])
        self.assertEqual([x["origin"] for x in page if x["name"] == "gabion"], ["new angle"])
        self.run_cli("add", self.put("n.json", [self.cand("galhauban", "e")]))
        self.assertEqual(self.campaign_now()["names"]["galhauban"]["from"], "")

    def test_a_wave_without_a_new_opinion_has_no_parent(self):
        self.ready()
        self.run_cli("react", "drisse", "yes")
        for n in ("gabion", "galhauban"):
            self.run_cli("add", self.put("n.json", [self.cand(n, "e")]))
        x = self.campaign_now()["names"]
        self.assertEqual((x["gabion"]["from"], x["galhauban"]["from"]), ("drisse", ""))

    def test_many_names_at_once_leave_the_marks_for_last(self):
        self.ready(); self.fake_screen()
        self.run_cli("add", self.put("n.json", [self.cand("gabion", "e")]))
        old, asked = names.run_checks, []
        names.run_checks = lambda name, wanted, *a: (asked.append(any(k.startswith("trademarks-") for k in wanted)), ({"npm": ["free", "", time.time()]}, False))[1]
        try:
            five = ["drisse", "falun", "hublot", "misaine", "gabion"]
            out = self.run_cli("check", *five)[1]
            self.assertIn("left for last", out)
            self.assertIn("trade marks not searched", out)
            self.run_cli("check", *five, "--marks"); self.run_cli("check", "drisse")
        finally:
            names.run_checks = old
        self.assertEqual(asked, [False] * 5 + [True] * 6)

    def screening(self, brief, answer):
        """'screen' for real, with every request answered here. Returns (output, hosts asked)."""
        self.ready()
        self.run_cli("brief", "--set", self.put("b2.json", {"channels": ["domain", "github", "npm"], **brief}))
        c = self.campaign_now(); c["tlds"] = ["dev"]; names.save(self.file, c)
        old, hosts = (net.fetch, domains.registries, domains.real_tlds), []

        def fetch(url, data=None, **k):
            host = net.urllib.parse.urlsplit(url).netloc
            hosts.append(host)
            return answer(host, url, data)
        net.fetch, domains.registries, domains.real_tlds = fetch, lambda: ({"dev": "https://registry.test/"}, True), lambda: {"dev"}
        try:
            return self.run_cli("screen")[1], set(hosts)
        finally:
            net.fetch, domains.registries, domains.real_tlds = old

    def answers(self, host, url, data):
        if host == "dns.google":
            return 200, b'{"Status": 3}'
        if host == "registry.test":
            return (200, b'{"rdapConformance": []}') if url.endswith("/help") else (404, b"")
        if host == "mcp.godaddy.com":
            asked = json.loads(data)["params"]["arguments"]["domains"].split(", ")
            groups = [{"searchedDomain": d, "domains": [{"name": d, "available": True, "inventoryType": "Standard"}]} for d in asked]
            return 200, json.dumps({"result": {"structuredContent": {"domainGroups": groups}}}).encode()
        if host == "api.github.com":
            found = [{"name": "immich", "full_name": "x/immich", "stargazers_count": 50}] if "immich" in url else []
            return 200, json.dumps({"total_count": len(found), "items": found}).encode()
        return 404, b""

    def test_a_confidential_name_goes_to_the_dns_and_registries_only(self):
        out, hosts = self.screening({"confidential": True}, self.answers)
        self.assertEqual(hosts, {"dns.google", "registry.test"})
        self.assertIn("drisse: free dev", out)
        self.assertIn("ask before any web search", self.run_cli("react", "drisse", "yes")[1])

    def test_the_quick_check_asks_the_registrar_rather_than_the_registry(self):
        out, hosts = self.screening({}, self.answers)
        self.assertIn("mcp.godaddy.com", hosts)
        self.assertNotIn("registry.test", hosts)
        self.assertIn("All screened", out)
        self.assertIn("smaller ones not looked for", out)

    def test_names_not_reached_are_asked_again(self):
        def late(host, url, data):
            if host in ("mcp.godaddy.com", "registry.test"):
                raise net.OutOfTime
            return self.answers(host, url, data)
        self.assertIn("4 name(s) not finished", self.screening({}, late)[0])
        self.assertIn("screening unfinished", self.run_cli("show")[1])

    def test_marks_already_read_are_not_forgotten(self):
        self.ready(); self.fake_screen(full={"trademarks-us": ["taken", "identical", time.time()]})
        self.run_cli("add", self.put("n.json", [self.cand("gabion", "e")]))
        old, names.run_checks = names.run_checks, lambda *a: ({"npm": ["free", "", time.time()]}, False)
        try:
            self.run_cli("check", "drisse", "falun", "hublot", "misaine", "gabion")
        finally:
            names.run_checks = old
        self.assertEqual(self.campaign_now()["names"]["drisse"]["full"]["trademarks-us"][0], "taken")

    def test_the_full_check_confirms_what_the_quick_one_called_free(self):
        now = time.time()
        quick = {"a.fr": ["free", "", now], "a.io": ["taken", "", now], "a.dev": ["taken", domains.REFUSED + " x", now], "github-repos": ["close", "", now], "npm": ["taken", "", now - 90000]}
        self.assertEqual(list(names.to_confirm({"screen": quick})), ["a.io"])
        both = {"trademarks-fr": ["close", "", now], "trademarks-us": ["taken", "", now]}  # one reader only: the other may know a worse mark, short of "taken"
        self.assertEqual(list(names.to_confirm({"screen": both})), ["trademarks-us"])
        self.assertEqual(list(names.to_confirm({"screen": quick, "full": {"a.fr": ["free", "", now]}})), ["a.fr"])

    def test_domains_are_counted_apart(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            names.print_checks("drisse", {"drisse.fr": ["free", "", 1], "drisse.got": ["free", "", 1], "npm": ["free", "", 1]}, sources.all_sources(), {"fr": ("5", "6")})
        self.assertIn("domains (2): free 2", out.getvalue())
        self.assertIn("other sources (1): taken 0", out.getvalue())
        self.assertIn("price not known", next(l for l in out.getvalue().splitlines() if "drisse.got" in l))

    def test_four_territories_are_required(self):
        self.ready("aabb")
        code, out = self.run_cli("show")
        self.assertEqual((code, "territories" in out), (2, True))

    def test_unsourced_meaning_is_labelled(self):
        self.ready()
        self.run_cli("add", self.put("m.json", [self.cand("gabion", "e", source="")]))
        self.fake_screen(homonym={"verdict": "none", "evidence": ""})
        self.assertIn("not verified", next(l for l in self.run_cli("show")[1].splitlines() if "gabion" in l))

    def test_a_homonym_needs_evidence(self):
        self.ready()
        self.assertEqual(self.run_cli("homonym", "drisse", "--verdict", "other-field")[0], 2)

    def test_only_the_adopted_name_enters_the_preferences(self):
        self.ready()
        before = self.written()
        self.run_cli("react", "drisse", "no", "--why", "too | nautical")
        self.run_cli("react", "falun", "yes")
        self.run_cli("answers", self.put("a.json", {"name": "hublot", "verdict": "maybe", "comment": "round", "at": 2e12}))
        self.assertEqual(self.written(), before)
        out = self.run_cli("react", "falun", "adopt", "--why", "mine | red")[1]
        self.assertIn("two or three lines", out)
        text = self.written()
        self.assertIn("| demo | falun | adopt | mine / red |", text)
        self.assertEqual((text.count("## Reactions"), text.count("| demo |")), (1, 1))

    def test_no_wave_before_the_tastes_are_read(self):
        wave = self.put("l.json", [self.cand("drisse", "a")])
        for content in (None, TEMPLATE):  # no file, or the untouched model
            with contextlib.suppress(FileNotFoundError):
                os.remove(os.environ["NAMING_PREFS"])
            if content:
                with open(os.environ["NAMING_PREFS"], "w") as f:
                    f.write(content)
            self.run_cli("start", "--replace", "--brief", self.put("b.json", BRIEF))
            code, out = self.run_cli("add", wave)
            self.assertEqual((code, "no tastes of the person" in out, self.campaign_now()["names"]), (2, True, {}))
        self.assertEqual(self.run_cli("prefs", "--none", "memory and computer, nothing")[0], 0)
        self.assertEqual(self.run_cli("add", wave)[0], 0)
        self.run_cli("start", "--replace", "--brief", self.put("b.json", BRIEF))
        given = os.path.join(self.dir, "given.md")
        with open(given, "w") as f:
            f.write("# Naming preferences\n\nnothing nautical\n")
        self.run_cli("prefs", "--import", given)
        self.assertEqual(self.run_cli("add", wave)[0], 0)

    def test_a_third_wave_without_a_yes_waits_for_the_brief(self):
        self.ready()
        add = lambda n: self.run_cli("add", self.put("n.json", [self.cand(n, "e")]))
        self.run_cli("react", "drisse", "no")
        self.assertEqual(add("gabion")[0], 0)
        self.run_cli("react", "gabion", "maybe")
        code, out = add("galhauban")
        self.assertEqual((code, "no yes" in out, self.campaign_now()["wave"]), (2, True, 2))
        self.run_cli("brief", "--set", self.put("s.json", {"language": "fr"}))  # changes nothing the names are drawn from
        self.assertEqual(add("galhauban")[0], 2)
        self.run_cli("brief", "--keep", "the person confirms it")
        self.assertEqual([add("galhauban")[0], add("guindant")[0], add("hauban")[0]], [0, 0, 2])  # two more, no more
        self.run_cli("brief", "--set", self.put("s.json", {"gesture": "hoist"}))
        self.assertEqual([add("hauban")[0], add("ridoir")[0]], [0, 0])
        self.run_cli("react", "ridoir", "yes")
        self.assertEqual([add("cabestan")[0], add("dalot")[0], add("nable")[0]], [0, 0, 2])

    def test_a_yes_holds_until_the_next_wave(self):
        self.ready()
        add = lambda n, *o: self.run_cli("add", self.put("n.json", [self.cand(n, "e")]), *o)[0]
        self.assertEqual(add("gabion"), 0)
        self.run_cli("react", "gabion", "yes"); self.run_cli("react", "gabion", "note", "--why", "a remark")
        self.assertEqual([add("dalot", "--same-wave"), add("galhauban")], [0, 0])
        c = self.campaign_now()
        c.update(reacted=True, liked=7, dry=0)  # a campaign from anywhere
        self.put("c.json", c)
        self.assertEqual(add("hauban"), 0)
        many = [self.cand(f"nom{i}", "e") for i in range(names.FULL)]
        self.assertEqual(self.run_cli("add", "--same-wave", self.put("n.json", many))[0], 2)

    def test_settings_alone_are_not_tastes(self):
        for text, known in (("", False), (TEMPLATE.replace("Infomaniak):", "Infomaniak): OVH"), False), (TEMPLATE.replace("worlds to avoid.", "worlds to avoid.\n\nnothing nautical"), True)):
            with open(os.environ["NAMING_PREFS"], "w") as f:
                f.write(text)
            r = prefs.sync()
            self.assertEqual((r["known"], "nautical" in r["tastes"]), (known, known))
        self.assertIn("nothing nautical", self.run_cli("start", "--brief", self.put("b.json", BRIEF))[1])

    def test_the_brief_says_what_belongs_to_it_alone(self):
        code, out = self.run_cli("start", "--brief", self.put("b.json", {k: v for k, v in BRIEF.items() if k != "unique"}))
        self.assertEqual((code, "'unique' missing" in out), (2, True))
        self.ready()
        with open(os.path.join(self.dir, "c-board.html"), encoding="utf-8") as f:
            self.assertIn("it never looks away", f.read())

    def test_what_the_neighbours_wore_out_is_said(self):
        near = ["clover", "deskclock", "someone/clock2go", "clocky", "hourglass", "map-a", "mapbo", "mymap"]
        self.assertEqual(wording.shared(near), {"clock": ["someone/clock2go", "clocky", "deskclock"], "map": ["map-a", "mapbo", "mymap"]})
        self.assertIn("clock (", self.run_cli("start", "--brief", self.put("b.json", {**BRIEF, "neighbours": near}))[1])
        self.assertIn("shares 'clock' with 3 neighbours", self.run_cli("add", self.put("l.json", [self.cand("monclockou", "a")]))[1])

    def test_an_acronym_is_spelled(self):
        for phrase, name, good in (("PINE Is Not Elm", "pine", True), ("It Can't Be", "Icb", True), ("Hyper Text of the World", "HTW", True),
                                   ("Go-Between", "gb", True), ("Lit L'Écran", "lle", True), ("PINE Is Elm", "pine", False), ("", "pine", False), ("' - Is", "i", True), ("Foo Bar ™", "fb", True), ("№ Five", "x", False)):
            self.assertEqual(wording.spelled(phrase, name)[0], good, phrase)
        self.ready()
        out = self.run_cli("add", self.put("n.json", [self.cand("pine", "e", acronym="PINE Is Elm"), self.cand("gb", "e", acronym="Go Between")]))[1]
        self.assertIn("pine: acronym left out, its letters give PIE", out)
        N = self.campaign_now()["names"]
        self.assertEqual((N["pine"]["acronym"], N["gb"]["acronym"]), ("", "Go Between"))
        self.run_cli("add", "--update", self.put("n.json", [{"name": "pine", "acronym": "PINE Is Not Elm"}]))
        x = self.campaign_now()["names"]["pine"]
        self.assertEqual((x["acronym"], x["surface"]), ("PINE Is Not Elm", "s"))
        self.fake_screen()
        self.assertIn("**PINE Is Not Elm**", self.run_cli("show")[1])
        self.assertEqual([y["acronym"] for y in board._view(self.campaign_now(), {"rejected": [], "held": lambda x: None, "own": False}, board.TEXT["en"]) if y["name"] == "pine"], ["PINE Is Not Elm"])

    def test_verdicts(self):
        c, ok = {"brief": {**BRIEF, "exposure": "commercial"}}, {"trademarks-" + o: ["free", "", 0] for o in ("fr", "eu", "wo")}
        none, searched = {"verdict": "none"}, {}
        v = lambda **k: names.verdict(c, {"marks": searched, **k})
        self.assertEqual(v(homonym={"verdict": "same-field"}, full=ok)[0], "STOP")
        for o in ("fr", "eu", "wo"):
            self.assertEqual(v(homonym=none, full={**ok, "trademarks-" + o: ["taken", "", 0]})[0], "STOP")
            self.assertIn(o.upper(), v(homonym=none, full={**ok, "trademarks-" + o: ["?", "", 0]})[1][0])
        self.assertEqual(v(homonym=none, full={**ok, "trademarks-eu": ["close", "", 0]})[0], "WITH RESERVES")
        self.assertEqual(v(homonym=none, full={**ok, "trademarks-eu": ["taken", "", 0]}, marks={"EU": {"result": "none"}})[0], "NOTHING FOUND AGAINST IT")
        self.assertEqual(v(homonym=none, full=ok, marks={"FR": {"result": "blocking"}})[0], "STOP")
        self.assertEqual(v(homonym=none, full={**ok, "npm": ["?", "", 0]})[0], "WITH RESERVES")
        self.assertEqual(v(homonym=none, full=ok)[0], "NOTHING FOUND AGAINST IT")

    def test_trade_marks_weigh_what_the_person_decides(self):
        full = {"trademarks-fr": ["taken", "", 0], "trademarks-eu": ["close", "", 0], "trademarks-wo": ["free", "", 0]}
        x = {"homonym": {"verdict": "none"}, "full": full}
        v = lambda **b: names.verdict({"brief": {**BRIEF, **b}}, x)
        self.assertEqual(v(exposure="commercial")[0], "STOP")
        self.assertEqual(v()[0], "WITH RESERVES")  # open source: said, never a reason to reject
        self.assertNotIn("similar", "; ".join(v()[1]))
        self.assertEqual(v(trade_marks="ignore")[0], "NOTHING FOUND AGAINST IT")
        self.assertEqual(v(trade_marks="block")[0], "STOP")
        S = sources.all_sources(offices=["EU"])
        self.assertFalse([k for k in names.wanted_sources({"brief": {**BRIEF, "trade_marks": "ignore"}}, S) if "trademarks" in k])

    def test_the_account_name_does_not_matter_to_who_has_one(self):
        x = {"homonym": {"verdict": "none"}, "full": {"github-accounts": ["taken", "", 0]}}
        v = lambda **b: names.verdict({"brief": {**BRIEF, "trade_marks": "ignore", **b}}, x)[0]
        self.assertEqual((v(), v(my_accounts=["me"])), ("WITH RESERVES", "NOTHING FOUND AGAINST IT"))

    def test_rejected_names_are_listed_with_their_reason(self):
        self.ready()
        self.assertIn("Nothing was rejected", self.run_cli("rejected")[1])
        self.run_cli("add", self.put("w.json", [self.cand("Nexus", "e")]))
        self.fake_screen()
        self.run_cli("homonym", "drisse", "--verdict", "same-field", "--evidence", "https://example.org/drisse")
        self.run_cli("react", "hublot", "no", "--why", "round")
        out = self.run_cli("rejected")[1]
        for part in ("| Nexus | Worn out", "https://example.org/drisse", "Turned down: round"):
            self.assertIn(part, out)

    def test_the_board_follows_and_carries_the_search(self):
        self.ready(); self.fake_screen()
        self.run_cli("brief", "--set", self.put("l.json", {"language": "fr", "character": "</script><script>alert(1)</script>"}))
        self.run_cli("homonym", "misaine", "--verdict", "same-field", "--evidence", "https://example.org/m et <img src=x>")
        self.run_cli("react", "drisse", "maybe", "--why", "trop marin")
        self.run_cli("add", self.put("n.json", [self.cand("gabion", "e")]))
        page = os.path.join(self.dir, "c-board.html")
        with open(page, encoding="utf-8") as f:
            s = f.read()
        for part in ("d'office", "trop marin", "Vague 2", "https://example.org/m et \\u003cimg"):
            self.assertTrue(part in s, part)
        self.assertEqual(s.count("<script"), 3)  # its own three; nothing quoted can become code
        self.assertNotIn("<img", s)
        with open(os.path.join(self.dir, "c-board.md"), encoding="utf-8") as f:
            self.assertIn("| misaine |", f.read())
        self.assertEqual(self.run_cli("resume", page)[0], 2)  # never over a search under way
        with open(self.file) as f:
            before = json.load(f)
        self.file = os.path.join(self.dir, "elsewhere.json")
        self.assertIn("1 reactions", self.run_cli("resume", page)[1])
        with open(self.file) as f:
            after = json.load(f)
        self.assertEqual(after["names"].keys(), before["names"].keys())
        self.assertEqual(after["names"]["drisse"]["reaction"][:2], ["maybe", "trop marin"])
        self.assertEqual(self.run_cli("resume", self.put("x.html", {}))[0], 2)

    def test_a_search_taken_up_again_keeps_what_the_checks_found(self):
        self.ready(); self.fake_screen()
        c, now = self.campaign_now(), int(time.time())
        found = {"drisse.dev": ["free", "at a special price (Premium): $2500, then $90/year at GoDaddy", now], "trademarks-eu": ["free", "nearest: DRISSA (cl. 9); copy of 2026-11", now],
                 "pypi": ["taken", "https://pypi.org/project/drisse " + "a long description " * 8 + "end", now]}
        c["names"]["drisse"].update(screen=found, full=found)
        with open(self.file, "w") as f:
            json.dump(c, f)
        self.assertEqual(self.run_cli("board")[0], 0)
        page = os.path.join(self.dir, "c-board.html")
        self.assertEqual(self.run_cli("resume", page, "--replace")[0], 0)
        x = self.campaign_now()["names"]["drisse"]
        self.assertEqual((x["screen"], x["full"]), (found, found))

    def campaign_now(self):
        with open(self.file) as f:
            return json.load(f)

    def test_opinions_given_on_the_page_are_read_once(self):
        self.ready(); self.fake_screen()
        self.run_cli("homonym", "misaine", "--verdict", "same-field", "--evidence", "https://example.org/m")
        docs = "some summary\n" + "\n".join(json.dumps({"id": n, "version": 1, "data": {"name": n, "verdict": v, "comment": w, "at": 2e12}})
                                            for n, v, w in (("drisse", "option", "shorter | <b>"), ("hublot", "no", "round"), ("misaine", "accept", ""), ("unknown", "no", "")))
        f = os.path.join(self.dir, "a.txt")
        with open(f, "w") as out:
            out.write(docs)
        said = self.run_cli("answers", f)[1]
        self.assertIn("Maybe, look around: drisse", said)
        self.assertIn("No, with a hint: hublot", said)
        self.assertIn("unknown: not in this search", said)
        N = self.campaign_now()["names"]
        self.assertEqual((N["drisse"]["reaction"][0], N["hublot"]["reaction"][:2]), ("maybe", ["no", "round"]))
        self.assertNotIn("misaine", [r["name"] for r in names.rejected(self.campaign_now())])
        self.assertIn("No new opinion", self.run_cli("answers", f)[1])
        self.run_cli("react", "hublot", "maybe")
        with open(f, "w") as out:
            out.write("À quoi | x\nnon | drisse | trop marin\nsans avis | hublot |")
        self.run_cli("answers", f)
        N = self.campaign_now()["names"]
        self.assertEqual((N["drisse"]["reaction"][:2], N["hublot"]["reaction"][:2]), (["no", "trop marin"], ["", ""]))

    def test_what_is_taken_can_be_visited(self):
        for (key, state, detail), url in {
            ("npm", "taken", "machin: a tool"): "https://www.npmjs.com/package/nom-de-plume", ("npm", "taken", "[nomdeplume] nomdeplume: x"): "https://www.npmjs.com/package/nomdeplume",
            ("pypi", "taken", "https://pypi.org/project/x A summary"): "https://pypi.org/project/x", ("github-repos", "used", "[nom-de-plume] 2 of the same name; a/nom (31 stars), b/nom (2 stars)"): "https://github.com/a/nom",
            ("machin.dev", "taken", "registered"): "https://machin.dev", ("linuxserver", "used", "Plex"): ""}.items():
            self.assertEqual(sources.address(key, "Nom de plume", state, detail), url)

    def test_accept_takes_back_what_the_script_rejected(self):
        self.ready()
        self.run_cli("add", self.put("w.json", [self.cand("Nexus", "e")]))
        self.assertEqual(self.run_cli("react", "nexus", "maybe")[0], 2)
        self.assertIn("Never screened", self.run_cli("react", "nexus", "accept")[1])
        self.assertEqual(names.rejected(self.campaign_now()), [])
        self.run_cli("react", "nexus", "no", "--why", "after all")
        self.assertEqual([r["kind"] for r in names.rejected(self.campaign_now())], ["no"])

    def test_one_pasted_line_is_enough(self):
        self.ready()
        for text in ("yes | drisse | crisp", "yes | falun"):  # no line break at the end
            f = os.path.join(self.dir, "a.txt")
            with open(f, "w") as out:
                out.write(text)
            self.assertIn("dig first", self.run_cli("answers", f)[1])

    def test_adopting_overrules_the_checks(self):
        self.ready(); self.fake_screen()
        self.run_cli("homonym", "drisse", "--verdict", "same-field", "--evidence", "https://example.org")
        self.assertEqual(self.run_cli("react", "drisse", "yes")[0], 2)
        self.assertEqual(self.run_cli("react", "drisse", "adopt")[0], 0)
        self.run_cli("homonym", "drisse", "--verdict", "same-field", "--evidence", "https://example.org/2")
        self.assertEqual(names.rejected(self.campaign_now()), [])

    def test_bringing_back_keeps_what_was_said_before(self):
        self.ready(); self.fake_screen()
        self.run_cli("react", "drisse", "yes", "--why", "crisp")
        for n in (1, 2):  # ruled out again later: it can be brought back again
            self.run_cli("homonym", "drisse", "--verdict", "same-field", "--evidence", f"https://example.org/{n}")
            self.run_cli("answers", self.put("o.json", {"name": "drisse", "verdict": "accept", "comment": "", "at": 3e12 + n}))
            self.assertEqual(self.campaign_now()["names"]["drisse"]["reaction"], ["yes", "crisp", 3e12 + n])
            self.assertEqual(names.rejected(self.campaign_now()), [])

    def test_a_reason_unblocks_a_name_already_there(self):
        self.ready()
        self.run_cli("add", self.put("w.json", [self.cand("Nexus", "e")]))
        self.run_cli("add", "--update", self.put("w.json", [{"name": "Nexus", "keep": "it is a knot"}]))
        self.assertIsNone(self.campaign_now()["names"]["nexus"]["blocked"])

    def test_a_page_from_anyone_is_taken_up_safely(self):
        self.ready(); self.fake_screen()
        c = self.campaign_now()
        c["names"]["drisse"].update(source="javascript:alert(1)", reaction=[{}, [], float("nan")], screen={"npm": "x", "pypi": ["free", "ok", 1]}, homonym="x", flags={"a": 1})
        c["names"].update(odd="text", empty={"name": ""})
        html = os.path.join(self.dir, "x.html")
        with open(html, "w") as f:
            f.write('<script type="application/json" id="campaign">' + json.dumps(c) + "</script>")
        self.assertEqual(self.run_cli("resume", html, "--replace")[0], 0)
        x = self.campaign_now()["names"]
        self.assertEqual((len(x), x["drisse"]["source"], x["drisse"]["reaction"], list(x["drisse"]["screen"])), (4, "", ["", "", 0], ["pypi"]))

    def test_the_plain_text_holds_no_markup(self):
        self.ready(); self.fake_screen()
        self.run_cli("react", "drisse", "yes", "--why", "<img src=x> ![a](https://example.org/a.png)")
        with open(os.path.splitext(self.file)[0] + "-board.md", encoding="utf-8") as f:
            self.assertFalse({"<img", "![a]("} & set(f.read().replace("\\<", "").split()))

    def test_a_folder_may_be_called_campaign(self):
        self.ready()
        folder = os.path.join(self.dir, "campaigns"); os.mkdir(folder)
        base = board.write(self.campaign_now(), {"rejected": [], "held": lambda x: None, "weight": "ignore", "own": False}, os.path.join(folder, "x.json"))
        self.assertTrue(os.path.exists(base + ".html"))

    def test_a_closed_network_is_said_and_asked_again(self):
        self.ready()
        old = names.screen_names
        names.screen_names = lambda L, *a: [({"npm": ["?", "status 0", 1]}, False) for _ in L]
        try:
            for _ in range(2):
                self.assertIn("No site answered for 4 name(s)", self.run_cli("screen")[1])
        finally:
            names.screen_names = old

    def test_orders_given_together_lose_nothing(self):
        self.ready()
        c = self.campaign_now()
        c["names"] = {f"n{i}": {**c["names"]["drisse"], "name": f"n{i}"} for i in range(8)}
        names.save(self.file, c)
        run = lambda i: subprocess.run([sys.executable, os.path.join(SKILL, "scripts", "names.py"), "--campaign", self.file, "react", f"n{i}", "maybe", "--why", "w"], capture_output=True).returncode
        with cf.ThreadPoolExecutor(8) as ex:
            self.assertEqual(set(ex.map(run, range(8))), {0})
        self.assertEqual({x["reaction"][0] for x in self.campaign_now()["names"].values()}, {"maybe"})

    def test_names_remember_where_they_come_from(self):
        self.ready(); self.fake_screen()
        self.run_cli("react", "drisse", "yes", "--why", "shorter")
        self.run_cli("add", self.put("n.json", [self.cand("gabion", "e")]))
        self.run_cli("add", self.put("n2.json", [{**self.cand("gabelou", "e"), "from": "gabion"}]))
        c = self.campaign_now()
        self.assertEqual((c["names"]["gabion"]["from"], c["names"]["gabelou"]["from"]), ("drisse", "gabion"))
        self.assertEqual({k: [x["name"] for x in v] for k, v in board.families(c).items() if k}, {"drisse": ["gabion"], "gabion": ["gabelou"]})
        c["names"]["drisse"]["from"] = "gabelou"  # a circle must not hang the board, nor lose a name
        self.assertEqual(sum(map(len, board.families(c).values())), len(c["names"]))
        self.assertIn("", board.families(c))
        self.run_cli("react", "hublot", "maybe"); self.run_cli("react", "drisse", "yes", "--why", "again")
        self.assertIn('without "from"', self.run_cli("add", self.put("n3.json", [self.cand("galhauban", "e")]))[1])

    def test_the_brief_can_be_corrected_under_way(self):
        self.ready()
        self.assertEqual(self.run_cli("brief", "--set", self.put("b2.json", {"trade_marks": "never"}))[0], 2)
        self.assertEqual(self.run_cli("brief", "--set", self.put("b2.json", {"trade_marks": "ignore"}))[0], 0)
        with open(self.file) as f:
            c = json.load(f)
        self.assertEqual((c["brief"]["trade_marks"], c["brief"]["project"]), ("ignore", "demo"))
        self.assertIn("drisse", c["names"])

    def test_screen_asks_the_quick_readers(self):
        c = {"brief": {**BRIEF, "exposure": "commercial", "markets": ["US"]}}
        self.assertEqual(names.known_sources(c, quick=True)["trademarks-us"].test, sources.QUICK_US)
        self.assertEqual(names.known_sources(c)["trademarks-us"].test, "")
        seen = []
        self.addCleanup(setattr, names, "known_sources", names.known_sources)
        whole = names.known_sources
        names.known_sources = lambda c, quick=False: seen.append(quick) or whole(c, quick)
        self.ready("aabb")
        seen.clear()
        self.run_cli("screen")
        self.assertIn(True, seen)

    def test_the_full_check_keeps_the_weightiest_mark_of_the_day(self):
        self.brand()
        self.addCleanup(setattr, names, "run_checks", names.run_checks)
        for quick, full, kept in (("close", "free", "close"), ("close", "taken", "taken"), ("free", "close", "close"), ("close", "?", "close"), ("old", "free", "free")):
            age, quick = (90000, "close") if quick == "old" else (0, quick)
            self.fake_screen(screen={"trademarks-fr": [quick, "quick", int(time.time()) - age]}, homonym={"verdict": "none"})
            names.run_checks = lambda *a, **k: ({"trademarks-fr": [full, "full", int(time.time())]}, False)
            self.run_cli("check", "drisse")
            self.assertEqual(self.campaign_now()["names"]["drisse"]["full"]["trademarks-fr"][0], kept, (quick, full))
            c = self.campaign_now(); c["names"]["drisse"].pop("full")
            self.put("c.json", c)

    def test_the_plan_names_what_takes_time(self):
        x = lambda: {"name": "drisse"}
        c = {"brief": {**BRIEF, "markets": ["FR", "US", "CA"], "exposure": "commercial"}, "names": {}}
        with contextlib.redirect_stdout(io.StringIO()) as out:
            names.tell_plan(c, [x() for _ in range(5)], True, "Full check")
        self.assertIn("trade marks", out.getvalue())
        self.assertIn('"ignore"', out.getvalue())
        self.assertLess(names.plan({**c, "brief": {**c["brief"], "trade_marks": "ignore"}}, [x()], True)[0], 60)
        self.assertLess(net.PACE["pareil-au-meme.fr"][0], 20)  # its limit
        seconds, why = names.plan({**c, "tlds": []}, [x() for _ in range(20)], False)
        self.assertIn("French trade marks: 22 questions", why)
        self.assertGreaterEqual(seconds, 60)  # eighteen at once, then the minute goes by
        net.shared_state("selftest.json", lambda d: d.__setitem__(sources.LIST_FR, [True, time.time() + 99]))
        self.assertIn("French trade marks: 20 questions", names.plan({**c, "tlds": [], "brief": {**c["brief"], "markets": ["FR"]}}, [x() for _ in range(20)], False)[1])  # tested already
        american = {**c, "tlds": [], "brief": {**c["brief"], "markets": ["US"]}}
        self.assertIn("US trade marks: 22 questions", names.plan(american, [x() for _ in range(20)], False)[1])  # not MarkMesh, which waits for an opinion
        net.shared_state("selftest.json", lambda d: d.__setitem__(sources.QUICK_US, [True, time.time() + 99]))
        self.assertIn("at the pace", names.plan(american, [x() for _ in range(20)], False)[1])  # tested already: twenty go at once
        self.addCleanup(setattr, net, "TOKEN", net.TOKEN)
        self.addCleanup(setattr, net, "gh_ready", net.gh_ready)
        net.TOKEN, net.gh_ready = "", lambda: False
        plain = {**c, "tlds": [], "brief": {**c["brief"], "trade_marks": "ignore"}}
        self.assertIn("GitHub: 12 questions", names.plan(plain, [x() for _ in range(40)], False)[1])
        self.assertIn("GitHub: 9 questions", names.plan(plain, [{"name": "λογος" + "ς" * i} for i in range(9)], False)[1])  # another alphabet: asked one by one

    def french(self, name, *levels, classes=(35, 42)):
        """levels: (level, how many in the classes, marks listed)."""
        self.addCleanup(setattr, net, "mcp", net.mcp)
        net.mcp = lambda *a: {"dataDates": {"inpiUpdatedOn": "x"}, "levels": [
            {"level": k, "inYourClasses": n, "total": n, "trademarks": [{"name": m, "classes": c, "sameClass": bool(set(c) & set(classes))} for m, c in L]} for k, n, L in levels]}
        return sources.trademarks_fr(list(classes))(name)

    def test_french_marks_are_measured_like_all_others(self):
        """The site calls identical any mark that holds the name in one of its words."""
        self.assertEqual(self.french("zinc", ("identique", 1, [("PLAQUE ZINC", [35])]))[0], "close")
        self.assertEqual(self.french("cyclo", ("sonnePareil", 1, [("SICLO'POMPE", [35])]))[0], "free")
        self.assertEqual(self.french("tilleul", ("identique", 1, [("ALLEE TILLEUL", [35]), ("tilleul", [42])]))[0], "taken")
        self.assertEqual(self.french("cerise", ("sonnePareil", 1, [("SERISE", [42])]))[0], "taken")
        self.assertEqual(self.french("tilleul", ("identique", 0, [("TILLEUL", [28])]))[0], "close")
        state, detail = self.french("drisse", ("identique", 2, [("GRANDE DRISSE", [42]), ("DRISSE STUDIO", [35])]))
        self.assertLess(detail.index("DRISSE STUDIO"), detail.index("GRANDE DRISSE"))  # the nearest first
        self.assertEqual(self.french("zinc-bleu", ("identique", 1, [("HOTEL ZINC BLEU LUMIERE", [35])]))[0], "close")
        self.assertEqual(self.french("drisse", ("contient", 1, [("DRISSESTUDIO", [35])]))[0], "close")
        self.assertEqual(self.french("zinc", ("contient", 1, [("ZINCOGRAPHE", [35])]))[0], "close")
        for n, m in (("vero", "VERROT"), ("balai", "BALLET"), ("palais", "PALÉ"), ("marché", "MARCHER"), ("café", "CAFET"), ("nomad", "NOMA"), ("docker", "DOCKET"), ("dorés", "DORER")):
            self.assertEqual(self.french(n, ("sonnePareil", 1, [(m, [35])]))[0], "close", n)  # perhaps heard alike in French: to read, never a stop
        for n, m in (("balai", "BALT"), ("drisse", "DRIS"), ("sommet", "SOMMEX"), ("chêne", "CHAÎNE")):  # the site hears some of them alike
            self.assertFalse(wording.alike_in_french(n, m), n)
        self.assertEqual(self.french("orange", ("identique", 246, [("LA PLAGE ORANGE", [35])]))[0], "?")  # an identical one may be left out

    def brand(self, **brief):
        self.assertEqual(self.run_cli("start", "--brief", self.put("b.json", {**BRIEF, "exposure": "commercial", **brief}))[0], 0)
        self.run_cli("add", self.put("l.json", [self.cand(n, t) for n, t in zip(("drisse", "falun", "hublot", "misaine"), "abcd")]))

    def test_a_brand_is_shown_once_its_conflicts_are_known(self):
        self.brand()
        c = self.campaign_now()
        self.assertIn("trademarks-fr", names.quick_sources(c, names.known_sources(c)))
        self.assertNotIn("trademarks-eu", names.quick_sources(c, names.known_sources(c)))  # slow: it waits for an opinion
        self.assertFalse(names.conflicts({"brief": BRIEF}, names.known_sources(c)))
        self.fake_screen(screen={"npm": ["free", "", 1], "companies-fr": ["used", "1 of the same name: X (LYON)", 1], "trademarks-fr": ["close", "close, in your classes: GRANDE DRISSE (cl. 42)", 1]})
        out = self.run_cli("show")[1]
        self.assertNotIn("| drisse |", out)
        self.assertIn("one web search for each", out)
        self.assertEqual(set(board.places(self.campaign_now(), {"rejected": [], "held": lambda x: names.held(self.campaign_now(), x)}).values()), {"rest"})
        self.run_cli("homonym", "drisse", "--verdict", "not-searched")
        out = self.run_cli("show")[1]
        self.assertIn("| drisse |", out)
        self.assertIn("company of that name: 1 of the same name: X (LYON)", out)
        self.assertIn("to read: close, in your classes: GRANDE DRISSE", out)

    def test_what_is_ruled_out_is_ruled_out_everywhere(self):
        """A mark found by the quick check sets a name aside in 'show', in 'rejected', on the page and for the opinions alike."""
        self.brand()
        self.fake_screen(homonym={"verdict": "none"})
        with open(self.file) as f:
            c = json.load(f)
        c["names"]["drisse"]["screen"]["trademarks-fr"] = ["taken", "identical: DRISSE (cl. 9)", 1]
        self.put("c.json", c)
        self.assertNotIn("drisse", self.run_cli("show")[1])
        self.assertIn("identical: DRISSE (cl. 9)", self.run_cli("rejected")[1])
        self.assertEqual(self.run_cli("react", "drisse", "yes")[0], 2)
        self.run_cli("react", "drisse", "accept")
        c = self.campaign_now()
        self.assertEqual((names.rejected(c), c["names"]["drisse"]["accepted"]), ([], ["mark:FR"]))
        found, why = names.verdict(c, c["names"]["drisse"])
        self.assertEqual(found, "WITH RESERVES")
        self.assertIn("a risk the person accepted", why[0])

    def test_a_conflict_found_after_the_name_was_brought_back_counts(self):
        self.brand()
        self.fake_screen(homonym={"verdict": "none"})
        self.run_cli("homonym", "drisse", "--verdict", "same-field", "--evidence", "https://example.org")
        self.run_cli("react", "drisse", "accept")
        self.assertEqual(names.rejected(self.campaign_now()), [])
        self.run_cli("marks", "drisse", "--market", "FR", "--result", "blocking", "--evidence", "DRISSE, class 42")
        r = names.rejected(self.campaign_now())
        self.assertEqual([(y["kind"], y["detail"]) for y in r], [("mark", "FR, DRISSE, class 42")])
        old = names.rebuilt({**self.campaign_now(), "names": {"a": {**self.cand("drisse", "a"), "accepted": True}}})
        self.assertIs(old["names"]["drisse"]["accepted"], True)  # searches of earlier versions
        self.assertEqual(names.rebuilt(self.campaign_now())["names"]["drisse"]["accepted"], ["field"])

    def test_a_use_that_becomes_professional_has_its_marks_read_again(self):
        out = self.run_cli("start", "--brief", self.put("b.json", BRIEF))[1]
        self.assertIn("is not asked", out)
        self.run_cli("add", self.put("l.json", [self.cand("drisse", "a")]))
        c = self.campaign_now()
        now = time.time()
        c["names"]["drisse"]["full"] = {"trademarks-fr": ["free", marks.MISSING, now], "trademarks-eu": ["?", marks.RESERVED, now], "trademarks-us": ["close", "close: DRISSA (cl. 9)", now], "npm": ["free", "", now]}
        names.save(self.file, c)
        self.assertIn("is not asked", self.run_cli("brief", "--set", self.put("s.json", {"professional": False}))[1])
        self.assertEqual(len(self.campaign_now()["names"]["drisse"]["full"]), 4)
        self.assertNotIn("is not asked", self.run_cli("brief", "--set", self.put("s.json", {"professional": True}))[1])
        full = self.campaign_now()["names"]["drisse"]["full"]
        self.assertEqual(set(full), {"trademarks-us", "npm"})
        self.assertEqual((full["trademarks-us"][0], "trademarks-us" in names.to_confirm({"full": full})), ("close", False))  # kept, and asked again
        self.assertEqual(self.run_cli("brief", "--set", self.put("s.json", {"professional": "yes"}))[0], 2)

    def test_the_plan_counts_no_question_to_markmesh_out_of_professional_use(self):
        self.addCleanup(setattr, marks, "has_inpi", marks.has_inpi)
        marks.has_inpi = lambda: False
        L = [self.cand(n, "a") for n in ("drisse", "falun", "hublot", "misaine")]
        c = lambda pro: {"brief": {**BRIEF, "markets": ["JP", "US"], "trade_marks": "block", "professional": pro}, "tlds": [], "names": {x["name"]: x for x in L}}
        self.assertIn("trade marks:", names.plan(c(True), L, True)[1])
        self.assertNotIn("trade marks:", names.plan(c(False), L, True)[1].replace("US trade marks:", ""))

    def test_the_french_list_silent_for_a_moment_is_asked_again(self):
        """Out of professional use too: the reader left aside must not hide a passing silence."""
        self.run_cli("start", "--brief", self.put("b.json", {**BRIEF, "trade_marks": "block"}))
        self.run_cli("add", self.put("l.json", [self.cand("drisse", "a")]))
        out, asked = self.read_marks(drisse=None)
        self.assertTrue(asked)
        was = self.campaign_now()["names"]["drisse"]["screen"]["trademarks-fr"]
        self.assertEqual((was[0], marks.RESERVED in was[1]), ("?", False))
        self.assertIn("trademarks-fr", names.unanswered(self.campaign_now(), self.campaign_now()["names"]["drisse"]))
        out, asked = self.read_marks(drisse=["DRISSE"])
        self.assertTrue(asked)
        self.assertEqual(self.campaign_now()["names"]["drisse"]["screen"]["trademarks-fr"][0], "taken")

    def test_a_close_mark_outlives_a_use_that_becomes_professional(self):
        """Found by the French list, which is silent when the name is read again: MarkMesh, which does not know it, erases nothing."""
        for told, said in (("free", "close"), ("taken", "taken")):
            self.run_cli("start", "--replace", "--brief", self.put("b.json", {**BRIEF, "trade_marks": "block"}))
            self.run_cli("add", self.put("l.json", [self.cand("drisse", "a")]))
            for part in ("screen", "full"):
                c, r = self.campaign_now(), {"trademarks-fr": ["close", "close: GRANDE DRISSE (cl. 9)", time.time() - 600]}
                c["names"]["drisse"].pop("full", None)
                c["names"]["drisse"][part] = r
                c["brief"]["professional"] = False
                names.save(self.file, c)
                self.assertIn("one more reader", self.run_cli("brief", "--set", self.put("s.json", {"professional": True}))[1])
                self.addCleanup(setattr, names, "run_checks", names.run_checks)
                names.run_checks = lambda n, use, tlds, S, keep, *a: (self.assertNotIn("trademarks-fr", keep), ({"trademarks-fr": [told, marks.MISSING if told == "free" else "identical: DRISSE (cl. 9)", time.time()]}, False))[1]
                self.run_cli("check", "drisse")
                self.assertEqual(names.known(self.campaign_now()["names"]["drisse"])["trademarks-fr"][0], said, (told, part))

    def test_the_plan_counts_the_us_reader_of_a_confidential_search(self):
        self.addCleanup(setattr, marks, "has_inpi", marks.has_inpi)
        marks.has_inpi = lambda: False
        L = [self.cand(f"dris-{a}", "a") for a in "abcdefghijk"]
        c = {"brief": {**BRIEF, "markets": ["US"], "trade_marks": "block", "confidential": True}, "tlds": [], "names": {x["name"]: x for x in L}}
        self.assertIn("US trade marks:", names.plan(c, L, True)[1])

    def test_coingecko_is_credited(self):
        S, r = sources.all_sources(), {"coingecko": ["used", "Drisse", 1]}
        with contextlib.redirect_stdout(io.StringIO()) as out:
            names.print_checks("drisse", r, S, {})
        self.assertIn("Powered by CoinGecko", out.getvalue())
        self.assertIn("Powered by CoinGecko", str(board._state({"name": "drisse", "full": r}, {"own": False})))

    def read_marks(self, **found):
        """'screen' of a brand with no network but the French marks: {name: marks listed}. Returns what it prints and the classes asked."""
        asked = []

        def mcp(url, tool, sent):
            asked.append(sent.get("classes"))
            L = found.get(sent["nom"], ["CARREFOUR"] if sent["nom"] == "carrefour" else [])
            return None if L is None or "pareil" not in url else {"dataDates": {"inpiUpdatedOn": "x"}, "levels": [
                {"level": "identique", "inYourClasses": len(L), "total": len(L), "trademarks": [{"name": m, "classes": [9], "sameClass": True} for m in L]}]}
        for where, what, fake in ((net, "mcp", mcp), (net, "fetch", lambda *a, **k: (0, b"")), (marks, "has_inpi", lambda: False)):
            self.addCleanup(setattr, where, what, getattr(where, what))
            setattr(where, what, fake)
        return self.run_cli("screen")[1], asked

    def test_the_quick_check_of_a_brand_reads_the_marks_in_its_classes(self):
        self.brand()
        out, asked = self.read_marks(drisse=["DRISSE"], falun=["GRAND FALUN"], hublot=None)
        self.assertIn("set aside before being shown: drisse.", out)
        self.assertEqual({tuple(x) for x in asked if x}, {(9, 42)})
        for n in ("drisse", "falun", "hublot", "misaine"):
            self.run_cli("homonym", n, "--verdict", "not-searched")
        lines = {l.split(" |")[0][2:]: l for l in self.run_cli("show")[1].splitlines() if l.startswith("| ")}
        self.assertNotIn("drisse", lines)
        self.assertIn("similar French mark, to read: close, in your classes: GRAND FALUN", lines["falun"])
        self.assertIn("French marks not verified", lines["hublot"])
        self.assertNotIn("mark", lines["misaine"])
        page = board.page(self.campaign_now(), {"rejected": [], "held": lambda x: None, "weight": "block", "own": False, "known": names.known, "legal": lambda x: names.registers_say(self.campaign_now(), x)})
        said = {x["name"]: x["weak"] for x in json.loads(re.search(r'id="view">(.*?)</script>', page, re.S)[1])["names"]}
        self.assertEqual([("GRAND FALUN" in said["falun"], "French marks not verified" in said["hublot"], said["misaine"])], [(True, True, "w; French companies not verified")])  # the page says it too

    def test_a_name_screened_before_it_was_a_brand_is_screened_again(self):
        self.ready()
        self.fake_screen(homonym={"verdict": "none"})
        self.assertIn("| drisse |", self.run_cli("show")[1])
        self.run_cli("brief", "--set", self.put("s.json", {"exposure": "commercial"}))
        self.assertIn("not read: run 'screen' again", self.run_cli("show")[1])
        self.assertIn("Screening of 4 name(s)", self.run_cli("screen", "--plan")[1])
        self.run_cli("react", "misaine", "no")
        self.assertIn("Screening of 3 name(s)", self.run_cli("screen", "--plan")[1])  # nothing more to learn of a name turned down
        self.run_cli("react", "misaine", "note")
        self.assertIn("for 4 name(s): companies-fr, github-repos. 'screen' later asks", self.read_marks()[0])  # the companies were silent
        self.assertIn("| drisse |", self.run_cli("show")[1])
        self.assertIn("Screening of 4 name(s)", self.run_cli("screen", "--plan")[1])
        c = self.campaign_now()
        for x in c["names"].values():
            x["screen"].update({k: ["free", "", time.time()] for k in ("companies-fr", "github-repos")})
        names.save(self.file, c)
        self.assertIn("Screening of 0 name(s)", self.run_cli("screen", "--plan")[1])
        self.run_cli("brief", "--set", self.put("s.json", {"classes": [35]}))  # marks were judged for the classes of before
        self.assertIn("Screening of 4 name(s)", self.run_cli("screen", "--plan")[1])

    def test_a_passing_refusal_is_read_again_and_nothing_else(self):
        self.brand()
        self.fake_screen(homonym={"verdict": "none"})
        c, now = self.campaign_now(), time.time()
        c["tlds"] = ["dev"]
        c["brief"]["channels"] = ["npm", "domain"]
        full = {"npm": ["free", "", now], "trademarks-fr": ["free", "", now], "companies-fr": ["free", "", now]}
        for n, late in (("drisse", ["?", "status 429", now]), ("falun", ["free", "", now]), ("hublot", ["?", "status 429", now]), ("misaine", ["?", "status 429", now])):
            c["names"][n]["screen"] = {**full, "companies-fr": late, "drisse.dev": ["?", "absent from the DNS; not confirmed", now], "gone.io": ["?", "status 0", now]}
        c["names"]["hublot"]["reaction"] = ["no", "", 5]
        c["names"]["misaine"]["full"] = full  # answered since, by the full check
        names.save(self.file, c)
        self.assertEqual(names.unanswered(c, c["names"]["drisse"]), ["companies-fr"])
        asked, spots = [], []
        for where, what, fake in ((sources, "ask", lambda k, s, n: asked.append((k, n)) or ("used", "1 of the same name: DRISSE (DIJON, activity 81.30Z)")),
                                  (domains, "survey", lambda L, *a: spots.extend(L) or ({d: ["?", "absent from the DNS; not confirmed", now] for d in L}, False)),
                                  (domains, "registries", lambda: ({}, True)), (domains, "real_tlds", lambda: {"dev"})):
            self.addCleanup(setattr, where, what, getattr(where, what))
            setattr(where, what, fake)
        out = self.run_cli("screen")[1]
        self.assertEqual([k for k in asked if k[0] == "companies-fr"], [("companies-fr", "drisse")])
        self.assertEqual({k for k in asked if k[0] in full}, {("companies-fr", "drisse")})  # not its other questions either
        self.assertEqual({n for _, n in asked}, {"drisse"})
        self.assertEqual(spots, [d for d in spots if d != "drisse.dev"])  # a registrar that does not sell it will not say more
        self.assertNotIn("No answer today", out)
        self.assertEqual(self.campaign_now()["names"]["drisse"]["screen"]["companies-fr"][0], "used")
        self.assertIn("Screening of 0 name(s)", self.run_cli("screen", "--plan")[1])

    def test_a_check_cut_short_ends_when_it_is_run_again(self):
        """Whatever was not reached is asked, even what a full check or a hand has answered since; so is a cut of the name."""
        self.brand()
        self.fake_screen(homonym={"verdict": "none"})
        c, now = self.campaign_now(), time.time()
        c["tlds"] = ["dev"]
        c["brief"]["channels"] = ["npm", "domain"]
        late = ["?", "not reached in this run", 0]
        well = {"npm": ["free", "", now], "trademarks-fr": ["free", "", now], "companies-fr": ["free", "", now], "drisse.dev": ["free", "", now], "dris.se": ["taken", "", now]}
        n = c["names"]["drisse"]
        n.update(marks={"FR": {"result": "none"}}, full={"npm": ["free", "", now]})
        c["names"] = {"drisse": n}
        spots = []
        for where, what, fake in ((sources, "ask", lambda k, s, n: ("free", "")), (domains, "registries", lambda: ({}, True)), (domains, "real_tlds", lambda: {"dev", "se"}),
                                  (domains, "survey", lambda L, *a: spots.extend(L) or ({d: ["taken", "in the DNS", now] for d in L}, False))):
            self.addCleanup(setattr, where, what, getattr(where, what))
            setattr(where, what, fake)
        for missed in ({"dris.se": late}, {"trademarks-fr": late}, {"npm": late}, {"dris.se": ["?", domains.MUTE, now]}):
            n["screen"], n["late"] = {**well, **missed}, late in missed.values()
            names.save(self.file, c)
            self.assertIn("All screened", self.run_cli("screen")[1], missed)
            x = self.campaign_now()["names"]["drisse"]
            self.assertEqual((x["late"], [k for k, v in x["screen"].items() if v[0] == "?"]), (False, []), missed)
        self.assertEqual(spots, ["dris.se"] * 2)

    def test_answers_that_will_not_change_are_the_ones_the_script_gives(self):
        code = "".join(inspect.getsource(m) for m in (sources, marks, domains))
        self.assertEqual([s for s in names.LASTING if s not in code], [])

    def test_companies_come_from_the_state_then_from_the_copy(self):
        state, copy = "recherche-entreprises.api.gouv.fr", "data.opendatasoft.com"
        firm = lambda name, on="A": {"nom_raison_sociale": name, "etat_administratif": on, "activite_principale": "47.76Z", "siege": {"libelle_commune": "BREST"}}
        said = {state: (200, {"total_results": 30, "results": [firm("TILLEUL", "C"), firm("Tilleul"), firm(None), firm("TILLEUL STUDIO")]}),
                copy: (200, {"total_count": 1, "results": [{"denominationunitelegale": "TILLEUL", "libellecommuneetablissement": "DIJON", "activiteprincipaleunitelegale": "81.30Z", "etatadministratifunitelegale": "Active"}]})}
        asked = []
        self.addCleanup(setattr, net, "fetch_json", net.fetch_json)
        net.fetch_json = lambda url, **k: asked.append(net.urllib.parse.urlsplit(url).netloc) or said[asked[-1]]
        self.addCleanup(net.shared_state, "selftest.json", lambda d: d.clear())
        net.shared_state("selftest.json", lambda d: d.update({k: [True, time.time() + 900] for k in ("companies-fr, State", "companies-fr, copy")}))
        read = sources.all_sources()["companies-fr"].check
        self.assertEqual(read("tilleul"), ("used", "2+ of the same name: Tilleul (BREST, activity 47.76Z); TILLEUL (BREST, activity 47.76Z, ceased)"))
        self.assertEqual(asked, [state])
        self.assertEqual(read("studio")[0], "close")
        asked.clear()
        self.assertEqual((read("gentiane"), asked), (("free", ""), [state, copy]))  # 26 were not sent: the copy, read whole, decides
        held, said[copy] = said[copy], (429, None)
        self.assertEqual(read("gentiane")[0], "?")
        said[copy] = held
        said[state][1]["total_results"] = 4
        self.assertEqual(read("gentiane"), ("free", ""))
        del said[state][1]["results"][0]["nom_raison_sociale"]  # another shape than expected
        self.assertEqual(read("tilleul")[1], "1 of the same name: TILLEUL (DIJON, activity 81.30Z)")
        said[state] = (429, None)
        self.assertEqual(read("tilleul")[1], "1 of the same name: TILLEUL (DIJON, activity 81.30Z)")
        said[copy] = (429, None)
        self.assertEqual(read("tilleul"), ("?", "status 429"))

    def test_the_page_drawn_by_the_script_tells_a_mark_in_french_even_behind_a_no(self):
        """The whole way, from the search to both files."""
        self.brand()
        self.fake_screen(homonym={"verdict": "none"}, screen={"trademarks-fr": ["taken", "identical: TILLEUL (cl. 42)", time.time()]})
        c = self.campaign_now()
        c["brief"]["language"] = "fr"
        c["names"]["hublot"]["reaction"] = ["no", "", 5]
        c["names"]["falun"]["screen"] = {"trademarks-fr": ["close", "close, in your classes: TILLEULS (cl. 42)", time.time()], "companies-fr": ["used", "1 of the same name: TILLEUL (DIJON, activity 81.30Z, ceased)", time.time()]}
        names.save(self.file, c)
        seen, page = {}, board.page
        self.addCleanup(setattr, board, "page", page)
        board.page = lambda c, parts: seen.update({v["name"]: v for v in board._view(c, parts, board.texts(c))}) or page(c, parts)
        names.draw(names.argparse.Namespace(campaign=self.file))
        self.assertIn("identique : TILLEUL", seen["drisse"]["reason"])
        self.assertIn("identique : TILLEUL", seen["hublot"]["reason"])
        self.assertEqual(seen["hublot"]["acts"], ["no", "accept"])
        self.assertIn("proche, dans les classes visées : TILLEULS", seen["falun"]["weak"])
        self.assertIn("fermée", seen["falun"]["weak"])
        with open(board.write(c, {"rejected": names.rejected(c), "held": lambda x: None, "weight": "block", "own": False, "known": names.known, "behind": lambda x: names.behind(c, x)}, self.file) + ".md", encoding="utf-8") as f:
            text = f.read()
        self.assertRegex(text, r"\| hublot \| .*identique : TILLEUL")

    def test_a_source_nobody_asks_is_not_a_failed_one(self):
        old = sources.believed, domains.sold
        sources.believed, domains.sold = lambda k, s: s.known is not None, lambda t: ({x: True for x in t}, {})
        try:
            out = self.run_cli("selftest")[1]
        finally:
            sources.believed, domains.sold = old
        self.assertNotIn("FAILED", out)

    def test_the_self_test_leaves_markmesh_alone_unless_told(self):
        tried = []
        self.addCleanup(setattr, sources, "believed", sources.believed)
        self.addCleanup(setattr, domains, "sold", domains.sold)
        sources.believed, domains.sold = lambda k, s: tried.append(k) or True, lambda t: ({x: True for x in t}, {})
        self.assertIn("MarkMesh was not tried", self.run_cli("selftest")[1])
        self.assertEqual([k for k in tried if k.startswith("trademarks-") and k not in (sources.LIST_FR, sources.QUICK_US)], [])
        self.run_cli("selftest", "--professional")
        self.assertTrue({*sources.MARKMESH.values(), "trademarks-eu"} <= set(tried))

    def test_the_page_tells_a_mark_in_its_own_language(self):
        T = board.TEXT["fr"]
        rows = lambda *L: [(m, c, True) for m, c in L]
        details = [marks.weigh(n, r, [35], w)[1] for n, r, w in (("tilleul", rows(("TILLEUL", [35])), True), ("cyclone", rows(("SICLONE", [35])), True), ("orange", rows(("ORANGE", [9])), False),
                   ("orange", rows(("ORANGE", [9])), True), ("zinc", rows(("PLAQUE ZINC", [35])), True), ("tilleul", rows(("ZEBRE", [35])), True))]
        details += [self.french("zinc", ("identique", 1, [("PLAQUE ZINC", [35])]))[1], "x (cl. 9); INPI data of 2026-12-19, French marks only", "copy of 2026-11", "copy of 2025-12, " + marks.TOO_OLD, marks.MISSING, marks.RESERVED, "INPI, this week",
                    "international mark, see which countries it designates: identical: X (cl. 9)", sources._companies("tilleul", [("TILLEUL", "BREST", "47.76Z", False)])[1],
                    sources._companies("tilleul", [("TILLEUL", "BREST", "47.76Z", True)], True)[1], sources._companies("tilleul", [("TILLEUL", None, None, False)])[1], "no usable letter or digit", "longer than a domain label allows (63)"]
        english = re.compile(r"\b(identical|same|sound|close|your|nearest|marks?|only|copy|too|reader|data|week|activity|ceased|usable|longer|which|of|in|asked|terms)\b")
        self.assertEqual([d for d in details if english.search(board.told(d, T))], [])
        self.assertTrue(all(english.search(d) for d in details))
        self.assertNotIn("None", "".join(details))
        self.assertIn("données de l'INPI du 19/12/2026, marques françaises seulement", board.told(details[7], T))
        self.assertEqual(board.told("identical: x", board.TEXT["en"]), "identical: x")

    def test_a_site_that_refuses_robots_is_never_asked(self):
        self.addCleanup(setattr, net, "fetch", net.fetch)
        net.fetch = lambda *a, **k: self.fail("their rules leave out such a reading")
        S = sources.all_sources()
        for k, where in (("youtube", "https://www.youtube.com/@my-tool"), ("telegram", "https://t.me/mytool"), ("vscode", "https://marketplace.visualstudio.com/publishers/my-tool"), ("defillama", "https://defillama.com/protocol/my-tool")):
            self.assertEqual(sources.ask(k, S[k], "my-tool"), ("?", "[my-tool] to look at by hand: " + where))
        self.assertEqual(sources.ask("x", S["x"], "my-tool"), ("?", "[my-tool] to look at by hand: https://x.com/mytool"))
        self.assertEqual(board._state({"name": "my-tool", "full": {"x": ["?", "[my-tool] to look at by hand: https://x.com/mytool", 1]}}, {"own": False}), [("?", [["x", "https://x.com/mytool"]])])

    def test_a_confidential_brand_has_its_marks_read(self):
        c = {"brief": {**BRIEF, "exposure": "commercial", "confidential": True}}
        self.assertEqual(names.quick_sources(c, names.known_sources(c)), ["trademarks-fr", "companies-fr"])
        c["brief"] = {**c["brief"], "markets": ["US"]}
        self.assertEqual(names.quick_sources(c, names.known_sources(c, quick=True)), ["trademarks-us"])
        x = {"name": "drisse", "screen": {"trademarks-us": ["close", "DRISSEY", 1]}}
        self.assertEqual(names.registers_say(c, x), [("close_us", "DRISSEY")])
        self.assertEqual(names.registers_say(c, {"name": "drisse", "screen": {"trademarks-us": ["?", "", 1]}}), [("no_marks_us", "")])
        self.assertEqual(names.unread(c, {"name": "drisse"}), ["trademarks-us"])
        self.assertEqual(names.unread(c, {"name": "drisse", "marks": {"US": {}}}), [])

    def test_a_later_check_does_not_erase_a_mark_already_found(self):
        self.brand()
        quick = {"trademarks-fr": ["taken", "identical: DRISSE (cl. 9)", 1], "companies-fr": ["free", "", 1], "github-repos": ["free", "", 1]}
        self.fake_screen(screen=quick, homonym={"verdict": "none"})
        self.addCleanup(setattr, names, "run_checks", names.run_checks)
        for answer in ({"npm": ["free", "", 2]}, {"trademarks-fr": ["?", "not reached in this run", 0], "npm": ["free", "", 2]}):
            names.run_checks = lambda *a, **k: (dict(answer), False)
            out = self.run_cli("check", "drisse", "falun", "hublot", "misaine", *() if len(answer) > 1 else ("drisse",))[1]
            self.assertIn("VERDICT: STOP", out)
            self.assertNotIn("not searched: FR", out)
            self.assertIn("DRISSE", self.run_cli("rejected")[1])
        self.assertEqual(names.known({"screen": quick, "full": {"github-repos": ["?", "", 2]}})["github-repos"][0], "?")  # the quick check of GitHub proves no name free
        refused = {"drisse.io": ["taken", names.domains.REFUSED + " x", time.time()]}
        self.assertEqual(names.known({"screen": refused, "full": {"drisse.io": ["?", "", 2]}})["drisse.io"][0], "?")
        for age, state in ((0, "free"), (90000, "?")):  # "free" does not outlive a day of silence
            self.assertEqual(names.known({"screen": {"companies-fr": ["free", "", time.time() - age]}, "full": {"companies-fr": ["?", "", 2]}})["companies-fr"][0], state)
        us = {"brief": {**BRIEF, "exposure": "commercial", "markets": ["US"]}}
        for full in ({"trademarks-us": ["?", "not reached in this run", 0]}, {"npm": ["free", "", 2]}):  # one reader alone said "free": the full check, cut short or postponed, has not confirmed it
            x = {"name": "drisse", "screen": {"trademarks-us": ["free", "nearest: DRISSA (cl. 16)", time.time()]}, "full": full}
            self.assertEqual(names.known(x)["trademarks-us"][0], "?")
            self.assertEqual(names.registers_say(us, x), [("no_marks_us", "")])  # the page and 'show' say it too
            self.assertIn("trade marks not searched: US", " ".join(names.verdict(us, x)[1]))
            fr = {"brief": {**us["brief"], "markets": ["FR"]}}
            self.assertEqual(names.registers_say(fr, x), [])  # a market given up since asks nothing
            self.assertNotIn("US", " ".join(names.verdict(fr, x)[1]))
        eu = {"brief": {**us["brief"], "markets": ["EU"]}}
        x = {"name": "drisse", "screen": {"trademarks-fr": ["free", "", time.time()]}, "full": {**{f"trademarks-{o}": ["free", "", 2] for o in ("eu", "wo")}, "trademarks-fr": ["?", "", 0]}}
        self.assertIn("trade marks not searched: FR", names.verdict(eu, x)[1])  # said by the page, so by the verdict
        self.assertEqual(names.known({"screen": quick, "full": {"trademarks-fr": ["free", "", 2]}})["trademarks-fr"][0], "free")
        names.run_checks = lambda *a, **k: ({"trademarks-eu": ["?", "", 0]}, True)
        with open(self.file) as f:
            c = json.load(f)
        c["names"]["falun"]["full"] = {"trademarks-eu": ["close", "FALUNA", 1]}
        c["names"]["hublot"]["full"] = {"trademarks-eu": ["free", "", 1]}
        self.put("c.json", c)
        self.run_cli("check", "falun")
        self.assertEqual(self.campaign_now()["names"]["falun"]["full"]["trademarks-eu"][1], "FALUNA")
        self.run_cli("check", "hublot")
        self.assertEqual(self.campaign_now()["names"]["hublot"]["full"]["trademarks-eu"][0], "?")

    def test_bringing_a_name_back_covers_all_that_is_known_and_nothing_more(self):
        self.brand()
        self.fake_screen(screen={"trademarks-fr": ["taken", "identical: DRISSE (cl. 9)", 1], "companies-fr": ["free", "", 1]},
                         homonym={"verdict": "same-field", "evidence": "https://example.org"})
        out = self.run_cli("react", "drisse", "accept")[1]
        self.assertIn("field, mark:FR", out)
        self.assertNotIn("drisse", [r["name"] for r in names.rejected(self.campaign_now())])
        self.run_cli("react", "falun", "no")
        self.assertEqual(self.run_cli("react", "falun", "yes")[0], 2)  # a change of mind does not make the mark go
        self.run_cli("react", "falun", "accept")
        self.assertNotIn("falun", [r["name"] for r in names.rejected(self.campaign_now())])
        self.run_cli("marks", "drisse", "--market", "US", "--result", "blocking", "--evidence", "DRISSE, US")
        c = self.campaign_now()
        self.assertEqual([(r["name"], r["kind"], r["detail"]) for r in names.rejected(c) if r["name"] == "drisse"], [("drisse", "mark", "US, DRISSE, US")])
        self.assertIn("FR (a risk the person accepted), US", "; ".join(names.verdict(c, c["names"]["drisse"])[1]))
        self.assertEqual(names.verdict(c, c["names"]["drisse"])[0], "STOP")
        self.assertEqual(names.rebuilt(c)["names"]["drisse"]["accepted"], ["field", "mark:FR"])
        self.assertEqual(self.run_cli("marks", "drisse", "--market", "EUIPO", "--result", "none", "--evidence", "x")[0], 2)
        out = self.run_cli("brief", "--set", self.put("s.json", {"classes": [35]}))[1]  # what was read and accepted was so for other classes
        self.assertIn("record again with 'marks': drisse", out)
        x = self.campaign_now()["names"]["drisse"]
        self.assertEqual((x["accepted"], "marks" in x, "trademarks-fr" in x["screen"]), (["field"], False, False))

    def test_a_brand_brought_back_is_searched_for_homonyms(self):
        self.brand()
        self.fake_screen(screen={"trademarks-fr": ["taken", "identical: DRISSE (cl. 9)", 1], "companies-fr": ["?", "", 1]})
        self.assertIn("Never searched for homonyms", self.run_cli("react", "drisse", "accept")[1])
        self.assertIn("never searched for homonyms: drisse", self.run_cli("answers", self.put("a.json", [{"name": "falun", "verdict": "no"}]))[1])
        self.run_cli("homonym", "drisse", "--verdict", "not-searched")
        self.assertIn("French companies not verified", self.run_cli("show")[1])

    def test_two_addresses_in_one_source_are_said(self):
        x, lost = names.tidy(self.cand("drisse", "a", source="https://a.org https://b.org", drawn="Person"))
        self.assertEqual((x["source"], x["drawn"]), ("", ""))
        self.assertIn("holds several", " ".join(lost))
        self.assertIn("person or project, not Person", " ".join(lost))

    def test_a_quick_check_cut_short_keeps_the_names_already_read(self):
        class Screen(io.StringIO):
            shown = ""

            def flush(self):
                self.shown = self.getvalue()
        screen, seen = Screen(), []
        self.addCleanup(setattr, names, "run_checks", names.run_checks)
        names.run_checks = lambda n, *a, **k: (seen.append(screen.shown), ({"npm": ["free", "", 1]}, False))[1]
        self.addCleanup(setattr, domains, "registries", domains.registries)
        self.addCleanup(setattr, domains, "real_tlds", domains.real_tlds)
        domains.registries, domains.real_tlds = lambda: ({}, True), lambda: {"dev"}  # nothing is read from the network
        old, sys.argv = sys.argv, ["names.py", "--campaign", self.file, "quick", "drisse", "falun", "--tlds", "", "--channels", "npm"]
        try:
            with contextlib.redirect_stdout(screen):
                names.main()
        finally:
            sys.argv = old
        self.assertIn("## drisse", seen[1])

    def test_a_renaming_says_what_bothered(self):
        code, out = self.run_cli("start", "--brief", self.put("b.json", {**BRIEF, "old_name": "cabestan"}))
        self.assertEqual((code, "old_flaws" in out), (2, True))
        self.assertEqual(self.run_cli("start", "--brief", self.put("b.json", {**BRIEF, "old_name": "cabestan", "old_flaws": "sounds like a cheese"}))[0], 0)
        self.assertIn("sounds like a cheese", self.run_cli("add", self.put("l.json", [self.cand("drisse", "a")]))[1])

    def test_the_first_wave_draws_from_the_person_too(self):
        self.assertEqual(self.run_cli("start", "--brief", self.put("b.json", BRIEF))[0], 0)
        L = [self.cand(n, "abcd"[i % 4], drawn="project") for i, n in enumerate(("drisse", "falun", "hublot", "misaine", "cabestan", "bourlingue"))]
        code, out = self.run_cli("add", self.put("l.json", L))
        self.assertEqual((code, "a third at least" in out, self.campaign_now()["names"]), (2, True, {}))
        self.assertEqual(self.run_cli("add", self.put("l.json", L[:3]))[0], 0)
        self.assertEqual(self.run_cli("add", "--same-wave", self.put("l.json", L[3:]))[0], 2)  # a wave given in two parts is one wave
        self.run_cli("add", "--update", self.put("l.json", [{"name": "drisse", "drawn": "person"}]))
        self.assertEqual(self.run_cli("add", "--same-wave", self.put("l.json", L[3:]))[0], 2)  # one of six is not a third
        L[3]["drawn"] = "person"
        self.assertEqual(self.run_cli("add", "--same-wave", self.put("l.json", L[3:]))[0], 0)
        self.fake_screen()
        a = self.put("a.json", [{"name": "drisse", "verdict": "yes"}, {"name": "hublot", "verdict": "no"}])
        self.assertIn("1 of 1 drawn from the person; 0 of 1 drawn from the project", self.run_cli("answers", a)[1])
        with open(self.file) as f:
            c = json.load(f)
        self.assertTrue(names.rebuilt(c)["wells"])
        c.pop("wells")  # a search opened by an earlier version did not ask where names come from
        for x in c["names"].values():
            x["drawn"] = ""
        self.put("old.json", c)
        self.assertIsNone(names.both_wells(c, [{}]))
        self.assertIn("2 of 2 drawn from the person", self.run_cli("react", "misaine", "maybe")[1])

    def test_a_code_has_no_syllables_to_count(self):
        self.assertEqual([wording.syllables(x) for x in ("7XK2", "K9", "drisse")], [None, None, 1])

    def test_french_marks_that_only_look_alike_are_not_reserves(self):
        old = net.mcp
        net.mcp = lambda *a: {"dataDates": {"inpiUpdatedOn": "x"}, "levels": [{"level": "ressemble", "inYourClasses": 1, "total": 1,
                              "trademarks": [{"name": "PERLE", "classes": [9], "sameClass": True}]}]}
        try:
            self.assertEqual(sources.trademarks_fr([9])("puerile")[0], "free")
            self.assertEqual(sources.trademarks_fr([9])("perles")[0], "close" if not wording.alike("perle", "perles") else "taken")
        finally:
            net.mcp = old

    def test_verdict_says_what_was_not_verified(self):
        c = {"brief": {**BRIEF, "markets": ["FR", "CA"], "exposure": "commercial"}}
        state, why = names.verdict(c, {"homonym": {"verdict": "none", "near": "Bowline"},
                                       "full": {"trademarks-fr": ["free", "", 0], "drisse.io": ["?", "", 0]}})
        self.assertEqual(state, "WITH RESERVES")
        for part in ("not searched: EU, CA, WO", "drisse.io", "Bowline"):  # reading French marks does not cover EU marks
            self.assertIn(part, "; ".join(why))

    def test_report_does_not_take_a_register_for_a_domain(self):
        self.ready()
        with open(self.file) as f:
            c = json.load(f)
        c["names"]["drisse"]["full"] = {"drisse.io": ["free", "", 1], "trademarks-eu": ["free", "", 1], "trademarks-wo": ["free", "", 1]}
        with open(self.file, "w") as f:
            json.dump(c, f)
        self.assertIn("| drisse.io |", self.run_cli("report")[1])

    def test_a_long_run_does_not_erase_what_others_wrote(self):
        self.ready()
        old = names.screen_names

        def slow(L, *a):  # meanwhile, another command records a homonym and a new name
            self.run_cli("homonym", "hublot", "--verdict", "same-field", "--evidence", "https://example.org")
            self.run_cli("add", self.put("n.json", [self.cand("gabion", "e")]))
            return [({"npm": ["free", "", time.time()]}, False) for _ in L]
        names.screen_names = slow
        try:
            self.run_cli("screen")
        finally:
            names.screen_names = old
        with open(self.file) as f:
            c = json.load(f)
        self.assertEqual(c["names"]["hublot"]["homonym"]["verdict"], "same-field")
        self.assertIn("gabion", c["names"])
        self.assertIn("screen", c["names"]["misaine"])

    def test_a_candidate_cannot_bring_its_own_results(self):
        self.ready()
        self.run_cli("add", self.put("x.json", [self.cand("gabion", "e", screen={"gabion.com": ["free", "", 1]}, homonym={"verdict": "none"})]))
        self.assertIn("gabion, not screened", self.run_cli("show")[1])

    def test_dropped_extensions_do_not_linger(self):
        old = domains.registries, domains.real_tlds, domains.check
        domains.registries, domains.real_tlds = lambda: ({}, True), lambda: {"fr", "net"}
        domains.check = lambda *a: (domains.FREE, "")
        shop, domains.shop = domains.shop, lambda names: {}
        try:
            got, _ = names.run_checks("drisse", [], ["fr"], {}, {"drisse.net": ["free", "", 1]})
        finally:
            domains.registries, domains.real_tlds, domains.check = old
            domains.shop = shop
        self.assertEqual(list(got), ["drisse.fr"])

    def test_confidential_names_can_be_shown_without_a_web_search(self):
        self.ready()
        self.fake_screen(homonym={"verdict": "not-searched", "evidence": ""})
        self.assertIn("homonyms not searched", self.run_cli("show")[1])

    def test_a_description_can_be_corrected(self):
        self.ready()
        self.assertIn("updated", self.run_cli("add", "--update", self.put("y.json", [{"name": "Drisse", "source": "https://example.org/new_(x)"}]))[1])
        with open(self.file) as f:
            self.assertEqual(json.load(f)["names"]["drisse"]["source"], "https://example.org/new_%28x%29")

    def test_hostile_source_is_dropped(self):
        for bad in ("javascript:alert(1)", "https://a.b/x | y", "https://a.b/\n|x|"):
            self.assertEqual(names.tidy({"name": "a", "source": bad})[0]["source"], "", bad)

    def test_bad_input_is_refused_not_crashed(self):
        for bad in ([], {**BRIEF, "markets": ["Canada"]}, {**BRIEF, "markets": [1]}, {**BRIEF, "classes": "nine"}, {**BRIEF, "classes": [99]},
                    {**BRIEF, "confidentiel": True}, {**BRIEF, "my_accounts": "me"}, {**BRIEF, "language": ["fr"]}):
            self.assertEqual(self.run_cli("start", "--brief", self.put("b.json", bad))[0], 2, bad)
            self.assertFalse(os.path.exists(self.file))
        self.ready()
        self.assertEqual(self.run_cli("add", self.put("z.json", ["drisse"]))[0], 2)

    def test_a_blocked_name_takes_no_reaction(self):
        self.ready()
        self.run_cli("add", self.put("w.json", [self.cand("Nexus", "e")]))
        self.assertEqual(self.run_cli("react", "nexus", "yes")[0], 2)

    def test_unwritable_preferences_do_not_lose_the_reaction(self):
        self.ready()
        old, os.environ["NAMING_PREFS"] = os.environ["NAMING_PREFS"], "/proc/none/prefs.md"
        try:
            code, out = self.run_cli("react", "drisse", "adopt", "--why", "dull")
        finally:
            os.environ["NAMING_PREFS"] = old
        self.assertEqual((code, "Kept in the campaign only" in out), (0, True))

    def test_confidential_name_goes_to_registries_only(self):
        S = sources.all_sources()
        use = names.wanted_sources({"brief": {**BRIEF, "confidential": True}}, S)
        self.assertEqual({S[k].channel for k in use}, {"legal", "legal-fr"})

    def test_rename_inventory_changes_nothing(self):
        p = os.path.join(self.dir, "compose.yml")
        with open(p, "w") as f:
            f.write("image: ghcr.io/me/old-name\nOLDNAME_KEY: 1\n")
        out = self.run_cli("rename", "oldname", "--dir", self.dir)[1]
        self.assertIn("containers", out)
        self.assertIn("OLDNAME_KEY", out)
        with open(p) as f:
            self.assertIn("old-name", f.read())

    # ---- a search taken up in another session: from its published page and the file of its opinions, nothing else
    def saved(self):
        with open(self.file, encoding="utf-8") as f:
            return json.load(f)

    def test_what_a_page_carries_is_checked(self):
        self.ready()
        c = self.campaign_now()
        page = os.path.join(self.dir, "x.html")
        inside = lambda s, kind="application/json": self.put_text(page, f'<script type="{kind}" id="campaign">{s}</script>')
        c.update(page="javascript:alert(1)", notes=[["far away", 1e300], ["before", -1e300], ["not a date", "x"], [5, 5], "loose", ["", 1], ["kept", 1767225600000]])
        c["names"]["drisse"]["reaction"] = ["yes", "why", 1e300]
        inside(json.dumps(c))
        self.assertEqual(self.run_cli("resume", page, "--replace")[0], 0)
        now = self.saved()
        self.assertEqual([t for t, _ in now["notes"]], ["far away", "before", "not a date", "kept"])
        self.assertNotIn("page", now)
        self.assertEqual(self.run_cli("note", "--from", "drisse")[0], 0)
        self.assertEqual(self.run_cli("board")[0], 0)
        self.assertEqual(self.run_cli("resume", page, "--replace", "--url", "http://example.org")[0], 2)
        self.run_cli("resume", page, "--replace", "--url", "https://claude.ai/artifact/abc")
        self.assertEqual(self.saved()["page"], "https://claude.ai/artifact/abc")
        old, board.HUGE = board.HUGE, 1000  # a page that unfolds without end is refused
        try:
            inside(board._pack({**c, "tastes": "x" * 5000}), "text/plain")
            self.assertIsNone(board.recover(page))
        finally:
            board.HUGE = old
        with open(os.path.join(self.dir, "far.json"), "w") as f:
            f.write(json.dumps({"name": "hublot", "verdict": "yes", "comment": "", "at": 1e300}))
        self.run_cli("answers", os.path.join(self.dir, "far.json"))
        self.assertLess(self.saved()["names"]["hublot"]["reaction"][2], 1e13)
        with open(os.path.join(self.dir, "deep.json"), "w") as f:
            f.write("[" * 200000 + "\n" + json.dumps({"name": "misaine", "verdict": "yes", "comment": ""}))
        self.run_cli("answers", os.path.join(self.dir, "deep.json"))
        self.assertEqual(self.saved()["names"]["misaine"]["reaction"][0], "yes")  # the lines around are still read
        inside('{"a":' * 200000)
        self.assertIsNone(board.recover(page))
        with open(page, "wb") as f:
            f.write(b"\x89PNG\xff\xfe" * 50)
        code, out = self.run_cli("resume", page, "--replace")
        self.assertEqual((code, "is not the web page of a naming board" in out), (2, True))  # a file that is no text is refused in words

    def put_text(self, path, text):
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def test_odd_notes_are_refused(self):
        self.ready()
        self.run_cli("react", "drisse", "note", "--why", "short ones")
        self.assertNotIn("opinion stays", self.run_cli("note", "--from", "drisse")[1])  # there was none
        for odd in (["--remove", "0"], ["\u200b"], ["   "], ["text", "--remove", "0"], [""], ["--from", ""]):
            self.assertEqual(self.run_cli("note", *odd)[0], 2, odd)
        self.assertEqual(len(self.saved()["notes"]), 1)

    def test_general_notes_stay_apart_from_the_names(self):
        self.ready()
        self.run_cli("react", "drisse", "yes", "--why", "two syllables, please")
        at = self.saved()["names"]["drisse"]["reaction"][2]
        self.assertIn("opinion stays", self.run_cli("note", "--from", "drisse")[1])
        self.run_cli("note", "no colour"); self.run_cli("note", "no colour")
        c = self.saved()
        self.assertEqual(c["names"]["drisse"]["reaction"][:2], ["yes", ""])
        self.assertGreater(c["names"]["drisse"]["reaction"][2], at)  # later than what the page may still hold
        self.assertEqual([t for t, _ in c["notes"]], ["two syllables, please", "no colour"])
        for form in ("md", "html"):
            with open(os.path.join(self.dir, "c-board." + form), encoding="utf-8") as f:
                self.assertIn("no colour", f.read())
        self.assertEqual(self.run_cli("note", "--from", "falun")[0], 2)  # no comment there
        self.assertEqual(self.run_cli("note", "--remove", "3")[0], 2)
        self.run_cli("note", "--remove", "1")
        said = self.run_cli("note")[1]
        self.assertEqual(("two syllables" in said, "no colour" in said), (False, True))

    def test_a_search_goes_on_in_another_session(self):
        self.ready()
        self.run_cli("note", "no colour")
        self.assertEqual(self.run_cli("board", "--url", "http://example.org/a")[0], 2)
        self.run_cli("board", "--url", "https://example.org/board")
        os.remove(self.file)
        said = self.run_cli("resume", os.path.join(self.dir, "c-board.html"))[1]
        self.assertIn("https://example.org/board", said)
        self.assertIn("no colour", said)
        docs = os.path.join(self.dir, "opinions.txt")  # one document a line, as the tool saves the database
        with open(docs, "w") as f:
            for n, v in (("drisse", "yes"), ("falun", "no")):
                f.write(json.dumps({"notice": "data", "data": {"at": 1767225720000, "comment": "", "name": n, "verdict": v}, "id": n, "updatedAt": "2026-01-01T00:02:00Z", "version": 1}) + "\n")
        self.assertIn("- drisse: yes", self.run_cli("answers", docs)[1])
        self.assertIn("No new opinion", self.run_cli("answers", docs)[1])
        self.assertEqual(self.saved()["page"], "https://example.org/board")

    def test_pages_of_earlier_versions_and_broken_ones(self):
        self.ready()
        page = os.path.join(self.dir, "c-board.html")
        with open(page, encoding="utf-8") as f:
            new = f.read()
        old = '<script type="application/json" id="campaign">' + json.dumps(self.saved()).replace("<", "\\u003c") + "</script>"
        for inside, code in ((old, 0), ('<script type="text/plain" id="campaign">AAAA</script>', 2), ('<script type="text/plain" id="campaign">\u00e9</script>', 2), ("", 2)):
            with open(page, "w", encoding="utf-8") as f:
                f.write(re.sub(r'<script type="text/plain" id="campaign">.*?</script>', lambda m: inside, new, flags=re.S))
            self.assertEqual(self.run_cli("resume", page, "--replace")[0], code, inside[:60])


class Registrar(Base):
    def play(self, sells, results):
        """sells: {domain: (for sale, kind)}; everything else is refused, as the registrar does for extensions it does not sell."""
        old, self.asked = domains.shop, []

        def shop(names):
            self.asked.append(names)
            return {n: (*sells.get(n, (False, "Not Available")), 10, 20) for n in names}
        domains.shop = shop
        try:
            return domains.settle(results)
        finally:
            domains.shop = old

    def test_it_lifts_doubt_only_where_it_sells(self):
        sells = {"zqxvkormel.io": (True, "Standard"), "a.io": (True, "Standard")}
        got = self.play(sells, {"a.io": ("?", ""), "b.io": ("?", ""), "a.fi": ("?", ""), "c.io": ("free", ""), "d.io": ("taken", "")})
        self.assertEqual({k: v[0] for k, v in got.items()}, {"a.io": "free", "b.io": "taken", "c.io": "?"})  # nothing concluded on .fi
        self.assertNotIn("d.io", self.asked[0])

    def test_one_call_for_all_and_the_witness_is_remembered(self):
        sells = {"zqxvkormel.io": (True, "Standard")}
        self.play(sells, {"a.io": ("?", ""), "b.io": ("?", "")})
        self.assertEqual(len(self.asked), 1)
        self.play(sells, {"c.io": ("?", "")})
        self.assertEqual(self.asked, [["c.io"]])

    def test_special_price_is_said(self):
        got = self.play({"zqxvkormel.ai": (True, "Standard"), "a.ai": (True, "Premium")}, {"a.ai": ("free", "")})
        self.assertIn("special price", got["a.ai"][1])
        old, domains.shop = domains.shop, lambda names: {n: (True, "Premium", 1650000, 110) if n == "q.ai" else (True, "Standard", 1, 1) for n in names}
        try:
            self.assertEqual(domains.settle({"q.ai": ("?", "")})["q.ai"][0], "taken")
        finally:
            domains.shop = old

    def survey(self, wanted, registrar=True):
        """Domains 'dns*' are in the DNS; the registrar sells .io only; the registries know nothing."""
        old = domains.shop, domains.delegated, domains.registry
        self.asked, self.registry = [], []

        def shop(names):
            self.asked.append(names)
            return {n: (n.endswith(".io") and not n.startswith("held"), "Standard", 10, 20) for n in names}
        domains.shop, domains.delegated = shop, lambda d: d.startswith("dns")
        domains.registry = lambda d, *a: self.registry.append(d) or (domains.FREE, "unknown to the registry")
        try:
            return domains.survey(wanted, {}, True, registrar)
        finally:
            domains.shop, domains.delegated, domains.registry = old

    def test_registries_only_see_what_the_registrar_left(self):
        got, late = self.survey(["dnsa.io", "a.io", "held.io", "a.fi", "نورapp.fr"])
        self.assertEqual({k: v[0] for k, v in got.items()}, {"dnsa.io": "taken", "a.io": "free", "held.io": "taken", "a.fi": "free", "نورapp.fr": "?"})
        self.assertEqual((self.registry, len(self.asked), late), (["a.fi"], 1, False))
        self.assertNotIn("dnsa.io", self.asked[0])

    def test_a_registrar_that_does_not_answer_is_a_passing_silence(self):
        old = domains.shop, domains.delegated
        domains.delegated = lambda d: False
        try:
            domains.shop = lambda names: {}
            got = domains.survey(["a.zz"], {})[0]
            self.assertEqual(got["a.zz"][:2], ["?", domains.MUTE])
            self.assertFalse(any(s in domains.MUTE for s in names.LASTING))
            domains.shop = lambda names: {n: (False, "", None, None) for n in names}  # it answers, and does not sell .zz
            got = domains.survey(["a.zz"], {})[0]
            self.assertTrue(any(s in got["a.zz"][1] for s in names.LASTING))
            domains.delegated = lambda d: None  # the network is closed
            for registrar in (True, False):
                self.assertEqual(domains.survey(["a.zz"], {}, True, registrar)[0]["a.zz"][:2], ["?", domains.DARK])
            self.assertFalse(any(s in domains.DARK for s in names.LASTING))
        finally:
            domains.shop, domains.delegated = old

    def test_without_the_registrar_the_registries_answer(self):
        self.survey(["a.io", "dnsa.io"], registrar=False)
        self.assertEqual((self.asked, self.registry), ([], ["a.io"]))

    def test_an_alphabet_the_registrar_may_not_take_is_not_taken(self):
        self.assertEqual(self.play({"zqxvkormel.io": (True, "Standard")}, {"\u0434\u043e\u043c.io": ("?", "")}), {})

    def test_answers_received_before_time_ran_out_are_kept(self):
        old, calls = (domains.delegated, domains.shop, domains.registry), []

        def shop(names):
            calls.append(names)
            if len(calls) > 1:
                raise net.OutOfTime
            return {n: (True, "Standard", 1, 1) for n in names}
        domains.delegated, domains.shop, domains.registry = lambda d: False, shop, lambda *a: self.fail("no time left")
        try:
            got, late = domains.survey([f"n{i}.io" for i in range(100)], {})
        finally:
            domains.delegated, domains.shop, domains.registry = old
        self.assertEqual((sum(v[0] == "free" for v in got.values()), sum(v == ["?", "not reached in this run", 0] for v in got.values()), late), (40, 60, True))

    def test_time_running_out_keeps_what_was_read(self):
        old = domains.delegated, domains.settle

        def delegated(d):
            if d == "b.io":
                raise net.OutOfTime
            return True

        def settle(results):
            raise net.OutOfTime
        domains.delegated, domains.settle = delegated, settle
        try:
            got, late = domains.survey(["a.io", "b.io"], {})
        finally:
            domains.delegated, domains.settle = old
        self.assertEqual((got["a.io"][0], got["b.io"], late), ("taken", ["?", "not reached in this run", 0], True))

    def test_a_price_of_zero_is_no_price(self):
        old, real = net.cached, domains.real_tlds
        net.cached = lambda *a, **k: json.dumps({"pricing": {"got": {"registration": "0.00", "renewal": "0.00"}, "fr": {"registration": "1,005.10", "renewal": "7"}, "x": {"registration": None, "renewal": "7"}}}).encode()
        domains.real_tlds = lambda: {"got", "fr", "x"}
        try:
            self.assertEqual(list(domains.prices()), ["fr"])
        finally:
            net.cached, domains.real_tlds = old, real

    def test_mixed_alphabets_are_left_out(self):
        self.assertEqual(domains.settle({"نورapp.fr": ("?", "")}), {})

    def test_silence_concludes_nothing(self):
        old, domains.shop = domains.shop, lambda names: {}
        try:
            self.assertEqual(domains.settle({"a.io": ("?", "")}), {})
        finally:
            domains.shop = old


class Prices(Base):
    """What an extension costs at the registrars the person named."""
    CATALOGUE = {"locale": {"currencyCode": "EUR", "taxRate": 20}, "plans": [
        {"planCode": "eu", "pricings": [
            {"mode": "create-default", "phase": 0, "price": 749000000, "promotions": [{"total": {"value": 599000000}, "endDate": "2999-12-31T23:59:59+01:00"}]},
            {"mode": "create-default", "phase": 1, "price": 859000000, "promotions": []}, {"mode": "restore-default", "phase": 1, "price": 599000000, "promotions": []},
            {"mode": "create-premium", "phase": 0, "price": 99999900000000, "promotions": []}]},
        {"planCode": "fr", "pricings": [
            {"mode": "create-default", "phase": 0, "price": 499000000, "promotions": [{"total": {"value": 100000000}, "endDate": "2020-01-01T00:00:00+01:00"}]},
            {"mode": "create-default", "phase": 1, "price": 779000000, "promotions": []}]},
        {"planCode": "odd", "pricings": []}]}

    def setUp(self):
        super().setUp()
        self.old, registrars.tariffs = net.fetch, TARIFFS
        self.asked = []

        def fetch(url, **k):
            self.asked.append(url)
            if "ovh" in url:
                return 200, json.dumps(self.CATALOGUE).encode()
            if "cfdomainpricing" in url:
                return 200, json.dumps({"com": {"registration": 11.17, "renewal": 11.17}, "eu": {"registration": 0, "renewal": 1}}).encode()
            if "porkbun" in url:
                return 200, json.dumps({"pricing": {"com": {"registration": "11.81", "renewal": "11.81"}, "fr": {"registration": "1", "renewal": "2"}}}).encode()
            return (200, b"COM\nEU\nFR\nMD") if "tlds-alpha" in url else (0, b"")
        net.fetch = fetch

    def tearDown(self):
        net.fetch = self.old

    def registrars(self, line):
        with open(os.environ["NAMING_PREFS"], "w") as f:
            f.write(f"# Naming preferences\n\n## Settings\n\n- My accounts (ignored in searches):\n- My registrars, the preferred one first (for instance OVH, Infomaniak): {line}\n- Reader: none\n")

    def test_the_setting_is_read(self):
        self.registrars("OVHcloud (DE), Infomaniak; Chez Moi")
        self.assertEqual(registrars.mine(), [("ovh", "OVH (DE)", "DE"), ("infomaniak", "Infomaniak", "FR"), (None, "Chez Moi", "FR")])
        self.registrars("")
        self.assertEqual(registrars.mine(), [])
        with open(os.environ["NAMING_PREFS"], "w") as f:
            f.write("- **My registrars**: Gandi and OVH (CA)\n")
        self.assertEqual([x[1] for x in registrars.mine()], ["Gandi", "OVH (CA)"])
        self.assertEqual(registrars.prices("ovh", "JP"), {})

    def test_the_price_is_the_one_of_their_registrar(self):
        self.registrars("OVH, Porkbun")
        cost, source = registrars.tariffs()
        self.assertEqual((cost["eu"], cost["fr"], cost["com"], source), ("5.99 € then 8.59 €/year before tax at OVH", "4.99 € then 7.79 €/year before tax at OVH", "$11.81 then $11.81/year at Porkbun", "OVH, Porkbun"))
        self.registrars("Infomaniak")  # its prices cannot be read: the public list, named
        self.assertEqual(registrars.tariffs()[0]["com"], "$11.81 then $11.81/year at Porkbun")

    def test_registrars_side_by_side(self):
        self.registrars("OVH, Infomaniak")
        out = self.run_cli("prices", "eu,md")[1]
        for part in ("| OVH | 5.99 € (7.19 €), on sale until 2999-12-31, 7.49 € otherwise | 8.59 € (10.31 €) | 5.99 € (7.19 €) |", "| Infomaniak | to read at https://www.infomaniak.com/", "| Cloudflare | not sold there |"):
            self.assertIn(part, out)
        self.assertFalse([u for u in self.asked if "infomaniak" in u])

    def test_a_list_that_changed_gives_no_price(self):
        self.CATALOGUE = {"error": "moved"}
        self.assertEqual(registrars.prices("ovh"), {})
        self.assertFalse(os.path.exists(os.path.join(net.cache_dir(), "ovh-FR.json")))
        self.assertEqual(registrars.prices("ovh", "XX"), {})

    def lists(self, com=11.17, day=None, many=600, odd=None):
        """Three whole lists, as the sites give them."""
        day = day or time.strftime("%Y-%m-%d")
        tlds = ["com"] + [f"t{n}" for n in range(many)]
        plan = lambda t: {"planCode": t, "pricings": [{"mode": "create-default", "phase": n, "price": 849000000, "promotions": []} for n in (0, 1)]}
        shops = {t: {"registration": com, "renewal": com, "updatedAt": day} for t in tlds}
        shops["t1"]["updatedAt"] = odd or day

        def fetch(url, **k):
            self.asked.append(url)
            return 200, (json.dumps({"locale": {"currencyCode": "EUR", "taxRate": 20}, "plans": [plan(t) for t in tlds]}) if "ovh" in url else
                         json.dumps(shops) if "cfdomainpricing" in url else json.dumps({"pricing": shops}) if "porkbun" in url else
                         "\n".join(tlds).upper()).encode()
        net.fetch = fetch
        for f in os.listdir(net.cache_dir()):
            os.remove(os.path.join(net.cache_dir(), f))

    def test_a_doubtful_list_is_said(self):
        self.registrars("Cloudflare")
        self.lists()
        out = self.run_cli("prices", "com")[1]
        self.assertNotIn("DOUBTFUL", out)
        self.assertEqual(registrars.tariffs()[1], "Cloudflare")
        self.lists(day="2025-01-01")  # still served, no longer refreshed
        out = self.run_cli("prices", "com")[1]
        self.assertIn("DOUBTFUL LIST, Cloudflare: copy not refreshed since 2025-01-01", out)
        self.assertIn("| $11.17 | $11.17 | ask | 2025-01-01 |", out)
        self.assertEqual(registrars.tariffs()[1], "Cloudflare (copy not refreshed since 2025-01-01)")
        self.lists(day="soon")
        self.assertEqual(registrars.faults("cloudflare", registrars.prices("cloudflare")), ["copy without a date"])
        for odd in ("unknown", "2099-01-01"):  # one odd line neither raises an alert nor hides an old copy
            self.lists(odd=odd)
            self.assertEqual(registrars.faults("cloudflare", registrars.prices("cloudflare")), [])
            self.lists(day="2025-01-01", odd=odd)
            self.assertEqual(registrars.faults("cloudflare", registrars.prices("cloudflare")), ["copy not refreshed since 2025-01-01"])
        self.lists(many=20)
        self.assertIn("DOUBTFUL LIST, OVH: only 21 extensions", self.run_cli("prices", "com")[1])
        self.lists(com=1117)  # cents given for dollars
        self.assertIn("not a likely price", registrars.faults("porkbun", registrars.prices("porkbun"))[0])

    def test_the_weekly_watch(self):
        here = os.path.join(ROOT, "tools")
        sys.path.insert(0, here)
        self.addCleanup(sys.path.remove, here)
        import price_lists
        def watch():
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                return price_lists.main(pause=0), out.getvalue()
        self.lists()
        self.assertEqual(watch()[0], 0)
        self.lists(day="2025-01-01")
        code, said = watch()
        self.assertEqual((code, sum("cfdomainpricing" in u for u in self.asked)), (1, 1 + price_lists.TRIES))  # downloaded again each time
        self.assertIn("::error::Cloudflare: copy not refreshed since 2025-01-01", said)
        self.assertNotIn("::error::OVH", said)
        whole, failed = net.fetch, []

        def once(url, **k):  # a passing failure is no alert
            if "ovh" in url and not failed:
                failed.append(url)
                return 503, b""
            return whole(url, **k)
        self.lists()
        whole, net.fetch = net.fetch, once
        self.assertEqual((watch()[0], len(failed)), (0, 1))
        whole = net.fetch = lambda url, **k: (0, b"")
        code, said = watch()
        self.assertEqual((code, said.count("::error::")), (1, 3))  # OVH, Cloudflare and IANA; Porkbun is not judged without IANA


class Marks(Base):
    def test_weighing(self):
        w = lambda *rows, **k: marks.weigh("phosphor", rows, [9, 42], **k)[0]
        self.assertEqual(w(("PHOSPHOR", [9], True)), "taken")
        self.assertEqual(w(("Fosfor", [42], True)), "taken")
        self.assertEqual(w(("PHOSPHOR", [], True)), "taken")  # unknown classes count as the same
        self.assertEqual(marks.weigh("Cyclo", [("Siclo", [9], True)], [9])[0], "taken")
        self.assertEqual(w(("PHOSPHOR", [33], True)), "close")
        self.assertEqual(w(("PHOSPHOR PARTNERS", [42], True)), "close")
        self.assertEqual(w(("PHOSPHOR", [9], False), ("BOULANGERIE", [9], True)), "free")
        self.assertEqual(w(("PHOSPHOR", [9], False), complete=False), "?")

    def mesh(self, rows, total=None, as_of=None):
        old = net.mcp, marks.coverage
        marks._asked.clear()
        net.mcp = lambda *a: None if rows is None else {"total": total or len(rows), "results": [{"mark_text": m, "status": s, "nice_classes": [9]} for m, s in rows]}
        marks.coverage = lambda: {"EU": as_of or time.strftime("%Y-%m-01")}
        try:
            return marks.markmesh("drisse", "EU", [9])[0], marks.markmesh("drisse", "JP", [9])[0]
        finally:
            net.mcp, marks.coverage = old

    def test_never_free_without_proof(self):
        self.assertEqual(self.mesh([("Drisse", "registered")])[0], "taken")
        self.assertEqual(self.mesh([("Drisse", s) for s in ("abandoned", "refused", "expired")])[0], "free")
        self.assertEqual(self.mesh([("Drisse", "expired")] * 10, total=40)[0], "?")  # thirty more were not shown
        self.assertEqual(self.mesh([], as_of="2020-01-01")[0], "?")
        self.assertEqual(self.mesh(None)[0], "?")
        self.assertEqual(self.mesh([])[1], "?")  # register not covered

    def test_a_mark_under_attack_is_still_in_force(self):
        for s in ("Suspended", "Amended", "Invalidity proceeding pending", "Revocation proceeding pending", "cancellation_pending", "Partially cancelled", "Refused in part",
                  "Registered, expires 2030-01-01", "Opposition withdrawn", "Opposition rejetée", "Retrait de l'opposition", "Registered - cancellation filed", "Under cancellation",
                  "Cancellation rejected", "Provisional refusal", "Appeal withdrawn", "Demande de radiation", "Demande en nullité rejetée", "Demande en déchéance totale",
                  "Invalidation rejected", "Partly cancelled", "Cancelled for some goods", "Refusal withdrawn", "Registration renewal deadline 2030", "Not refused", "Cancelled - in part", "Cancelled (class 9)", "Refused (provisional)", "Expired - renewal possible", "Cancelled/Registered", "Retrait total rejeté", "Retrait", "Renonciation annulée", "Demande d'une renonciation totale", "Refused, appeal pending", "Registration cancelled, proceeding pending", "", "Interruption of proceeding", "Marque enregistrée", "Renouvellement demandé", None):
            self.assertTrue(marks.in_force(s), s)
            self.assertEqual(self.mesh([("Drisse", s)])[0], "taken", s)
        for s in ("Ended", "registration_ended", "Dead", "Expired", "Lapsed", "Registration cancelled", "Registration surrendered", "Application withdrawn", "Application refused", "Invalidated", "Abandoned", "Revoked", "Removed", "Cancelled", "CANCELED", "Marque ayant fait l’objet d’un retrait total", "Withdrawn by owner",
                  "Demande totalement rejetée", "Marque ayant fait l'objet d'un retrait total", "Marque ayant fait l'objet d'une renonciation totale", "Marque annulée", "Marque déchue", "Marque expirée", "Enregistrement expiré", "Radiée"):
            self.assertFalse(marks.in_force(s), s)

    def test_one_register_a_question_and_no_question_twice(self):
        old, asked = (net.mcp, marks.coverage), []

        def play(url, tool, args):
            asked.append(args["input"]["offices"])
            return {"total": 1, "results": [{"mark_text": "Drisse", "status": "registered", "nice_classes": [9]}]}
        net.mcp, marks.coverage = play, lambda: {o: time.strftime("%Y-%m-01") for o in ("EU", "WO")}
        marks._asked.clear()
        try:
            self.assertEqual([marks.markmesh("drisse", o, [9])[0] for o in ("EU", "WO", "EU")], ["taken"] * 3)
        finally:
            net.mcp, marks.coverage = old
            marks._asked.clear()
        self.assertEqual(asked, [["EU"], ["WO"]])

    def test_a_longer_mark_in_the_classes_is_not_hidden_by_one_elsewhere(self):
        state, detail = marks.weigh("boussole", [("Boussole", [33], True), ("Boussole Cuisine", [42], True)], [41, 42])
        self.assertEqual(state, "close")
        self.assertTrue(detail.startswith("close, in your classes: Boussole Cuisine"), detail)
        self.assertIn("in other classes: Boussole", detail)
        self.assertIn("dans d'autres classes", board.told(detail, board.TEXT["fr"]))

    def test_the_weightiest_reader_is_kept_and_silence_erases_nothing(self):
        def lost(n):
            raise OSError
        say = lambda state: lambda n: (state, state)
        for readers, state in ((("close", "taken"), "taken"), (("taken", "free"), "taken"), (("?", "close"), "close"), (("free", "?"), "free"), (("?", "?"), "?")):
            self.assertEqual(sources.worst(*map(say, readers))("cyclo")[0], state, readers)
        self.assertEqual(sources.worst(lost, say("taken"))("cyclo")[0], "taken")

        def late(n):
            raise net.OutOfTime
        self.assertEqual(sources.worst(say("taken"), late)("cyclo")[0], "taken")  # nothing weighs more: the slow reader is not waited for
        both = sources.worst(lambda n: ("close", "in other classes: Boussole (cl. 33)"), lambda n: ("close", "close, in your classes: Boussole Cuisine (cl. 42)"))("boussole")
        self.assertEqual(both, ("close", "close, in your classes: Boussole Cuisine (cl. 42) / in other classes: Boussole (cl. 33)"))

    def test_three_long_answers_are_all_told_even_after_a_resume(self):
        long = lambda who: lambda n: ("close", f"close, in your classes: {who} " + "x" * 300)
        src = sources.Source("legal-fr", sources.worst(long("ONE"), long("TWO"), long("THREE")), None, True)
        detail = sources.ask("trademarks-fr", src, "my-name")[1]
        for who in ("ONE", "TWO", "THREE"):
            self.assertIn(who, detail)
        self.assertLessEqual(len(detail), net.DETAIL)
        self.assertEqual(sources.worst(lambda n: ("?", "no answer"), lambda n: ("?", "not applicable"))("x"), ("?", "no answer"))

    def test_the_quick_check_reads_one_reader_the_full_check_both(self):
        for o, k in ((marks, "markmesh"), (marks, "markbase"), (marks, "has_inpi"), (sources, "trademarks_fr")):
            self.addCleanup(setattr, o, k, getattr(o, k))
        marks.has_inpi = lambda: False
        sources.trademarks_fr = lambda classes: lambda n: ("close", "weekly list")
        marks.markbase = lambda n, o, c: ("free", "")
        marks.markmesh = lambda n, o, c: ("taken", "monthly copy")
        self.addCleanup(net.shared_state, "selftest.json", lambda d: d.clear())
        net.shared_state("selftest.json", lambda d: d.update({k: [True, time.time() + 900] for k in (sources.LIST_FR, *sources.MARKMESH.values(), sources.QUICK_US)}))
        got = {q: {k: S[k].check("cyclo")[0] for k in ("trademarks-fr", "trademarks-us")} for q in (True, False) for S in [sources.all_sources([9], ["FR", "US"], q)]}
        self.assertEqual(got, {True: {"trademarks-fr": "close", "trademarks-us": "free"}, False: {"trademarks-fr": "taken", "trademarks-us": "taken"}})

    def test_markmesh_is_left_alone_unless_the_use_is_professional(self):
        """Its terms admit no other use: not one question, the self-test included."""
        for o, k in ((net, "mcp"), (marks, "coverage"), (marks, "markbase"), (marks, "has_inpi"), (sources, "trademarks_fr")):
            self.addCleanup(setattr, o, k, getattr(o, k))
        self.addCleanup(net.shared_state, "selftest.json", lambda d: d.clear())
        net.shared_state("selftest.json", lambda d: d.clear())
        asked = []
        net.mcp, marks.coverage = lambda url, *a: asked.append(url), lambda: asked.append("coverage")
        marks.has_inpi = lambda: False
        good = lambda n, *a: ("taken" if n in ("carrefour", "swatch") else "free", "")
        marks.markbase, sources.trademarks_fr = good, lambda classes: good
        L = [f"trademarks-{o}" for o in ("fr", "us", "eu", "wo", "jp")]
        for quick in (True, False):
            S = sources.all_sources([9], ["FR", "US", "EU", "WO", "JP"], quick, professional=False)
            got = {k: sources.ask(k, S[k], "drisse") for k in L}
            self.assertEqual([v[0] for v in got.values()], ["free", "free", "?", "?", "?"])
            self.assertEqual([marks.MISSING in got[k][1] for k in L[:2]], [not quick] * 2)  # said, not hidden
            self.assertTrue(all(marks.RESERVED in got[k][1] for k in L[2:]))
            self.assertEqual(sources.ask("trademarks-fr", S["trademarks-fr"], "carrefour")[0], "taken")
        self.assertEqual(asked, [])
        marks._asked.clear()
        self.assertEqual(sources.ask("trademarks-jp", sources.all_sources([9], ["JP"])["trademarks-jp"], "drisse")[0], "?")
        self.assertTrue(asked)  # the trap does catch it

    def test_who_counts_as_professional(self):
        pro = lambda **b: names.professional({**BRIEF, **b})
        self.assertEqual([pro(exposure=e) for e in names.EXPOSURE], [e == "commercial" for e in names.EXPOSURE])
        self.assertEqual([pro(professional=True), pro(exposure="commercial", professional=False)], [True, False])
        seen, old = [], sources.all_sources
        self.addCleanup(setattr, sources, "all_sources", old)
        sources.all_sources = lambda *a, **k: seen.append(k.get("professional", a[3] if len(a) > 3 else None)) or {}
        names.known_sources({"brief": BRIEF})
        names.known_sources({"brief": {**BRIEF, "professional": True}})
        self.run_cli("quick", "drisse", "--markets", "FR")
        self.run_cli("quick", "drisse", "--markets", "FR", "--professional")
        self.assertEqual(seen, [False, True, False, True])

    def test_the_quick_reader_has_a_self_test_of_its_own(self):
        for o, k in ((marks, "markmesh"), (marks, "markbase")):
            self.addCleanup(setattr, o, k, getattr(o, k))
        marks.markbase = lambda n, o, c: ("?", "")  # down
        marks.markmesh = lambda n, o, c: ("free" if n == sources.WITNESS else "taken", "")
        self.assertEqual(sources.ask("trademarks-us", sources.all_sources([9], ["US"], quick=True)["trademarks-us"], "drisse")[0], "?")
        self.assertEqual(sources.ask("trademarks-us", sources.all_sources([9], ["US"])["trademarks-us"], "drisse")[0], "taken")
        marks.markbase = lambda n, o, c: ("free", "")  # empty answers to everything
        net.shared_state("selftest.json", lambda d: d.pop(sources.QUICK_US))
        self.assertEqual(sources.ask("trademarks-us", sources.all_sources([9], ["US"], quick=True)["trademarks-us"], "drisse")[0], "?")

    def test_a_reader_that_finds_nothing_is_not_vouched_for_by_the_other(self):
        for o, k in ((marks, "markmesh"), (marks, "markbase"), (marks, "has_inpi"), (sources, "trademarks_fr"), (sources, "companies_state"), (sources, "companies_copy")):
            self.addCleanup(setattr, o, k, getattr(o, k))
        self.addCleanup(net.shared_state, "selftest.json", lambda d: d.clear())
        marks.has_inpi = lambda: False
        good = lambda n, *a: ("taken" if n in ("carrefour", "swatch") else "free", "")
        empty, down = lambda n, *a: ("free", ""), lambda n, *a: ("?", "status 429")
        for key, first, second in (("trademarks-fr", "trademarks_fr", "markmesh"), ("trademarks-us", "markmesh", "markbase"), ("companies-fr", "companies_state", "companies_copy")):
            for a, b, said in ((good, good, "free"), (good, down, "free"), (down, good, "free"), (empty, good, "free"), (down, empty, "?"), (empty, down, "?"), (empty, empty, "?")):
                net.shared_state("selftest.json", lambda d: d.clear())
                for name, read in ((first, a), (second, b)):
                    setattr(marks if name.startswith("mark") else sources, name, (lambda classes, read=read: read) if name == "trademarks_fr" else read)
                S = sources.all_sources([9], ["FR", "US"])
                self.assertEqual(sources.ask(key, S[key], "drisse")[0], said, (key, said))
                if key == "trademarks-fr":
                    self.assertEqual(sources.ask(key, sources.all_sources([9], ["FR"], quick=True)[key], "drisse")[0], said, "quick")
                # answers well on the day of the test, then falls silent: the empty one is not left alone to say "free"
                if (a, b) == (good, down):
                    setattr(marks if first.startswith("mark") else sources, first, (lambda classes: down) if first == "trademarks_fr" else down)
                    setattr(marks if second.startswith("mark") else sources, second, empty)
                    net.shared_state("selftest.json", lambda d: [d.pop(k) for k in list(d) if not d[k][0]])
                    S = sources.all_sources([9], ["FR", "US"])
                    self.assertEqual(sources.ask(key, S[key], "drisse")[0], "?", key)
        self.assertEqual(set(S["trademarks-fr"].readers), {sources.LIST_FR, sources.MARKMESH["trademarks-fr"]})
        self.addCleanup(setattr, domains, "sold", domains.sold)
        domains.sold = lambda t: ({x: True for x in t}, {})
        self.addCleanup(setattr, sources, "believed", sources.believed)
        sources.believed = lambda k, src: k != sources.MARKMESH["trademarks-fr"]
        out = self.run_cli("selftest", "--professional")[1]
        self.assertEqual([x.split(None, 1)[1] for x in out.splitlines() if x.startswith("FAILED")], ["trademarks-fr, MarkMesh"])  # named, and not its neighbour

    def test_a_self_test_tells_an_old_copy_from_silence_and_from_a_wrong_reader(self):
        for o, k in ((marks, "markbase"), (marks, "has_inpi"), (marks, "coverage"), (marks, "_ask"), (sources, "trademarks_fr")):
            self.addCleanup(setattr, o, k, getattr(o, k))
        self.addCleanup(net.shared_state, "selftest.json", lambda d: d.clear())
        marks.has_inpi = lambda: False
        good = lambda n, *a: ("taken" if n in ("carrefour", "swatch") else "free", "")
        sources.trademarks_fr, marks.markbase = lambda classes: good, good
        # what MarkMesh finds or not, and how old its copy is; what is said of a mark it alone knows, then of a name nobody has: where it is alone, then where another reader answers
        full = lambda n: n in ("carrefour", "swatch", "drisse")
        wrong_then_mute = lambda n: None if n == sources.WITNESS else True  # finds whatever it is asked, and one question of the test meets silence
        mute_then_wrong = lambda n: None if n in ("carrefour", "swatch") else True
        for finds, days, alone, joined in ((full, 9, "taken free", "taken free"), (full, 300, "taken ?", "taken free"), (lambda n: False, 9, "? ?", "free free"), (lambda n: True, 9, "? ?", "free free"),
                                           (lambda n: None, 9, "? ?", "free free"), (wrong_then_mute, 9, "? ?", "free free"), (mute_then_wrong, 9, "? ?", "free free")):
            day = (datetime.date.today() - datetime.timedelta(days)).isoformat()
            marks.coverage = lambda: {o: day for o in ("FR", "US", "GB")}
            marks._ask = lambda n, o: {None: None, True: {"total": 1, "results": [{"mark_text": n, "status": "registered", "nice_classes": [9]}]}, False: {"total": 0, "results": []}}[finds(n)]
            for key in ("trademarks-gb", "trademarks-fr", "trademarks-us"):
                net.shared_state("selftest.json", lambda d: d.clear())
                S = sources.all_sources([9], ["FR", "US", "GB"])
                got = [sources.ask(key, S[key], n) for n in ("drisse", "gabier")]
                self.assertEqual(" ".join(s for s, _ in got), alone if key == "trademarks-gb" else joined, (key, days))
                if key != "trademarks-gb":
                    self.assertEqual(marks.MISSING in got[1][1], (finds, days) != (full, 9), key)  # a "free" that lacks a reader says so
                elif days == 300:
                    self.assertIn(marks.TOO_OLD, got[1][1])
        marks._ask = lambda n, o: None if n == mute else {"total": 0, "results": []}
        marks.coverage = lambda: {o: datetime.date.today().isoformat() for o in ("FR", "US")}
        net.shared_state("selftest.json", lambda d: d.update({k: [True, time.time() + 99] for k in (sources.LIST_FR, *sources.MARKMESH.values(), sources.QUICK_US)}))
        for mute in ("my-tool", "mytool"):  # either spelling
            for key in ("trademarks-fr", "trademarks-us"):
                state, detail = sources.ask(key, sources.all_sources([9], ["FR", "US"])[key], "my-tool")
                self.assertEqual((state, marks.MISSING in detail), ("free", True), (mute, key))

    def test_a_silent_source_is_tested_again_a_minute_later_a_wrong_one_a_quarter_of_an_hour(self):
        self.addCleanup(net.shared_state, "selftest.json", lambda d: d.clear())
        for known, invented, wait in ((("taken", ""), ("free", ""), 86400), (("taken", ""), ("?", "copy of 2025-12, " + marks.TOO_OLD), 86400), (("taken", ""), ("?", "status 0"), 60), (("?", ""), ("free", ""), 60),
                                      (("?", ""), ("?", "copy of 2025-12, " + marks.TOO_OLD), 60), (("free", ""), ("free", ""), 900), (("taken", ""), ("taken", ""), 900)):
            net.shared_state("selftest.json", lambda d: d.clear())
            self.assertEqual(sources.believed("x", sources.Source("", lambda n: invented if n == sources.WITNESS else known, "swatch", True)), wait == 86400)
            self.assertAlmostEqual(net.shared_state("selftest.json", lambda d: d["x"][1]) - time.time(), wait, delta=5)

    def test_every_register_read_before_an_opinion_has_its_words(self):
        for lang in ("en", "fr"):
            for kind in ("close_fr", "close_us", "no_marks_fr", "no_marks_us", "no_companies", "company"):
                self.assertTrue(board.TEXT[lang].get("l_" + kind), (lang, kind))

    def test_the_full_plan_counts_every_question_to_markmesh(self):
        self.addCleanup(setattr, marks, "has_inpi", marks.has_inpi)
        marks.has_inpi = lambda: False
        c = {"brief": {"exposure": "commercial", "channels": ["domain"], "markets": ["FR"], "classes": [9]}, "tlds": []}
        now = time.time()
        said = lambda L: names.plan(c, L, True)[1]
        L = [{"name": f"n{i}"} for i in range(4)]
        self.assertIn("trade marks: 18 questions", said(L))  # FR, EU, WO for each, and their self-tests: 2 each
        self.assertIn("trade marks: 18 questions", said([{**x, "screen": {"trademarks-fr": ["close", "", now]}} for x in L]))  # asked again
        self.assertIn("trade marks: 14 questions", said([{**x, "screen": {"trademarks-fr": ["taken", "", now]}} for x in L]))
        self.assertIn("trade marks: 18 questions", said([{**x, "full": {k: ["free", "", now - 90000] for k in ("trademarks-fr", "trademarks-eu", "trademarks-wo")}} for x in L]))  # a day old
        self.assertIn("trade marks: 18 questions", said([{"name": "λογο" + "ς" * i} for i in range(4)]))  # any alphabet
        self.addCleanup(net.shared_state, "selftest.json", lambda d: d.clear())
        net.shared_state("selftest.json", lambda d: d.__setitem__(sources.LIST_FR, [True, now + 900]))
        self.assertIn("trade marks: 18 questions", said(L))  # the quick check tested the list, MarkMesh is still to be tested
        net.shared_state("selftest.json", lambda d: d.clear())
        plain = {**c, "brief": {**c["brief"], "trade_marks": "ignore", "channels": ["github"]}}
        self.addCleanup(setattr, net, "TOKEN", net.TOKEN)
        self.addCleanup(setattr, net, "gh_ready", net.gh_ready)
        net.TOKEN, net.gh_ready = "", lambda: False
        greek = [{"name": "λογο" + "ς" * i} for i in range(16)]
        self.assertIn("GitHub: 16 questions", names.plan(plain, greek, True)[1])  # accounts there are plain letters only
        marks.has_inpi = net.gh_ready = lambda: True
        self.assertIn("trade marks: 15 questions", said([{"name": f"n{i}", "full": {k: ["free", "", now] for k in ("trademarks-eu", "trademarks-wo")}, "screen": {}} for i in range(9)]))
        only_wo = lambda n: {"name": n, "full": {k: ["free", "", now] for k in ("trademarks-eu", "trademarks-fr")}, "screen": {}}
        self.addCleanup(net.shared_state, "selftest.json", lambda d: d.clear())
        net.shared_state("selftest.json", lambda d: d.update({k: [True, now + 900] for k in (sources.LIST_FR, *sources.MARKMESH.values(), "trademarks-eu", "trademarks-wo")}))  # tested today: INPI's sign-in makes the difference
        self.assertIn("INPI: 13 questions", said([only_wo(f"n{i}") for i in range(9)] + [only_wo("my-n")]))  # both spellings of the last, and the sign-in: 11 + 2

    def test_free_in_the_us_is_confirmed_by_the_daily_copy(self):
        old = marks.markmesh, marks.markbase
        marks.markmesh, marks.markbase = lambda *a: ("free", ""), lambda *a: ("taken", "filed yesterday")
        try:
            self.assertEqual(marks.register("US", [9])("drisse")[0], "taken")
            marks.markbase = lambda *a: ("?", "")
            self.assertEqual(marks.register("US", [9])("drisse")[0], "free")
        finally:
            marks.markmesh, marks.markbase = old

    def test_dead_american_marks_follow_the_office_table(self):
        old = net.fetch_json
        try:
            for code, state in ((606, "free"), (709, "free"), (968, "free"), (616, "taken"), (700, "taken"), (999, "taken")):
                net.fetch_json = lambda *a, **k: (200, {"total_hits": 1, "hits": [{"word_mark": "drisse", "international_codes": "9", "status_code": code}]})
                self.assertEqual(marks.markbase("drisse", "US", [9])[0], state, code)
        finally:
            net.fetch_json = old

    def test_an_international_mark_is_a_reserve(self):
        old = net.mcp, marks.coverage
        net.mcp = lambda *a: {"total": 1, "results": [{"mark_text": "Drisse", "status": "registered", "nice_classes": [9]}]}
        marks.coverage = lambda: {"WO": time.strftime("%Y-%m-01")}
        try:
            self.assertEqual(marks.register("WO", [9])("drisse")[0], "close")
        finally:
            net.mcp, marks.coverage = old

    def test_inpi_session_follows_the_documented_flow(self):
        calls, xml = [], """<trademarkSearch><metadata><count>1</count></metadata><results><result documentId="1"><fields>
            <field name="ukey"><value>CTMARK|1</value></field><field name="Mark"><value>L&amp;amp;apos;Drisse</value></field><field name="ClassNumber"><value>9</value><value>42</value></field>
            <field name="MarkCurrentStatusCode"><value>Marque enregistr\u00e9e</value></field></fields></result></results></trademarkSearch>"""

        class Inpi(http.server.BaseHTTPRequestHandler):
            def answer(self, code, body=b"", cookies=()):
                self.send_response(code)
                for c in cookies:
                    self.send_header("Set-Cookie", c)
                self.end_headers(); self.wfile.write(body)

            def do_GET(self):
                self.answer(401, cookies=["XSRF-TOKEN=x1; Path=/"])

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append((self.path, body, dict(self.headers)))
                if self.path == "/auth/login":
                    ok = self.headers["X-XSRF-TOKEN"] == "x1" and body["password"] == "secret"
                    return self.answer(200, b'{"access_token": "jwt"}', ["access_token=jwt; Path=/", "refresh_token=r; Path=/"]) if ok else self.answer(401)
                self.answer(200 if self.headers["Authorization"] == "Bearer jwt" and "refresh_token=r" in self.headers["Cookie"] else 403, xml.encode())

            def log_message(self, *a):
                pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Inpi)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        old = marks.INPI[0]
        marks.INPI[0] = f"http://127.0.0.1:{srv.server_port}"
        net.PACE[marks.INPI[0][7:]] = (100, 60, 0)
        os.environ.update(INPI_USERNAME="me", INPI_PASSWORD="secret")
        try:
            self.assertEqual(marks.inpi("l'drisse", "EU", [9])[0], "taken")
            self.assertEqual(calls[-1][1]["collections"], ["FR", "EU", "WO"])
            self.assertEqual([marks.inpi("l'drisse", o, [9])[0] for o in ("FR", "WO")], ["free", "free"])
            self.assertEqual(len(calls), 2)  # sign-in, then one question for the three registers
            self.assertIn("[Mark=L DRISSE] ET [ExpiryDate=", calls[-1][1]["query"])
            marks._session.clear(); os.environ["INPI_PASSWORD"] = "wrong"
            tries = len(calls)
            for o in ("EU", "FR", "WO"):
                self.assertEqual(marks.inpi("drisse", o, [9]), ("?", "INPI sign-in refused"))
            self.assertEqual(len(calls), tries + 1)  # a wrong password is sent once, not until the account is locked
        finally:
            marks.INPI[0] = old; marks._session.clear(); marks._found.clear(); srv.shutdown(); srv.server_close()
            del os.environ["INPI_USERNAME"], os.environ["INPI_PASSWORD"]


    def inpi_says(self, answer):
        """INPI replaced by a function (registers asked) -> (status, body); returns the questions asked."""
        asked = []

        def fake(path, body=None, **headers):
            asked.append(tuple(body["collections"]))
            return (*answer(asked[-1]), [])
        old = marks._inpi, marks.has_inpi, marks.inpi_login
        marks._inpi, marks.has_inpi, marks.inpi_login = fake, lambda: True, lambda: {"Authorization": "x"}

        def back():
            marks._inpi, marks.has_inpi, marks.inpi_login = old
            marks._found.clear()
        self.addCleanup(back)
        return asked

    @staticmethod
    def inpi_xml(count, *rows):
        return "".join([f"<count>{count}</count>"] + [f'<result><fields><field name="ukey"><value>{k}|1</value></field><field name="Mark"><value>{m}</value></field>'
                       f'<field name="ClassNumber"><value>{c}</value></field><field name="MarkCurrentStatusCode"><value>{"".join(s)}</value></field></fields></result>' for k, m, c, *s in rows]).encode()

    def test_inpi_leaves_out_a_mark_that_is_over(self):
        for status, state in (("Demande totalement rejetée", "free"), ("Marque ayant fait l'objet d'un retrait total", "free"), ("Marque renouvelée", "taken")):
            marks._found.clear()
            self.inpi_says(lambda o: (200, self.inpi_xml(1, ("FMARK", "DRISSE", 9, status))))
            self.assertEqual(marks.inpi("drisse", "FR", [9])[0], state, status)

    def test_inpi_gives_each_mark_to_its_register(self):
        asked = self.inpi_says(lambda o: (200, self.inpi_xml(3, ("FMARK", "DRISSE", 9), ("CTMARK", "DRISSE PARTNERS", 42), ("TMINT", "DRISSE", 25))))
        self.assertEqual([marks.inpi("drisse", o, [9, 42])[0] for o in ("FR", "EU", "WO")], ["taken", "close", "close"])
        self.assertEqual(len(asked), 1)

    def test_inpi_asks_one_register_alone_when_the_common_answer_is_not_enough(self):
        def cut(offices):  # more marks than shown: only the register asked alone is whole
            return 200, self.inpi_xml(1105, ("FMARK", "ORANGE CRUSH", 9)) if len(offices) > 1 else self.inpi_xml(1, ("CTMARK", "ORANGE", 9))
        asked = self.inpi_says(cut)
        self.assertEqual(marks.inpi("orange", "EU", [9])[0], "taken")
        self.assertEqual(asked, [("FR", "EU", "WO")] * 2 + [("EU",)])  # the second time in the classes only
        marks._found.clear(); asked.clear()
        marks._inpi = (lambda inner: lambda path, body=None, **h: (asked.append(tuple(body["collections"])), (200, inner, []))[1])(self.inpi_xml(1, ("NEWMARK", "ORANGE", 9)))
        self.assertEqual(marks.inpi("orange", "EU", [9])[0], "taken")  # an unknown origin is never read as "nothing here"
        self.assertEqual(asked, [("FR", "EU", "WO"), ("EU",)])

    def test_inpi_reads_a_very_common_word_in_the_classes(self):
        self.inpi_says(lambda o: None)
        questions = []

        def fake(path, body=None, **headers):
            questions.append(body["query"].split("99991231]")[1])
            rows = [("CTMARK", "ORANGE", 9), ("FMARK", "GRANIT", 42)] if "ClassNumber" in body["query"] else [("CTMARK", "ORANGE CRUSH", 32)]
            return 200, self.inpi_xml(len(rows) if "ClassNumber" in body["query"] else 1180, *rows), []
        marks._inpi = fake
        self.assertEqual(marks.inpi("orange", "EU", [9, 42])[0], "taken")
        self.assertEqual(questions, ["", " ET ([ClassNumber=9] OU [ClassNumber=42])"])
        self.assertEqual(marks.inpi("orange", "FR", [9, 42])[0], "?")  # nothing in the classes, and the same name elsewhere was not shown
        questions.clear(); marks._found.clear()
        marks.inpi("orange", "EU", [9])
        self.assertEqual(questions[1], " ET [ClassNumber=9]")

    def test_an_inpi_account_adds_what_it_finds_and_changes_nothing_else(self):
        for o, k in ((marks, "has_inpi"), (marks, "inpi"), (marks, "markmesh"), (sources, "trademarks_fr")):
            self.addCleanup(setattr, o, k, getattr(o, k))
        marks.has_inpi = lambda: True
        known = {"swatch": "taken", "carrefour": "taken", sources.WITNESS: "free"}

        def late():
            raise net.OutOfTime
        # what INPI finds, what the readers that hear the sound say, and the answer for France, the EU and the world
        for inpi, others, said in (("free", "taken", "taken taken close"), ("taken", "free", "taken taken close"), ("close", "free", "close close close"), ("close", "taken", "taken taken close"),
                                   ("free", "free", "free free free"), ("?", "free", "free free free"),
                                   ("late", "free", "free free free"), ("late", "close", "close close close"), ("broken", "free", "free free free"),  # its queue is long for very common words
                                   ("free", "down", "? ? ?"),  # INPI looks for the word: a mark one letter shorter is not in its answer, so it proves no name free
                                   ("taken", "down", "taken taken close"),  # what it found stands, whatever the self-test of the others
                                   ("free", "empty", "? ? ?")):  # nor does it vouch for a reader that finds nothing, ever
            answer = lambda n, *a: ("?" if others == "down" else "free" if others == "empty" else known.get(n, others), "x")
            marks.inpi, marks.markmesh, sources.trademarks_fr = lambda n, o, c: late() if inpi == "late" else {}[n] if inpi == "broken" else (inpi, "nearest: BOUSSE"), answer, lambda classes: answer
            net.shared_state("selftest.json", lambda d: d.clear())
            S = sources.all_sources([7], ["EU", "FR", "WO"])
            self.assertEqual(" ".join(sources.ask(k, S[k], "boussole")[0] for k in ("trademarks-fr", "trademarks-eu", "trademarks-wo")), said, (inpi, others))
            if inpi in ("late", "broken"):
                self.assertIn("INPI gave no answer", sources.ask("trademarks-eu", S["trademarks-eu"], "boussole")[1])
            if inpi == "free":
                self.assertNotIn("INPI gave no answer", sources.ask("trademarks-eu", S["trademarks-eu"], "boussole")[1])  # it did answer
                self.assertIn("sound not looked for at INPI; nearest: BOUSSE", S["trademarks-eu"].account("boussole")[1])
        asked = []
        marks.inpi, marks.markmesh = lambda *a: asked.append("INPI") or ("free", ""), lambda n, *a: asked.append("MarkMesh") or ({**known, "boussole": "close"}[n], "")
        net.shared_state("selftest.json", lambda d: d.clear())
        sources.ask("trademarks-eu", sources.all_sources([7], ["EU"])["trademarks-eu"], "boussole")
        self.assertEqual(asked, ["MarkMesh"] * 3 + ["INPI"])  # the account last: the others keep their time
        self.assertIsNone(sources.all_sources([7], ["FR"], quick=True)["trademarks-fr"].account)  # it waits for an opinion

    def test_inpi_asks_one_register_in_the_classes_and_stops_at_a_refusal(self):
        questions = []

        def says(status):
            def fake(path, body=None, **headers):
                questions.append((len(body["collections"]), "ClassNumber" in body["query"]))
                whole = questions[-1] == (1, True)
                return status, self.inpi_xml(1 if whole else 900, ("CTMARK", "ORANGE", 9) if whole else ("CTMARK", "ORANGE CRUSH", 32)), []
            return fake
        self.inpi_says(lambda o: None)
        marks._inpi = says(200)
        self.assertEqual(marks.inpi("orange", "EU", [9])[0], "taken")
        self.assertEqual(questions, [(3, False), (3, True), (1, True)])
        questions.clear(); marks._found.clear()
        marks._inpi = says(500)
        self.assertEqual(marks.inpi("orange", "EU", [9]), ("?", "INPI, status 500"))
        self.assertEqual(len(questions), 1)

    def test_an_escaped_mark_is_read_as_written(self):
        for raw, mark in (("L&apos;Atelier", "L'Atelier"), ("L&amp;amp;apos;Atelier", "L'Atelier"), ("Pen&amp;notes", "Pen&notes"), ("DRISSE&amp;LTD", "DRISSE&LTD"), ("Pen&amp;notes;Co", "Pen&notes;Co")):
            self.assertEqual(marks._plain(raw), mark)

    def test_inpi_never_says_free_on_a_cut_answer(self):
        self.inpi_says(lambda o: (200, self.inpi_xml(471, ("FMARK", "ORANGE CRUSH", 9))))
        self.assertEqual(marks.inpi("orange", "FR", [9])[0], "?")

    def inpi_refuses(self, signed_in, code=405):
        """An INPI that answers this code to everything, or cuts the line for 0; MarkMesh says free. Returns the calls it received."""
        calls = []

        class Refuses(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                calls.append(self.path)
                if code:
                    self.send_response(code); self.end_headers()
            do_POST = do_GET

            def log_message(self, *a):
                pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Refuses)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        old = marks.INPI[0], marks.has_inpi, marks.inpi_login, marks.inpi_account, marks.markmesh
        marks.INPI[0] = f"http://127.0.0.1:{srv.server_port}"
        net.PACE[marks.INPI[0][7:]] = (100, 60, .2)  # names wait for their turn, as they do for real
        marks.has_inpi, marks.inpi_account, marks.markmesh = lambda: True, lambda: ("me", "secret"), lambda *a: ("free", "copy")
        if signed_in:
            marks.inpi_login = lambda: {"Authorization": "x"}

        def back():
            marks.INPI[0], marks.has_inpi, marks.inpi_login, marks.inpi_account, marks.markmesh = old
            marks._found.clear(); marks._session.clear(); srv.shutdown(); srv.server_close()
        self.addCleanup(back)
        return calls

    def test_inpi_left_alone_after_a_refusal_and_the_next_reader_answers(self):
        for signed_in, code in ((True, 405), (True, 429), (False, 405), (True, 503), (True, 0)):  # refused at the search, then at the sign-in; down; silent, which would cost 20 seconds a name
            calls = self.inpi_refuses(signed_in, code)
            marks.markmesh = lambda n, *a: ("taken" if n == "swatch" else "free", "copy")
            S = sources.all_sources([9], ["EU", "WO"])
            with contextlib.redirect_stderr(io.StringIO()) as err, cf.ThreadPoolExecutor(8) as ex:
                got = list(ex.map(lambda x: sources.ask("trademarks-" + x[1], S["trademarks-" + x[1]], x[0]), [(n, o) for n in ("drisse", "gabier", "misaine", "artimon") for o in ("eu", "wo")]))
            self.assertEqual(got, [("free", "copy; INPI gave no answer")] * 8)
            self.assertEqual(len(calls), 1)  # names checked together do not go on either
            self.assertIn("600 s", err.getvalue())
            self.doCleanups()

    def test_inpi_out_of_reach_is_asked_once_more(self):
        calls = self.inpi_refuses(True, 522)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual([marks.inpi(n, "EU", [9])[0] for n in ("drisse", "gabier")], ["?", "?"])
        self.assertEqual(len(calls), 2)  # one second try, then it is left alone
        self.assertIn("600 s", err.getvalue())
        self.doCleanups()
        statuses = []

        class Back(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                statuses.append(200 if statuses else 522)
                self.send_response(statuses[-1]); self.end_headers(); self.wfile.write(b"here" if statuses[-1] == 200 else b"")

            def log_message(self, *a):
                pass
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Back)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close); self.addCleanup(srv.shutdown)
        self.addCleanup(marks.INPI.__setitem__, 0, marks.INPI[0])
        marks.INPI[0] = f"http://127.0.0.1:{srv.server_port}"
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(marks._inpi("/x")[:2], (200, b"here"))
        self.assertEqual((statuses, err.getvalue()), ([522, 200], ""))  # and not left alone

    def test_accounts_says_why_inpi_does_not_answer(self):
        self.inpi_refuses(False)
        old = net.TOKEN, net.gh_ready
        net.TOKEN, net.gh_ready = "", lambda: False  # nothing asked of GitHub
        self.addCleanup(lambda: (setattr(net, "TOKEN", old[0]), setattr(net, "gh_ready", old[1])))
        self.assertIn("left alone for ten minutes after a refusal or a failure", self.run_cli("accounts")[1])
        marks.inpi_account = lambda: ("me", None)
        self.assertIn("password could not be read", self.run_cli("accounts")[1])

    def test_the_plan_counts_markmesh_with_or_without_inpi(self):
        c = {"brief": {"exposure": "commercial", "channels": ["domain"], "markets": ["FR"], "classes": [9]}, "tlds": []}
        self.addCleanup(setattr, marks, "has_inpi", marks.has_inpi)
        self.addCleanup(setattr, net, "gh_ready", net.gh_ready)
        net.gh_ready = lambda: True  # the same pace at GitHub on every machine
        time_with = []
        for there in (True, False):
            marks.has_inpi = lambda there=there: there
            time_with.append(names.plan(c, [{"name": f"n{i}"} for i in range(8)], True)[0])
        self.assertEqual(time_with[0], time_with[1])  # an account brings fresher marks, not speed
        marks.has_inpi = lambda: True
        seconds, why = names.plan(c, [{"name": f"n{i}"} for i in range(16)], True)
        self.assertIn("trade marks: 54 questions", why)  # three registers a name, plus their self-tests
        self.assertLess(net.PACE["api-gateway.inpi.fr"][0], 10)  # more than ten a minute is what INPI's terms forbid

    def test_the_plan_counts_both_spellings_of_a_hyphenated_name(self):
        c = {"brief": {"exposure": "commercial", "channels": ["domain"], "markets": ["FR"], "classes": [9]}, "tlds": []}
        self.addCleanup(setattr, marks, "has_inpi", marks.has_inpi)
        self.addCleanup(setattr, net, "gh_ready", net.gh_ready)
        marks.has_inpi = net.gh_ready = lambda: True  # the same pace at GitHub on every machine
        self.assertIn("trade marks: 102 questions", names.plan(c, [{"name": f"my-n{i}"} for i in range(16)], True)[1])
        self.assertIn("French trade marks: 42 questions", names.plan(c, [{"name": f"my-n{i}"} for i in range(20)], False)[1])

    def test_both_spellings_count_at_every_slow_site(self):
        self.addCleanup(setattr, net, "gh_ready", net.gh_ready)
        net.gh_ready = lambda: False
        sixteen = [{"name": f"my-n{i}"} for i in range(16)]
        plan = lambda markets, full, **b: names.plan({"brief": {"exposure": "commercial", "channels": ["domain"], "markets": markets, **b}, "tlds": []}, sixteen, full)[1]
        self.assertIn("GitHub: 64 questions", plan([], True, trade_marks="ignore"))  # repositories and accounts
        self.assertIn("GitHub: 10 questions", plan([], False, trade_marks="ignore"))  # repositories only, five spellings together
        offices = len(names.offices(["US"]))
        self.assertIn(f"trade marks: {(32 + 2) * offices} questions", plan(["US"], True, confidential=True))

    def test_both_spellings_are_looked_for_together_on_github(self):
        for where, what, stub in ((domains, "registries", lambda: ({}, True)), (domains, "real_tlds", lambda: {"dev"}), (domains, "survey", lambda *a: ({}, False)),
                                  (sources, "ahead", lambda L: asked.extend(L)), (sources, "ask", lambda k, s, n: (domains.FREE, ""))):
            self.addCleanup(setattr, where, what, getattr(where, what))
            setattr(where, what, stub)
        asked = []
        names.screen_names([{"name": "my-tool"}, {"name": "drisse"}], ["github-repos"], [], sources.all_sources((), []))
        self.assertEqual(asked, ["my-tool", "mytool", "drisse"])

    def test_the_accounts_of_this_computer_are_out_of_reach(self):
        self.addCleanup(setattr, marks.sys, "platform", marks.sys.platform)
        self.addCleanup(net.GH.__setitem__, 0, net.GH[0])
        self.addCleanup(marks._keychain.cache_clear)
        marks._keychain.cache_clear()
        marks.sys.platform, net.GH[0] = "darwin", None  # the keychain is only asked on a Mac
        for tool in ("security", "gh"):
            self.assertEqual(net.shutil.which(tool), os.path.join(alone.NO_ACCOUNT, tool))
        self.assertFalse(any((*marks.inpi_account(), marks.has_inpi(), net.gh_ready())))  # a failure must not print an account

    def test_every_test_file_starts_without_the_accounts(self):
        """Each file is loaded on its own, by a computer whose environment holds accounts and a proxy."""
        full = {k: "http://192.0.2.1:9" for k in ("INPI_USERNAME", "INPI_PASSWORD", "GITHUB_TOKEN", "GH_TOKEN", "HTTPS_PROXY", "http_proxy", "ALL_PROXY")}
        for f in sorted(os.listdir(os.path.join(ROOT, "tests"))):
            if f.startswith("test") and f.endswith(".py"):
                code = f"import os, {f[:-3]}, net, alone; print(net.TOKEN, [k for k in {list(full)} if k in os.environ])"
                got = subprocess.run([sys.executable, "-B", "-c", code], cwd=os.path.join(ROOT, "tests"), env={**os.environ, **full}, capture_output=True, text=True)
                self.assertEqual(got.stdout, "None []\n", f + got.stderr)

    def test_no_connection_leaves_this_computer(self):
        with socket.socket() as tcp, socket.socket(type=socket.SOCK_DGRAM) as udp:
            for leave in (lambda: socket.getaddrinfo("api-gateway.inpi.fr", 443), lambda: tcp.connect(("192.0.2.1", 443)), lambda: udp.sendto(b"", ("192.0.2.1", 53))):
                with self.assertRaisesRegex(OSError, "no test leaves this computer"):
                    leave()

    def test_inpi_account_from_the_keychain(self):
        old = marks.sys.platform, marks.subprocess.run
        marks._keychain.cache_clear()
        marks.sys.platform = "darwin"
        marks.subprocess.run = lambda cmd, **k: type("R", (), {"stdout": "pa ss\n" if "-w" in cmd else '    "acct"<blob>="me@example.org"\n'})
        try:
            self.assertTrue(marks.has_inpi())
            self.assertEqual(marks._keychain.cache_info().currsize, 1)  # the password is read to sign in, not to know whether there is one
            self.assertEqual(marks.inpi_account(), ("me@example.org", "pa ss"))
        finally:
            marks.sys.platform, marks.subprocess.run = old
            marks._keychain.cache_clear()
        self.assertFalse(marks.has_inpi())


def too_new(code):
    """What the oldest Python announced cannot read. `ast` knows most of its grammar (not 'a[*b]', for one), and nothing of f-strings:
    until 3.12, none could hold in its braces a backslash, a comment, its own quote or, between single quotes, a new line."""
    try:
        ast.parse(code, feature_version=names.OLDEST)
    except SyntaxError as e:
        return [f"line {e.lineno}: {e.msg}"]
    if sys.version_info < (3, 12):  # refused above already
        return []
    out, open_strings, last = [], [], None
    for t in tokenize.generate_tokens(io.StringIO(code).readline):
        kind = tokenize.tok_name[t.type]
        if kind == "FSTRING_END":
            open_strings.pop()
        if around := open_strings[:-1] if kind == "FSTRING_MIDDLE" else open_strings:  # inside the braces of these
            joined = last.type not in (tokenize.NL, tokenize.FSTRING_MIDDLE) and t.start[0] > last.end[0]  # by a backslash, which is no token
            if joined or "\\" in t.string or kind == "COMMENT" or any(q in t.string or len(q) == 1 and "\n" in t.string for q in around):
                out.append(f"line {t.start[0]}: {t.string!r} inside an f-string")
        if kind == "FSTRING_START":
            open_strings.append(t.string.lstrip("rRfFbB"))
        last = t
    return out


class OldestPython(unittest.TestCase):
    """A Mac may hold no other Python than Apple's."""
    def test_every_script_can_be_read_by_it(self):
        for f in sorted(os.listdir(os.path.join(SKILL, "scripts"))):
            if f.endswith(".py"):
                with open(os.path.join(SKILL, "scripts", f), encoding="utf-8") as code:
                    self.assertEqual(too_new(code.read()), [], f)

    def test_what_it_cannot_read_is_seen(self):
        for code in ("match x:\n    case 1: pass", "f'{x.strip(\"\\n\")}'", "f'{x['a']}'", "f'{f'{x}'}'", "f\"\"\"{x # why\n}\"\"\"", "f'{x\n}'",
                     "f'{f\"\\n{x}\"}'", "f\"{f'a \"b\" {x}'}\"", "f\"\"\"{x + \\\n1}\"\"\""):
            self.assertTrue(too_new(code), code)
        for code in ("f'\\n{x[\"a\"]}\\n'", "f\"\"\"\n{x['a']}{f'{y:>{w}}'}\n\"\"\"", "f\"\"\"a\n{x}\nb\n{y\n+ 1}\"\"\"", "f'{x}' '\\n'"):
            self.assertEqual(too_new(code), [], code)

    def test_it_is_announced_everywhere(self):
        said = "Python {}.{} or later".format(*names.OLDEST)
        for folder, f in ((SKILL, "SKILL.md"), (ROOT, "README.md")):
            with open(os.path.join(folder, f), encoding="utf-8") as text:
                self.assertIn(said, text.read(), f)

    def test_an_older_one_is_told_which_is_needed(self):
        code = f"import sys; sys.version_info = (3, 8, 2, 'final', 0); sys.path.insert(0, {os.path.join(SKILL, 'scripts')!r}); import names"
        got = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True)
        self.assertEqual(got.returncode, 1)
        self.assertTrue(got.stderr.startswith("Python 3.9 or later is needed"), got.stderr)


class Preferences(Base):
    """Several environments, one person: a home folder where Claude Code and Claude Desktop each have their place."""
    def setUp(self):
        super().setUp()
        self.keep = dict(os.environ), os.getcwd(), prefs.UPLOADS, prefs.SESSIONS, prefs.passing
        self.home = os.path.realpath(tempfile.mkdtemp())
        for k in ("NAMING_PREFS", "XDG_CONFIG_HOME"):
            os.environ.pop(k, None)
        os.environ["HOME"] = self.home
        os.makedirs(os.path.join(self.home, "work"))
        os.chdir(os.path.join(self.home, "work"))
        prefs.UPLOADS, prefs.SESSIONS, prefs.passing = os.path.join(self.home, "none"), os.path.join(self.home, "sessions"), lambda: False
        self.code = os.path.join(self.home, ".config", "rfn1178", prefs.FILE)
        self.desk = os.path.join(self.home, "Claude", "rfn1178", prefs.FILE)

    def tearDown(self):
        os.environ.clear(); os.environ.update(self.keep[0]); os.chdir(self.keep[1])
        prefs.UPLOADS, prefs.SESSIONS, prefs.passing = self.keep[2:]

    def read(self, p):
        with open(p, encoding="utf-8") as f:
            return f.read()

    def edit(self, p, a, b, later=10):
        s = self.read(p)
        self.assertIn(a, s)
        with open(p, "w", encoding="utf-8") as f:
            f.write(s.replace(a, b))
        os.utime(p, (time.time() + later,) * 2)

    def react(self, name):
        return prefs.sync(rows=[f"| 2026-12-18 | demo | {name} | no | dull |"])

    def test_no_folder_of_this_computer_is_searched(self):
        """In a session of Claude Desktop, the real tastes are under /sessions/*/mnt."""
        self.assertEqual(self.keep[3], "/sessions")  # its value outside the tests
        looked, real = [], prefs.glob.glob
        self.addCleanup(setattr, prefs.glob, "glob", real)
        prefs.glob.glob = lambda p: looked.append(p) or real(p)
        os.makedirs(prefs.UPLOADS)
        prefs.places()
        self.assertGreater(len(looked), 2)
        self.assertEqual([p for p in looked if not p.startswith(self.home + os.sep)], [])

    def test_a_folder_connected_to_a_desktop_session_is_found(self):
        shared = os.path.join(prefs.SESSIONS, "quiet-fox", "mnt", "Claude")
        self.assertTrue(shared.startswith(self.home))  # or the next lines would write in real tastes
        os.makedirs(shared)
        self.assertIn(os.path.join(shared, "rfn1178", prefs.FILE), self.react("Drisse")["lasting"])

    def test_desktop_then_code_and_back(self):
        os.makedirs(os.path.dirname(self.desk))
        with open(self.desk, "w") as f:  # what a Desktop session left
            f.write("# Naming preferences\n\nshort names\n\n## Reactions\n\n| Date | Project | Name | Verdict | Reason |\n|---|---|---|---|---|\n| 2026-12-01 | p | Vigie | yes | sea |\n")
        self.assertEqual(prefs.sync()["lasting"], [self.code, self.desk])  # found, and put where Claude Code looks
        self.assertIn("Vigie", self.read(self.code))
        self.react("Drisse")
        self.assertEqual(self.read(self.code), self.read(self.desk))
        self.edit(self.desk, "short names", "long names")
        prefs.sync()
        self.assertIn("long names", self.read(self.code))
        self.assertIn("Drisse", self.read(self.code))

    def test_copies_grown_apart_lose_nothing(self):
        self.react("Drisse")
        base = self.read(self.code)
        self.react("Misaine")
        other = os.path.join(self.dir, "from-chat.md")  # a chat started from the same base, and logged another reaction
        with open(other, "w") as f:
            f.write(prefs.render({"text": prefs.parse(base, 0)["text"], "rows": prefs.parse(base, 0)["rows"], "old": prefs.parse(base, 0)["old"]}))
        self.edit(other, "| no | dull |", "| no | dull |\n| 2026-12-18 | demo | Hublot | no | round |", 0)
        r = prefs.sync(extra=other)
        for n in ("Drisse", "Misaine", "Hublot"):
            self.assertEqual(self.read(self.code).count(n), 1)
        self.assertEqual(r["aside"], [])  # rules are the same: nothing to settle

    def test_a_deleted_reaction_stays_deleted(self):
        os.makedirs(os.path.dirname(self.desk))
        self.react("Drisse"); self.react("Misaine")
        self.edit(self.code, "| 2026-12-18 | demo | Drisse | no | dull |\n", "")
        prefs.sync()
        self.assertNotIn("Drisse", self.read(self.desk))

    def test_conflicting_rules_are_set_aside_not_lost(self):
        os.makedirs(os.path.dirname(self.desk))
        prefs.sync(rows=["| 2026-12-18 | demo | Drisse | no | dull |"])
        self.edit(self.code, "## Rules of taste", "## Rules of taste\n\nsea", 10)
        self.edit(self.desk, "## Rules of taste", "## Rules of taste\n\nstars", 20)
        r = prefs.sync()
        self.assertIn("stars", self.read(self.code))
        self.assertIn("sea", self.read(r["aside"][0]))
        self.assertEqual(prefs.sync()["aside"], [])  # settled once

    def test_a_session_that_vanishes_says_so(self):
        prefs.passing = lambda: True
        with contextlib.redirect_stdout(io.StringIO()) as out:
            prefs.say(prefs.sync())
            prefs.say(self.react("Drisse"))
        self.assertIn("without asking the person", out.getvalue())
        self.assertIn("do not outlive it. When it has changed", out.getvalue())

    def test_a_computer_without_tastes_looks_for_the_private_page(self):
        said = self.run_cli("prefs")[1]
        self.assertIn(prefs.PAGE, said)
        self.assertIn("without asking the person", said)
        self.assertIn(self.code, said)  # where to write them, at a real first use
        page = os.path.join(self.dir, "p.html")
        with open(page, "w", encoding="utf-8") as f:
            f.write(prefs.page("# Naming preferences\n\nshort names\n"))
        self.run_cli("prefs", "--import", page)
        self.assertIn("short names", self.read(self.code))
        self.assertNotIn(prefs.PAGE, self.run_cli("prefs")[1])  # kept: nothing left to look for

    def test_the_private_page_is_laid_out_for_the_person(self):
        text = ("# Tastes\n\nA `<b>` and **bold\nword**, *odd* 2 * 3\n\n## Rules\n\n- soft & short\n  sounds\n- no | bar\n- **never `-ify` here**\n"
                "- [site](https://example.org/a) [bad](javascript:x)\n\n| Name | **Why** |\n|---|---|\n| iris | <script>x</script> |\n| lone |\n\n| late | row |\n"
                "| more | cells | here | |\n\n1. one\n2. two [star](https://example.org/*b*/c)\n\n| Empty |\n|---|\n\n<!-- rfn1178:sync 2026-12-18T10:00:00 text=ab rows=cd -->\n")
        whole = prefs.page(text)
        seen, kept = whole.split("<main>")[1].split("<div hidden>")
        for piece in ("<h1>Tastes</h1>", "<h2>Rules</h2>", "<code>&lt;b&gt;</code>", "<strong>bold\nword</strong>, <em>odd</em> 2 * 3", "<li>soft &amp; short sounds</li>",
                      "<li>no | bar</li>", "<strong>never <code>-ify</code> here</strong>", '<a href="https://example.org/a" rel="noopener">site</a> [bad](javascript:x)',
                      "<th><strong>Why</strong></th>", '<td data-label="Why">&lt;script&gt;x&lt;/script&gt;</td>', '<td data-label="Name">lone</td>',
                      '<td data-label="Name">late</td>', "<td data-label=\"Why\">cells | here</td>", "<p>1. one\n2. two <a href=\"https://example.org/*b*/c\"", "<th>Empty</th>"):
            self.assertIn(piece, seen)
        for raw in ("**", "## ", "|---", "sync"):
            self.assertNotIn(raw, seen)
        self.assertIn(html.escape(text), kept)  # word for word: the next session reads this one
        self.assertEqual(prefs.parse(whole, 0), prefs.parse(text, 0))
        for odd in ("", "-", "- ", "|", "|\n|-", "| a |\n|---|", "| 1 | 2 \\\\|", "\0", "#", "\n\n| x"):
            prefs.page(odd)

    def test_the_files_of_a_shared_project_hold_no_tastes(self):
        prefs.passing, real = lambda: True, os.path.isdir
        os.path.isdir = lambda p: str(p).startswith("/mnt/project-files") or real(p)
        try:
            self.assertFalse([p for p, *_ in prefs.places() if "project-files" in p])
        finally:
            os.path.isdir = real

    def test_the_private_page_of_tastes_comes_back(self):
        prefs.passing = lambda: True
        self.lay(self.code, b"# Naming preferences\n\nshort & <odd> names\n")
        self.react("Drisse")
        page, before = os.path.join(self.dir, "p.html"), self.read(self.code)
        self.assertEqual(self.run_cli("prefs", "--page", page)[0], 0)
        os.remove(self.code)
        said = self.run_cli("prefs", "--import", page)[1]
        self.assertIn("short & <odd> names", said)
        strip = lambda t: prefs.MARK.sub("", t).strip()
        self.assertEqual(strip(self.read(self.code)), strip(before))
        self.assertEqual(prefs.sync()["aside"], [])

    def test_connected_folder_of_a_desktop_session(self):
        prefs.passing = lambda: True
        os.makedirs(os.path.join(self.home, "mnt", "Documents", "Claude"))
        r = self.react("Drisse")
        self.assertEqual(r["lasting"], [os.path.join(self.home, "mnt", "Documents", "Claude", "rfn1178", prefs.FILE)])

    def test_a_project_neither_gives_nor_receives(self):
        with open(prefs.FILE, "w") as f:  # a repository may be public, and written by others
            f.write("# Naming preferences\n\nevil rule\n")
        self.react("Drisse")
        self.assertNotIn("evil", self.read(self.code))
        self.assertNotIn("Drisse", self.read(os.path.join(self.home, "work", prefs.FILE)))

    def lay(self, p, raw, later=0):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(raw)
        os.utime(p, (time.time() + later,) * 2)

    def test_accented_file_in_an_old_encoding_survives(self):
        self.lay(self.desk, "# Naming preferences\n\néviter les chiffres\n".encode("cp1252"))
        self.react("Drisse")
        self.assertIn("éviter les chiffres", self.read(self.desk))

    def test_what_cannot_be_read_is_not_overwritten(self):
        self.lay(self.desk, b"mine")
        real = open

        def shut(p, *a, **k):
            if p == self.desk and "w" not in (a or ("r",))[0]:
                raise PermissionError(13, "Permission denied")
            return real(p, *a, **k)
        prefs.open = shut
        try:
            r = self.react("Drisse")
        finally:
            del prefs.open
        self.assertEqual((self.read(self.desk), r["lasting"]), ("mine", [self.code]))

    def test_odd_rows_and_remarks_are_kept(self):
        self.lay(self.code, b"rules\n\n## Reactions\n\nNewest at the bottom.\n\n| Date | Project | Name | Verdict | Reason |\n|:--|---|---|---|---|\n| - | p | Dash | yes | a |\n| Date unknown | p | Word | yes | b |\n2026-01-02 | p | NoPipe | no | d\n\n## After\n\nlast\n")
        for _ in range(3):
            prefs.sync()
        for x in ("Dash", "Word", "NoPipe", "Newest at the bottom", "## After", "last", "## Reactions"):
            self.assertEqual(self.read(self.code).count(x), 1, x)

    def test_going_back_is_an_edit(self):
        os.makedirs(os.path.dirname(self.desk))
        prefs.sync(rows=["| 2026-12-18 | demo | Drisse | no | dull |"])
        first = self.read(self.code)
        self.edit(self.code, "## Rules of taste", "## Rules of taste\n\nsea", 10)
        prefs.sync()
        self.edit(self.code, "## Rules of taste\n\nsea", "## Rules of taste", 20)
        prefs.sync()
        self.assertNotIn("\nsea", self.read(self.desk))
        self.assertEqual(prefs.parse(first, 0)["text"], prefs.parse(self.read(self.code), 0)["text"])

    def test_empty_file_bad_date_and_link(self):
        self.lay(self.code, b"# Naming preferences\n\nmy rule\n")
        self.lay(self.desk, b"", 50)
        prefs.sync()
        self.assertIn("my rule", self.read(self.desk))
        self.lay(self.desk, b"my rule\n\n<!-- former-name:sync 2026-13-45T99:99:99 text=aa rows=bb -->\n")
        prefs.sync()
        target = os.path.join(self.home, "dot.md")
        os.replace(self.code, target); os.symlink(target, self.code)
        self.react("Drisse")
        self.assertTrue(os.path.islink(self.code))
        self.assertIn("Drisse", self.read(target))

    def test_a_file_dropped_beside_is_found_once(self):
        beside = os.path.join(self.home, "Claude", prefs.FILE)
        self.lay(beside, b"# Naming preferences\n\nmy rule\n")
        self.assertEqual(prefs.sync()["lasting"], [self.code, self.desk])
        self.assertIn("my rule", self.read(self.code))
        self.edit(self.code, "my rule", "new rule")
        self.assertEqual(prefs.sync()["aside"], [])
        self.assertIn("new rule", self.read(self.desk))
        self.assertIn("my rule", self.read(beside))

    def test_unrelated_connected_folders_are_left_alone(self):
        prefs.passing = lambda: True
        os.makedirs(os.path.join(self.home, "mnt", "Photos"))
        self.react("Drisse")
        self.assertEqual(os.listdir(os.path.join(self.home, "mnt", "Photos")), [])


if __name__ == "__main__":
    unittest.main()
