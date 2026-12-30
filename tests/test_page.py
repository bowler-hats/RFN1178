"""The page of the search, in a real browser. Skipped where Playwright and its Chromium are not installed."""
import copy, json, os, re, sys, tempfile, time, unittest
sys.dont_write_bytecode = True
TESTS = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.join(os.path.dirname(TESTS), "plugin", "skills", "rfn1178")  # the folder of SKILL.md
sys.path[:0] = [TESTS, os.path.join(SKILL, "scripts")]
import alone  # before the scripts, which read the environment as they load
import board, names, prefs
from wording import flat

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

# A database as the site offers one: what is written is kept in window.docs, and each write is told back.
DATABASE = """window.docs = %s; window.claude = { use: async n => n !== 'db' ? null : { collection: () => {
  const tell = () => window.f({ docs: Object.entries(window.docs).map(([id, d]) => ({ id, data: () => d })) });
  return { doc: id => ({ set: async d => { window.docs[id] = JSON.parse(JSON.stringify(d)); tell(); } }), onSnapshot: f => { window.f = f; tell(); } };
} } };"""
SIZES = ((1884, 1000), (1366, 768), (1040, 800), (820, 1180), (844, 390), (390, 844), (360, 640))


def search(n=24):
    """A search as it looks after two waves: all the states, a name that is a word of JavaScript, a source in an old encoding."""
    brief = dict(project="Photo box", gesture="keep", character="quiet", exposure="personal", channels=["github"], neighbours=["a", "b", "c"], markets=["FR"])
    found = {"github-repos": ["free", "", 1], "npm": ["taken", "https://www.npmjs.com/package/x", 1]}
    c = {"brief": brief, "tlds": ["fr"], "names": {}, "wave": 2}
    for i, name in enumerate(["Constructor", "Cubier", "Drisse", "Hublot"] + [f"Name{k}" for k in range(n - 4)]):
        c["names"][flat(name)] = dict(name=name, territory="t", surface="what is understood at once, in a full sentence", second="what the insider reads in it",
                                      source="https://www.littre.org/definition/%E9cubier", weak="a weak point", keep="", **{"from": "Drisse" if i > 8 else ""}, blocked=None, flags=[], syllables=2,
                                      misspellings=[], wave=1 + i % 2, screen=copy.deepcopy(found), homonym={"verdict": "none", "evidence": "searched", "near": ""})
    N = c["names"]
    N["drisse"]["reaction"], N["hublot"]["reaction"] = ["adopt", "", 5], ["no", "dull", 5]
    N["name1"]["homonym"] = {"verdict": "same-field", "evidence": "https://example.org/name1", "near": ""}
    N["name2"].pop("screen")
    return c


def parts(c):
    return {"rejected": names.rejected(c), "held": lambda x: names.held(c, x), "weight": "ignore", "own": False}


@unittest.skipUnless(sync_playwright, "Playwright is not installed")
class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.play = sync_playwright().start()
        try:
            cls.browser = cls.play.chromium.launch()
        except Exception as e:
            cls.play.stop()
            raise unittest.SkipTest(f"no browser: {e}")
        cls.dir = tempfile.TemporaryDirectory()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.play.stop()
        cls.dir.cleanup()

    def page(self, c=None, size=(1366, 768), docs=None, **context):
        c = c or search()
        path = os.path.join(self.dir.name, f"{time.time_ns()}.html")
        with open(path, "w", encoding="utf-8") as f:
            f.write(board.page(c, parts(c)))
        x = self.browser.new_context(viewport={"width": size[0], "height": size[1]}, **context)
        self.addCleanup(x.close)
        g, self.errors, self.calls = x.new_page(), [], []
        g.on("pageerror", lambda e: self.errors.append(str(e)))
        g.on("request", lambda r: self.calls.append(r.url))
        if docs is not None:
            g.add_init_script(DATABASE % json.dumps(docs))
        self.path = path
        g.goto("file://" + path)
        g.wait_for_timeout(150)
        return g

    def tab(self, g, kind):
        return int(g.locator(f".tabs .s-{kind} b").inner_text())

    def test_it_calls_nobody(self):
        self.page()
        self.assertEqual([u for u in self.calls if not u.startswith(("file:", "data:", "blob:"))], [])
        self.assertEqual(self.errors, [])

    def test_the_time_is_that_of_the_reader(self):
        """The machine that writes the page is often on another clock."""
        seen = [self.page(timezone_id=z).inner_text("span.when") for z in ("UTC", "Asia/Kolkata")]
        minutes = [int(h) * 60 + int(m) for h, m in (re.search(r"(\d\d):(\d\d)$", t).groups() for t in seen)]
        self.assertIn((minutes[1] - minutes[0]) % 1440, (330, 331), seen)
        self.assertEqual(self.errors, [])

    def test_the_states_are_those_of_the_plain_text(self):
        c, g = search(), self.page()
        where = list(board.places(c, parts(c)).values())
        for kind in ("adopt", "no", "out", "rest"):
            self.assertEqual(self.tab(g, kind), where.count(kind), kind)
        self.assertEqual(self.tab(g, "new"), where.count("new") + where.count("old"))

    def test_nothing_leaves_the_screen(self):
        inside = "q => { const r = document.querySelector(q).getBoundingClientRect(); return r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight; }"
        for size in SIZES:
            for touch in (False, True):
                with self.subTest(size=size, touch=touch):
                    g = self.page(size=size, has_touch=touch, is_mobile=touch)
                    g.click(".tabs .s-new")
                    g.locator(".row .pick").nth(2).click()
                    g.locator(".row [data-v=yes]").nth(3).click()
                    self.assertEqual(g.evaluate("[document.documentElement.scrollWidth > innerWidth, document.documentElement.scrollHeight > innerHeight]"), [False, False])
                    self.assertEqual(g.evaluate("[...document.querySelectorAll('.list,.card,.tabs,header')].filter(e => e.offsetWidth && e.scrollWidth > e.clientWidth + 1).map(e => e.className)"), [])
                    self.assertGreaterEqual(g.locator(".list").bounding_box()["height"], 120)
                    g.evaluate("document.querySelector('.list').scrollTop = 0")  # on a phone the bar leaves as one reads down
                    g.wait_for_timeout(250)
                    for menu, content in ((".ask", ".ask dl"), (".out-menu", ".out-menu div")):
                        g.click(menu + " summary")
                        self.assertTrue(g.evaluate(inside, content), content)
                        g.keyboard.press("Escape")
                        self.assertFalse(g.locator(content).is_visible())
                    if touch:
                        small = "[...document.querySelectorAll('button,summary')].filter(e => e.offsetWidth && !e.closest('.tree,p')).filter(e => e.getBoundingClientRect().height < 32).map(e => e.className + e.textContent)"
                        self.assertEqual(g.evaluate(small), [])

    def test_text_is_readable(self):
        script = """() => { const lum = c => { const p = document.createElement('canvas').getContext('2d'); p.fillStyle = c; p.fillRect(0, 0, 1, 1);
            const [r, v, b] = [...p.getImageData(0, 0, 1, 1).data].map(x => (x /= 255) <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * v + .0722 * b; };
          const under = e => { for (; e; e = e.parentElement) { const c = getComputedStyle(e).backgroundColor; if (!/, 0\\)$/.test(c) && c !== 'transparent') return c; } return '#fff'; };
          const bad = []; for (const e of document.querySelectorAll('body *')) { if (!e.offsetWidth || ![...e.childNodes].some(n => n.nodeType === 3 && n.data.trim())) continue;
            const a = lum(getComputedStyle(e).color), b = lum(under(e)), k = (Math.max(a, b) + .05) / (Math.min(a, b) + .05); if (k < 4.5) bad.push(e.className + ' ' + e.textContent.slice(0, 20) + ' ' + k.toFixed(2)); } return bad; }"""
        for scheme in ("light", "dark"):
            for kind in ("new", "no", "out", "adopt"):
                g = self.page(color_scheme=scheme)
                g.click(f".tabs .s-{kind}")
                g.locator(".row .pick").first.click()
                g.mouse.move(0, 0)
                self.assertEqual(g.evaluate(script), [], (scheme, kind))

    def test_an_opinion_is_saved_and_found_again(self):
        g = self.page(docs={})
        g.click(".tabs .s-new")
        g.locator(".row [data-v=maybe]").first.click()
        g.wait_for_timeout(100)
        docs = g.evaluate("window.docs")
        self.assertEqual([d["verdict"] for d in docs.values()], ["maybe"])
        self.assertEqual(self.tab(self.page(docs=docs), "maybe"), 1)

    def test_nothing_is_said_saved_before_it_is(self):
        g = self.page()
        g.click(".tabs .s-new")
        g.locator(".row [data-v=yes]").first.click()
        self.assertNotIn("Saved", g.inner_text(".told"))
        g.reload()
        g.wait_for_timeout(150)
        self.assertEqual(self.tab(g, "yes"), 1)  # kept in the browser meanwhile
        self.assertTrue(g.locator(".told button").is_visible())

    def test_an_adopted_name_stays_adopted(self):
        g = self.page(docs={})
        g.click(".tabs .s-adopt")
        if not g.locator(".card").is_visible():
            g.locator(".row .pick").first.click()
        g.fill(".card textarea", "perfect")
        g.click("h1")
        g.wait_for_timeout(100)
        self.assertEqual(self.tab(self.page(docs=g.evaluate("window.docs")), "adopt"), 1)
        for _ in range(2):  # yes, then a second thought
            g.click(".card [data-v=yes]")
        self.assertEqual(self.tab(g, "adopt"), 1)

    def test_many_opinions_arrive_at_once(self):
        c = search(300)
        docs = {board.ident(x): {"name": x["name"], "verdict": "yes", "comment": "", "at": 9} for x in c["names"].values()}
        g = self.page(c, docs=docs)
        self.assertEqual(self.errors, [])
        self.assertLess(g.evaluate("(() => { const t = performance.now(); for (const d of Object.values(window.docs)) d.at++; window.f({ docs: Object.entries(window.docs).map(([id, d]) => ({ id, data: () => d })) }); return performance.now() - t; })()"), 600)

    def test_the_keyboard_keeps_its_place(self):
        g = self.page()
        g.focus(".tree .node[data-n=drisse]")
        g.keyboard.press("Enter")
        self.assertEqual(g.evaluate("document.activeElement.dataset.n"), "drisse")
        g.focus(".tabs .s-no")
        g.keyboard.press("Enter")
        self.assertTrue(g.evaluate("document.activeElement.matches('.tabs .s-no')"))

    def test_the_card_stands_out_on_a_small_screen(self):
        look = "(() => { const s = q => getComputedStyle(document.querySelector(q)); return [s('.card').backgroundColor, s('.list').backgroundColor, s('.card').boxShadow]; })()"
        for size, apart in (((390, 844), True), ((820, 1180), True), ((1366, 768), False)):
            g = self.page(size=size)
            g.click(".tabs .s-new")
            g.locator(".row .pick").nth(1).click()
            card, around, shadow = g.evaluate(look)
            self.assertEqual((card != around, shadow != "none"), (apart, apart), size)

    def test_the_bar_of_a_small_screen(self):
        tall = "document.querySelector('header').getBoundingClientRect()"
        for size in ((390, 844), (360, 640)):
            g = self.page(search(80), size=size, docs={})
            g.click(".tabs .s-new")
            g.locator(".row [data-v=yes]").first.click()  # something to pass on: at the foot, not in the bar
            self.assertLessEqual(g.evaluate(tall + ".height"), 48)
            tops = g.evaluate("[...document.querySelectorAll('header > *')].filter(e => e.offsetWidth).map(e => { const r = e.getBoundingClientRect(); return r.top + r.height / 2; })")
            self.assertLess(max(tops) - min(tops), 3)  # one line
            self.assertGreater(g.locator(".told").bounding_box()["y"], size[1] / 2)
            g.wait_for_timeout(400)
            g.mouse.move(150, 300)
            g.mouse.wheel(0, 500)
            g.wait_for_timeout(700)
            self.assertLessEqual(g.evaluate(tall + ".bottom"), 0)
            g.mouse.wheel(0, 9000)  # the end of the list does not call it back
            g.wait_for_timeout(700)
            self.assertLessEqual(g.evaluate(tall + ".bottom"), 0)
            g.mouse.wheel(0, -120)
            g.wait_for_timeout(700)
            self.assertEqual(g.evaluate(tall + ".top"), 0)
            for q in (".ask summary", ".out-menu summary", ".theme"):
                g.click(q)
                g.keyboard.press("Escape")
            g.mouse.wheel(0, 500)
            g.wait_for_timeout(700)
            g.click(".tabs .wood")  # nothing scrolls there: the bar comes back by itself
            g.wait_for_timeout(300)
            self.assertEqual(g.evaluate(tall + ".top"), 0)

    def test_the_bar_comes_back_to_who_returns_at_once(self):
        g = self.page(search(80), size=(360, 640))
        g.click(".tabs .s-new")
        g.wait_for_timeout(500)
        g.evaluate("""() => { const list = document.querySelector('.list'); // to the top as soon as the bar leaves, whatever the speed of the machine
            new MutationObserver((_, o) => { window.left = true; o.disconnect(); requestAnimationFrame(() => (list.scrollTop = 0)); }).observe(document.body, { attributes: true, attributeFilter: ['class'] });
            list.scrollTop = 300; }""")
        g.wait_for_timeout(900)
        self.assertTrue(g.evaluate("window.left"))
        self.assertEqual(g.evaluate("document.querySelector('header').getBoundingClientRect().top"), 0)

    def test_a_page_published_again_opens_where_it_was(self):
        for size in ((1366, 768), (390, 844)):
            c = search(80)
            g = self.page(c, size=size, docs={})
            g.click(".tabs .s-new")
            g.locator(".row [data-v=maybe]").nth(2).click()  # judged, and still in this list
            r = g.locator(".row .pick").nth(30)
            r.click()
            g.wait_for_timeout(300)
            where = "(() => { const r = document.querySelector('.row.on'), l = document.querySelector('.list'); return [r.dataset.n, Math.round(r.getBoundingClientRect().top - l.getBoundingClientRect().top), document.querySelector('.card h2').textContent]; })()"
            before = g.evaluate(where)
            g.fill(".card textarea", "half a sente")  # not yet saved when the new page comes
            again = copy.deepcopy(c)
            again["wave"] = 3
            for i in range(5):  # a new wave, listed above
                x = copy.deepcopy(again["names"]["name9"])
                x.update(name=f"Fresh{i}", wave=3)
                again["names"][f"fresh{i}"] = x
            with open(self.path, "w", encoding="utf-8") as f:
                f.write(board.page(again, parts(again)))
            g.reload()
            g.wait_for_timeout(400)
            after = g.evaluate(where)
            self.assertEqual((before[0], before[2]), (after[0], after[2]))
            self.assertLessEqual(abs(before[1] - after[1]), 2)
            self.assertEqual(g.input_value(".card textarea"), "half a sente")
            self.assertEqual(self.errors, [])
            g.locator(".row .pick").nth(30).evaluate("e => e.closest('main').querySelector('.row.on .pick').click()")  # closed by hand: it stays closed
            g.reload()
            g.wait_for_timeout(300)
            self.assertFalse(g.locator(".card").is_visible())

    def test_the_tree_and_the_card_are_found_as_they_were(self):
        view = "document.querySelector('.tree').style.transform.match(/-?[\\d.]+/g).map(Number)"
        for card in (True, False):
            g = self.page(search(80), docs={})
            g.click(".tabs .s-new")
            if card:
                g.locator(".row .pick").nth(3).click()
            else:
                g.keyboard.press("Escape")
                self.assertFalse(g.locator(".card").is_visible())
            box = g.locator(".wood-box").bounding_box()
            g.mouse.move(box["x"] + 200, box["y"] + 200)
            g.mouse.wheel(60, 240)
            g.wait_for_timeout(300)
            before = g.evaluate(view)
            for _ in range(3):  # letters and room come in any order
                g.reload()
                g.wait_for_timeout(400)
                for x, y in zip(before, g.evaluate(view)):
                    self.assertLessEqual(abs(x - y), 2, (card, before))
        g = self.page(search(80), size=(390, 560), docs={})
        g.click(".tabs .s-new")
        g.locator(".row .pick").nth(3).click()
        g.evaluate("document.querySelector('.card').scrollTop = 90")
        g.wait_for_timeout(300)
        at = g.evaluate("document.querySelector('.card').scrollTop")
        self.assertGreater(at, 0)
        g.reload()
        g.wait_for_timeout(300)
        self.assertEqual(g.evaluate("document.querySelector('.card').scrollTop"), at)
        g.click(".tabs .wood")
        g.reload()
        g.wait_for_timeout(300)
        self.assertTrue(g.locator(".wood-box").is_visible())

    def test_another_visit_opens_the_same_card(self):
        g = self.page(search(80), docs={})
        g.click(".tabs .s-new")
        g.locator(".row .pick").nth(12).click()
        g.wait_for_timeout(300)
        name = g.inner_text(".card h2")
        g.evaluate("sessionStorage.clear(); addEventListener('pagehide', () => sessionStorage.clear())")
        h = g.context.new_page()
        h.goto(g.url)
        h.wait_for_timeout(300)
        self.assertEqual(h.inner_text(".card h2"), name)

    def test_without_storage_the_site_hands_the_place_over(self):
        """The browser may refuse to keep anything in the frame of the site, which then carries a state from one version to the next."""
        shut = "for (const k of ['localStorage', 'sessionStorage']) Object.defineProperty(window, k, { get() { throw new Error('refused'); } });"
        for late in (True, False):  # both ways the site has to give it back
            give = "ready: f => Promise.resolve().then(() => f(%s))," if late else "data: %s,"
            hot = shut + "window.claude = { use: async () => null, hot: { snapshot: f => (window.state = f), " + give + " } };"
            g = self.page(search(80))
            g.add_init_script(hot % "{}")
            g.reload()
            g.wait_for_timeout(200)
            g.click(".tabs .s-new")
            g.locator(".row .pick").nth(30).click()
            g.fill(".card textarea", "half a sente")
            g.wait_for_timeout(200)
            where = "[document.querySelector('.card h2').textContent, document.querySelector('.card textarea').value, Math.round(document.querySelector('.row.on').getBoundingClientRect().top)]"
            before, state = g.evaluate(where), g.evaluate("window.state()")
            g.add_init_script(hot % json.dumps(state))
            g.reload()
            g.wait_for_timeout(300)
            self.assertEqual(g.evaluate(where), before)
            self.assertEqual(self.errors, [])

    def test_nothing_moves_while_one_writes(self):
        for size in ((390, 844), (360, 640), (820, 1180), (1366, 768)):
            for docs in ({}, None):
                g = self.page(size=size, docs=docs)
                g.click(".tabs .s-new")
                g.locator(".row .pick").first.click()
                g.wait_for_timeout(200)
                where = "['.card textarea', '.card .acts', '.list'].map(q => Math.round(document.querySelector(q).getBoundingClientRect().top))"
                before = g.evaluate(where)
                g.locator(".card textarea").press_sequentially("dull")
                g.wait_for_timeout(1200)
                self.assertTrue(g.locator(".told").is_visible())
                self.assertEqual(g.evaluate(where), before, (size, docs))

    def test_the_first_opinion_moves_nothing(self):
        for language, project, widths in (("en", "Photo box", (1041, 1100, 1160, 1280, 1366)), ("fr", "Photo box", (1041, 1160, 1366)), ("fr", ("A long title for one project " * 3)[:80], (641, 700, 820, 1041, 1100, 1281, 1500))):
            c = search()
            c["brief"].update(language=language, project=project)
            c["notes"] = [["no colour", 5]]
            for width in widths:
                for docs in ({}, None):
                    g = self.page(c, size=(width, 800), docs=docs)
                    g.click(".tabs .s-new")
                    where = "document.querySelector('.list').getBoundingClientRect().top"
                    before = g.evaluate(where)
                    g.locator(".row [data-v=yes]").first.click()
                    g.wait_for_timeout(50)
                    self.assertTrue(g.locator(".told").is_visible())
                    self.assertEqual(g.evaluate(where), before, (language, width, docs))
                    inside = "(() => { const h = document.querySelector('header').getBoundingClientRect(); return [...document.querySelectorAll('h1,.told')].every(e => { const r = e.getBoundingClientRect(); return r.top >= h.top && r.bottom <= h.bottom; }); })()"
                    self.assertTrue(g.evaluate(inside), (language, width, docs))
                    apart = "(() => { const L = [...document.querySelectorAll('header > :not(.told),.told > *')].filter(e => e.offsetWidth).map(e => e.getBoundingClientRect()).sort((a, b) => a.left - b.left); return L.every((r, i) => !i || r.left >= L[i - 1].right) && L.at(-1).right <= innerWidth; })()"
                    self.assertTrue(g.evaluate(apart), (language, width, docs))
                    g.context.close()

    def test_the_cross_is_never_alone_on_its_line(self):
        level = "(() => { const m = q => { const r = document.querySelector('.card ' + q).getBoundingClientRect(); return (r.top + r.bottom) / 2; }; return Math.abs(m('h2') - m('.shut')); })()"
        meet = """(() => { const r = q => document.querySelector('.card ' + q).getBoundingClientRect(), x = r('.shut');
            return ['h2', '.state', '.acts'].filter(q => { const a = r(q); return a.right > x.left && a.left < x.right && a.bottom > x.top && a.top < x.bottom; }); })()"""
        for language in ("en", "fr"):
            c = search()
            c["brief"]["language"] = language
            for width in (320, 360, 390, 430):
                g = self.page(c, size=(width, 800), docs={}, has_touch=True, is_mobile=True)
                for kind in ("new", "no", "adopt", "out"):
                    g.click(f".tabs .s-{kind}")
                    g.locator(".row .pick").first.click()
                    if not g.locator(".card").is_visible():
                        g.locator(".row .pick").first.click()
                    self.assertLess(g.evaluate(level), 4, (language, width, kind))
                    self.assertEqual(g.evaluate(meet), [], (language, width, kind))
                g.context.close()

    def test_new_names_are_told_from_another_tab(self):
        def publish(c, *fresh):
            for name in fresh:
                c["names"][name.lower()] = {**copy.deepcopy(c["names"]["name9"]), "name": name, "from": "", "wave": 3}
            with open(self.path, "w", encoding="utf-8") as f:
                f.write(board.page(c, parts(c)))
            g.reload()
            g.wait_for_timeout(200)

        for size in ((1366, 768), (360, 640)):
            c = search()
            g = self.page(c, size=size, docs={})
            sign = g.locator(".tabs .fresh")
            self.assertEqual(sign.count(), 0)  # a first visit: everything is new
            g.click(".tabs .s-no")
            publish(c)
            self.assertEqual(sign.count(), 0)  # nothing came
            publish(c, "Fresh1", "Fresh2")
            self.assertTrue(g.evaluate("document.querySelector('.tabs .s-no').matches('[aria-pressed=true]')"))
            self.assertEqual(sign.inner_text(), "2 new")
            self.assertTrue(g.locator(".tabs .s-new").get_attribute("aria-label").endswith(", 2 new"))
            publish(c, "Fresh3")
            self.assertEqual(sign.inner_text(), "3 new")  # not looked at yet: they add up
            g.click(".tabs .s-new")
            self.assertEqual(sign.count(), 0)
            g.click(".tabs .s-no")
            publish(c)
            self.assertEqual(sign.count(), 0)  # looked at
            g.click(".tabs .s-new")
            publish(c, "Fresh4")
            self.assertEqual(sign.count(), 0)  # already on that tab
            self.assertEqual(self.errors, [])
        g.click(".tabs .wood")  # on a small screen, the tree hides the list
        publish(c, "Fresh5")
        self.assertEqual(sign.inner_text(), "1 new")
        g.click(".tabs .s-no")
        g.click(".tabs .wood")
        g.evaluate("document.querySelector('.tree [data-n=fresh4]').click()")  # a name picked in the tree does not open the list
        self.assertEqual(sign.inner_text(), "1 new")

    def test_new_names_above_a_scrolled_list_are_told(self):
        """The list keeps its place when the page is published again: what came above it would go unseen."""
        for size in ((1366, 768), (390, 700)):
            for held in (True, False):  # a name in hand, or none
                c = search(80)
                g = self.page(c, size=size, docs={}, has_touch=size[0] < 640)
                sign, place = g.locator(".above"), "document.querySelector('.list').getBoundingClientRect().top"
                g.click(".tabs .s-new")
                before = g.evaluate(place)
                if held:
                    g.locator(".row .pick").nth(30).click()
                elif g.locator(".card").is_visible():
                    g.keyboard.press("Escape")
                g.evaluate("document.querySelector('.row:nth-of-type(30)').scrollIntoView()")
                g.wait_for_timeout(600)
                for i in range(12):
                    c["names"][f"fresh{i}"] = {**copy.deepcopy(c["names"]["name9"]), "name": f"Fresh{i}", "from": "", "wave": 3}
                with open(self.path, "w", encoding="utf-8") as f:
                    f.write(board.page(c, parts(c)))
                for _ in range(2):  # and still after another load
                    g.reload()
                    g.wait_for_timeout(500)
                    self.assertGreater(g.evaluate("document.querySelector('.list').scrollTop"), 0)
                    self.assertEqual(sign.inner_text(), "↑ 12 new", (size, held))
                    self.assertTrue(sign.get_attribute("aria-label").startswith("12 new, above"))
                    self.assertEqual(g.locator(".tabs .fresh").count(), 0)  # said once
                if size[0] < 640:
                    self.assertGreaterEqual(sign.bounding_box()["height"], 32)  # room for a finger
                g.evaluate("(() => { const l = document.querySelector('.list'); l.scrollTop += document.querySelector('.row[data-n=fresh11]').getBoundingClientRect().top - l.getBoundingClientRect().top; })()")
                g.wait_for_timeout(700)  # read upwards: those reached are told no more
                self.assertEqual(sign.inner_text(), "↑ 11 new", (size, held))
                g.evaluate("document.querySelector('.tabs .s-no').marked = true")
                g.evaluate("document.querySelector('.list').scrollTop = 0")
                g.wait_for_timeout(700)
                self.assertFalse(sign.is_visible())
                self.assertTrue(g.evaluate("document.querySelector('.tabs .s-no').marked"))  # a click on a tab at that moment is not lost
                self.assertEqual(g.evaluate(place), before)  # nor does the list move under the pointer
                c["names"]["late"] = {**copy.deepcopy(c["names"]["name9"]), "name": "Late", "from": "", "wave": 4}
                g.evaluate("document.querySelector('.row:nth-of-type(30)').scrollIntoView()")
                g.wait_for_timeout(600)
                with open(self.path, "w", encoding="utf-8") as f:
                    f.write(board.page(c, parts(c)))
                g.reload()
                g.wait_for_timeout(300)
                self.assertEqual(sign.inner_text(), "↑ 1 new")
                sign.click()
                self.assertEqual(g.evaluate("document.querySelector('.list').scrollTop"), 0)
                self.assertFalse(sign.is_visible())
                g.reload()
                g.wait_for_timeout(300)
                self.assertFalse(sign.is_visible())
                self.assertEqual(self.errors, [])
                g.context.close()

    def test_new_names_are_those_that_came(self):
        """A name out of the reserve has come; one whose opinion alone changes has not, and one judged no longer waits."""
        c = search()
        g = self.page(c, docs={})
        g.click(".tabs .s-no")
        c["names"]["name2"]["screen"] = copy.deepcopy(c["names"]["name3"]["screen"])
        c["names"]["hublot"].pop("reaction")
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(board.page(c, parts(c)))
        g.reload()
        g.wait_for_timeout(200)
        self.assertEqual(g.locator(".tabs .fresh").inner_text(), "1 new")
        g.evaluate("(() => { window.docs = { name2: { verdict: 'maybe', comment: '', at: Date.now() } }; window.f({ docs: [{ id: 'name2', data: () => window.docs.name2 }] }); })()")
        self.assertEqual(g.locator(".tabs .fresh").count(), 0)

    def test_a_panel_leaves_with_the_bar(self):
        g = self.page(search(80), size=(390, 844))
        g.click(".tabs .s-new")
        g.wait_for_timeout(400)
        g.click(".ask summary")
        g.evaluate("document.querySelector('.list').scrollTop = 400")
        g.wait_for_timeout(500)
        self.assertFalse(g.locator(".ask dl").is_visible())
        g.locator(".theme").focus()  # by the keyboard, the bar comes back
        g.wait_for_timeout(300)
        self.assertEqual(g.evaluate("document.querySelector('header').getBoundingClientRect().top"), 0)

    def test_a_taken_domain_keeps_its_link(self):
        c = search()
        for x in c["names"].values():
            x.setdefault("screen", {})["constructor.fr"] = ["taken", "", 1]
        g = self.page(c)
        g.click(".tabs .s-new")
        g.locator(".row .pick").first.click()
        links = g.evaluate("[...document.querySelectorAll('.card .cols a')].map(a => [a.textContent, a.href])")
        self.assertIn(["constructor.fr", "https://constructor.fr/"], links)

    def test_general_notes_are_in_the_pdf(self):
        weigh = []
        for notes in ([], [[f"note {i}: " + "short names, quiet words, no colour " * 6, 5] for i in range(8)]):
            g = self.page({**search(), "notes": notes}, accept_downloads=True)
            g.click(".out-menu summary")
            with g.expect_download() as d:
                g.click(".to-pdf")
            weigh.append(os.path.getsize(d.value.path()))
        self.assertGreater(weigh[1], weigh[0] * 1.1)

    def test_the_tree_keeps_the_card_in_sight(self):
        """Opening a card moves the tree too: that place counts as much as one chosen by hand."""
        view = "document.querySelector('.tree').style.transform.match(/-?[\\d.]+/g).map(Number)"
        for k in (2, 25, 44):
            g = self.page(search(80), docs={})
            g.click(".tabs .s-new")
            g.locator(".row .pick").nth(k).click()
            g.wait_for_timeout(200)
            before = g.evaluate(view)
            for _ in range(4):
                g.reload()
                g.wait_for_timeout(250)
                for x, y in zip(before, g.evaluate(view)):
                    self.assertLessEqual(abs(x - y), 2, (k, before))
            c = search(80)
            for i in range(30):  # a new wave pushes the card's name down
                c["names"][f"fresh{i}"] = {**copy.deepcopy(c["names"]["name3"]), "name": f"Fresh{i}", "from": "", "wave": 3}
            c["names"] = dict(sorted(c["names"].items(), key=lambda kx: not kx[0].startswith("fresh")))
            with open(self.path, "w", encoding="utf-8") as f:
                f.write(board.page(c, parts(c)))
            g.reload()
            g.wait_for_timeout(300)
            self.assertTrue(g.evaluate("""(() => { const n = document.querySelector('.row.on').dataset.n, b = document.querySelector('.wood-box').getBoundingClientRect(),
                a = (document.querySelector(`.tree [data-n="${n}"]`) || document.querySelector(`.tree [data-has~="${n}"]`)).getBoundingClientRect(); return a.top >= b.top && a.bottom <= b.bottom && a.left >= b.left && a.right <= b.right; })()"""), k)

    IN_FRAME = """(() => { const n = document.querySelector('.card').hidden ? '' : [...document.querySelectorAll('.row.on')][0]?.dataset.n, b = document.querySelector('.wood-box').getBoundingClientRect();
        const e = document.querySelector(`.tree [data-n="${n}"]`); if (!e) return false; e.getAnimations().forEach(a => a.finish()); const a = e.getBoundingClientRect();
        return a.top >= b.top && a.bottom <= b.bottom && a.left >= b.left && a.right <= b.right; })()"""

    def test_the_tree_is_pruned(self):
        """Room is earned: names turned down hold in a count, which opens; those to judge stay written, whatever their number."""
        c = search(80)
        for k in range(20, 50):
            c["names"][f"name{k}"].update(reaction=["no", "", 5], **{"from": ""})
        g = self.page(c, docs={})
        written = "[...document.querySelectorAll('.tree [data-n]')].map(e => e.dataset.n)"
        self.assertNotIn("name20", g.evaluate(written))
        judge = g.evaluate("(document.querySelector('.tabs .s-new').click(), [...document.querySelectorAll('.row')].map(r => r.dataset.n))")
        new = [n for n in judge if c["names"][n]["wave"] == 2]
        self.assertGreater(len(new), 15)
        self.assertEqual([n for n in new if n not in g.evaluate(written)], [])
        count = g.locator(".tree .sum.s-no").first
        self.assertRegex(count.inner_text(), r"^\d+ no$")
        count.focus()
        g.keyboard.press("Enter")
        self.assertIn("name20", g.evaluate(written))
        self.assertTrue(g.evaluate("document.activeElement.matches('.sum.s-no[aria-expanded=true]')"))
        g.keyboard.press("Enter")
        self.assertNotIn("name20", g.evaluate(written))
        g.click(".tabs .s-no")
        g.locator(".row[data-n=name20] .pick").click()
        self.assertTrue(g.evaluate(self.IN_FRAME))  # the name in hand is written even so
        self.assertNotIn("name21", g.evaluate(written))
        self.assertEqual(self.errors, [])

    def test_a_parent_turned_down_shows_the_way(self):
        c = search()
        c["names"]["drisse"]["reaction"] = ["yes", "", 5]
        c["names"]["drisse"]["homonym"] = {"verdict": "same-field", "evidence": "https://example.org/drisse", "near": ""}
        g = self.page(c)
        node = g.locator(".tree .node[data-n=drisse]")
        self.assertIn("pass", node.get_attribute("class").split())
        self.assertIn("yes, but already in use", node.inner_text())
        self.assertEqual(node.evaluate("e => { const s = getComputedStyle(e); return [s.borderTopStyle, s.borderRightStyle, s.backgroundColor]; }"), ["dashed", "dashed", "rgba(0, 0, 0, 0)"])

    def test_the_full_tree_folds_what_was_turned_down(self):
        c = search(80)
        for k in range(20, 50):
            c["names"][f"name{k}"].update(reaction=["no", "", 5], **{"from": ""})
        g = self.page(c, docs={})
        g.click(".shapes button:nth-child(2)")
        self.assertEqual(g.locator(".tree.pruned").count(), 0)
        self.assertEqual(g.locator(".tree [data-n=name20]").count(), 0)
        fold = g.locator(".tree .sum.s-no").first
        self.assertRegex(fold.inner_text(), r"^\+ \d+ no$")
        middle = lambda q: g.evaluate("q => { const r = document.querySelector(q).getBoundingClientRect(); return (r.top + r.bottom) / 2; }", q)
        self.assertAlmostEqual(middle(".tree .s-root"), middle(".tree > .br > .kids"), delta=1)  # each name faces the middle of what it gave
        fold.click()
        g.wait_for_timeout(400)
        pack = g.locator(".tree .pack.s-no")
        self.assertIn("Name20", pack.inner_text())  # its names, in the box of the count
        pack.locator(".sum").click()
        self.assertEqual(g.locator(".tree .pack").count(), 0)
        g.click(".tabs .s-no")
        root = lambda: g.locator(".tree .s-root").bounding_box()["x"]
        g.keyboard.press("Escape")
        g.wait_for_timeout(400)
        was = root()
        for k in (20, 21, 22):
            g.locator(f".row[data-n=name{k}] .pick").click()
            g.wait_for_timeout(400)
            self.assertTrue(g.evaluate(self.IN_FRAME))
            self.assertAlmostEqual(root(), was, delta=1)  # written beside its count, it pushes nothing
        g.locator(".row[data-n=name20] .pick").click()
        g.reload()
        g.wait_for_timeout(300)
        self.assertEqual(g.locator(".tree.pruned").count(), 0)  # the shape chosen is kept
        self.assertTrue(g.evaluate(self.IN_FRAME))

    def test_the_name_in_hand_stays_in_the_frame(self):
        for shape in (1, 2):
            g = self.page(search(80), docs={})
            g.click(f".shapes button:nth-child({shape})")
            g.click(".tabs .s-new")
            for i, k in enumerate(range(0, 60, 6)):
                g.locator(".row .pick").nth(k).click()
                self.assertTrue(g.evaluate(self.IN_FRAME), (shape, k))
                g.locator(".row").nth(k).locator(f"[data-v={('no', 'maybe', 'yes')[i % 3]}]").click()
                self.assertTrue(g.evaluate(self.IN_FRAME), (shape, k, "judged"))
            self.assertEqual(self.errors, [])

    def test_the_name_in_hand_is_found_in_the_tree_of_a_new_version(self):
        """The site hands the place over late to a browser that keeps nothing; on a phone, the list hid the tree meanwhile."""
        shut = "for (const k of ['localStorage', 'sessionStorage']) Object.defineProperty(window, k, { get() { throw new Error('refused'); } });"
        for size in ((1366, 768), (390, 844)):
            for shape in (1, 2):
                hot = shut + "window.claude = { use: async () => null, hot: { snapshot: f => (window.state = f), ready: f => setTimeout(() => f(%s), 600) } };"
                c = search(80)
                g = self.page(c, size=size)
                g.add_init_script(hot % "{}")
                g.reload()
                g.wait_for_timeout(800)
                if size[0] < 640:
                    g.click(".tabs .wood")
                g.click(f".shapes button:nth-child({shape})")
                g.click(".tabs .s-new")
                g.locator(".row .pick").nth(40).click()
                g.wait_for_timeout(100)
                state = g.evaluate("window.state()")
                for i in range(30):
                    c["names"][f"fresh{i}"] = {**copy.deepcopy(c["names"]["name3"]), "name": f"Fresh{i}", "from": "", "wave": 3}
                c["names"] = dict(sorted(c["names"].items(), key=lambda kx: not kx[0].startswith("fresh")))
                with open(self.path, "w", encoding="utf-8") as f:
                    f.write(board.page(c, parts(c)))
                g.add_init_script(hot % json.dumps(state))
                g.reload()
                g.wait_for_timeout(900)
                if size[0] < 640:
                    g.click(".tabs .wood")
                    g.wait_for_timeout(200)
                self.assertTrue(g.evaluate(self.IN_FRAME), (size, shape))
                self.assertEqual(self.errors, [])
                g.context.close()

    def families(self):
        """Five parents and their children, some names to judge at the end of a branch without a yes; cards of every height."""
        c = search(90)
        N = c["names"]
        for i, x in enumerate(N.values()):
            x.pop("reaction", None)
            x["wave"], x["from"] = 1, ""
            x["weak"] = "a weak point " * (1 + 25 * (i % 3))
        for k in range(5):
            N[f"name{k + 3}"]["reaction"] = ["maybe", "", 5]
            for i in range(12):
                x = N[f"name{10 + k * 12 + i}"]
                x["from"] = f"Name{k + 3}"
                if i < 2 and k < 4:
                    x["wave"] = 2
                else:
                    x["reaction"] = ["maybe" if k > 1 and i % 3 == 1 else "no", "", 5]
        c["wave"] = 2
        return c

    def test_a_short_frame_folds_but_not_what_is_to_judge(self):
        g = self.page(self.families(), size=(1366, 420), docs={})
        self.assertGreater(g.locator('.tree .twig[aria-expanded="false"]').count(), 0)  # the tightest level
        written = g.evaluate("[...document.querySelectorAll('.tree [data-n]')].map(e => e.dataset.n)")
        self.assertEqual([f"name{10 + k * 12 + i}" for k in range(4) for i in range(2) if f"name{10 + k * 12 + i}" not in written], [])

    def test_an_opinion_folds_no_other_name(self):
        g = self.page(self.families(), size=(1366, 420), docs={})
        look = """[document.querySelector('.tree').style.transform.match(/scale.*/)[0], [...document.querySelectorAll('.tree .node:not(.s-root)')].map(e => e.dataset.n),
            [...document.querySelectorAll('.tree .twig[aria-expanded="false"]')].map(e => e.parentElement.firstChild.dataset.n)]"""
        g.click(".tabs .s-new")
        scale, cards, folded = g.evaluate(look)
        for n, v in (("name10", "no"), ("name11", "no"), ("name22", "no"), ("name23", "no"), ("name34", "maybe"), ("name35", "maybe"), ("name46", "maybe")):  # two branches lose their last name
            g.locator(f".row[data-n={n}] [data-v={v}]").click()
            now, left, tucked = g.evaluate(look)
            self.assertEqual(now, scale)
            self.assertEqual([k for k in cards if k not in left], [], n)
            self.assertEqual([k for k in tucked if k not in folded], [], n)
            cards = left
        self.assertEqual([n for n in ("name34", "name35", "name46") if n not in left], ["name46"])  # liked: a card once its family is judged
        g.reload()
        g.wait_for_timeout(300)
        self.assertEqual(sorted(g.evaluate(look)[1]), sorted(left))  # nor does another load

    PLACES = """[...document.querySelectorAll('.tree .node, .tree .chip, .tree .sum')].map(e => { e.getAnimations().forEach(a => a.finish()); const r = e.getBoundingClientRect(); return [e.dataset.n || e.dataset.k || 'root', Math.round(r.left), Math.round(r.top)]; })"""

    def test_nothing_moves_until_a_family_is_judged(self):
        for shape in (1, 2):
            g = self.page(self.families(), size=(1884, 1000), docs={})
            g.click(f".shapes button:nth-child({shape})")
            g.click(".tabs .s-new")
            before = g.evaluate(self.PLACES)
            g.locator(".row[data-n=name10] [data-v=no]").click()
            self.assertEqual(g.evaluate(self.PLACES), before, shape)
            self.assertIn("s-no", g.locator(".tree [data-n=name10]").get_attribute("class").split())
            g.locator(".row[data-n=name11] .pick").click()
            g.locator(".row[data-n=name11] [data-v=no]").click()
            self.assertEqual(g.locator(".tree [data-n=name10]").count(), 1, shape)  # its brother is still in hand
            g.locator(".row[data-n=name22] .pick").click()
            self.assertEqual(g.locator(".tree [data-n=name10]").count(), 0, shape)
            g.locator(".row[data-n=name10] [data-v=yes]").click()  # taken back: its place at once
            self.assertEqual(g.locator(".tree .node[data-n=name10]").count(), 1, shape)
            self.assertEqual(self.errors, [])

    def test_the_tree_is_arranged_again_after_the_last_name(self):
        """The branches closed for want of room open again, and the best comes first."""
        for shape in (1, 2):
            c = self.families()
            for k in range(10, 70):  # one maybe asleep in three branches, one name to judge in the last
                c["names"][f"name{k}"].update(wave=1, reaction=["maybe" if k in (11, 23, 35) else "no", "", 5])
            c["names"]["name58"].update(wave=2)
            c["names"]["name58"].pop("reaction")
            for x in c["names"].values():
                if not x.get("reaction") and x["name"] != "Name58":
                    x["reaction"] = ["no", "", 5]
            g = self.page(c, size=(1366, 520), docs={})
            g.click(f".shapes button:nth-child({shape})")
            g.click(".tabs .s-new")
            first = "document.querySelector('.tree .kids .node').dataset.n"
            self.assertNotEqual(g.evaluate(first), "name7")
            g.locator(".row[data-n=name58] [data-v=yes]").click()
            self.assertNotEqual(g.evaluate(first), "name7")  # nothing moves around the name in hand
            g.keyboard.press("Escape")
            self.assertEqual(g.evaluate(first), "name7", shape)

    def test_the_full_tree_closes_what_is_asleep_to_fit(self):
        c = self.families()
        c["names"]["name47"]["reaction"] = ["yes", "", 5]
        for height, some in ((1400, False), (600, True)):
            g = self.page(c, size=(1366, height), docs={})
            g.click(".shapes button:nth-child(2)")
            folded = g.evaluate("[...document.querySelectorAll('.tree .twig[aria-expanded=\"false\"]')].map(e => e.parentElement.firstChild.dataset.n)")
            self.assertEqual("name7" in folded, some)  # only maybes in it
            self.assertEqual([n for n in ("name3", "name4", "name5", "name6") if n in folded], [])
        g.click(".tabs .s-maybe")
        g.locator(".row[data-n=name59] .pick").click()  # in the closed branch: written beside it, which stays closed
        self.assertTrue(g.evaluate(self.IN_FRAME))
        self.assertEqual(g.locator(".tree .hold:has([data-n=name7]) .twig").get_attribute("aria-expanded"), "false")
        self.assertEqual(self.errors, [])

    def test_a_yes_is_never_hidden(self):
        """Whatever the page closes or counts for want of room."""
        c = self.families()
        for k in range(10, 70):
            c["names"][f"name{k}"].update(wave=1, reaction=["maybe" if k % 6 == 1 else "no", "", 5])
        c["names"]["name61"]["reaction"] = ["yes", "", 5]  # alone in a branch where nothing is left to judge
        c["names"]["name30"].update(wave=2)
        c["names"]["name30"].pop("reaction")
        for shape in (1, 2):
            g = self.page(c, size=(1366, 420), docs={})
            g.click(f".shapes button:nth-child({shape})")
            self.assertGreater(g.locator('.tree .twig[aria-expanded="false"], .tree .sum.s-maybe').count(), 0)
            self.assertEqual(g.locator(".tree [data-n=name61]").count(), 1, shape)

    def test_a_name_in_a_count_comes_out_when_it_runs_again(self):
        """A maybe of the latest wave held in a count: taken back, or liked from elsewhere, it is written again."""
        c = self.families()
        for n in ("name22", "name34"):
            c["names"][n]["reaction"] = ["maybe", "", 5]
        g = self.page(c, size=(1366, 420), docs={})
        self.assertEqual(g.locator(".tree [data-n=name22], .tree [data-n=name34]").count(), 0)
        g.click(".tabs .s-maybe")
        g.locator(".row[data-n=name22] [data-v=maybe]").click()  # a second click takes it back
        self.assertEqual(g.locator(".tree [data-n=name22]").count(), 1)
        g.evaluate("window.docs.name34 = { name: 'Name34', verdict: 'yes', comment: '', at: Date.now() + 5 }; window.f({ docs: Object.entries(window.docs).map(([id, d]) => ({ id, data: () => d })) })")
        self.assertEqual(g.locator(".tree .node[data-n=name34]").count(), 1)

    def test_an_opinion_neither_opens_nor_shifts(self):
        g = self.page(self.families(), size=(1366, 600), docs={})
        g.click(".shapes button:nth-child(2)")
        twig = ".tree .hold:has([data-n=name7]) .twig"
        g.click(".tabs .s-maybe")
        g.locator(".row[data-n=name59] .pick").click()
        g.locator(".row[data-n=name59] [data-v=no]").click()
        self.assertEqual(g.locator(twig).get_attribute("aria-expanded"), "false")
        view = "document.querySelector('.tree').style.transform"
        [*g.locator(".tree .sum").all()][-1].evaluate("e => e.click()")
        g.wait_for_timeout(500)
        g.locator(".tree .chip").last.click()
        before = g.evaluate(view)
        g.keyboard.press("Escape")
        self.assertEqual(g.evaluate(view), before)  # letting go moves nothing either

    def test_what_is_opened_comes_into_the_frame(self):
        c = self.families()
        for shape in (1, 2):
            g = self.page(c, size=(1366, 768), docs={})
            g.click(f".shapes button:nth-child({shape})")
            box = g.locator(".wood-box").bounding_box()
            g.evaluate("[...document.querySelectorAll('.tree .sum')].at(-1).click()")
            g.wait_for_timeout(500)
            r = g.evaluate("[...document.querySelectorAll('.tree [data-of]')].map(e => e.getBoundingClientRect()).map(r => [r.top, r.bottom])[0]")
            self.assertGreaterEqual(r[0], box["y"], shape)
            self.assertLessEqual(r[1], box["y"] + box["height"], shape)
        # a box which shows already pulls nothing aside, even in a tree wider than its frame
        c = search(60)
        for k in range(5, 12):
            c["names"][f"name{k}"].update(reaction=["yes", "", 5], **{"from": f"name{k - 1}"})
        for k in range(20, 40):
            c["names"][f"name{k}"].update(reaction=["no", "", 5], **{"from": ""})
        g = self.page(c, size=(1366, 768), docs={})
        g.click(".shapes button:nth-child(2)")
        g.keyboard.press("Escape")
        root = lambda: g.locator(".tree .s-root").bounding_box()["x"]
        was = root()
        g.evaluate("document.querySelector('.tree [data-k=\"/no\"]').click()")
        g.wait_for_timeout(500)
        self.assertGreater(g.evaluate("document.querySelector('.tree').getBoundingClientRect().right - document.querySelector('.wood-box').getBoundingClientRect().right"), 0)
        self.assertEqual(g.locator(".tree .pack").count(), 1)
        self.assertAlmostEqual(root(), was, delta=1)

    def test_a_comment_pushes_no_other_name(self):
        """It takes its line when the tree is arranged again; until then the card holds it."""
        c = self.families()
        c["names"]["name5"]["reaction"] = ["yes", "said before", 5]
        for size in ((1884, 1000), (1366, 420)):  # in a short frame, some maybes are only a word
            for shape in (1, 2):
                g = self.page(c, size=size, docs={})
                g.click(f".shapes button:nth-child({shape})")
                self.assertEqual(g.locator(".tree [data-n=name5] i").inner_text(), "said before")
                for n, text in (("name3", "crisp, but long to say"), ("name46", "why not"), ("name5", ""), ("name6", "short")):
                    g.click(f".tabs .s-{ {'name46': 'new', 'name5': 'yes'}.get(n, 'maybe')}")
                    g.locator(f".row[data-n={n}] .pick").click()
                    before = g.evaluate(self.PLACES)
                    g.fill(".card textarea", text)
                    g.locator(".card textarea").blur()
                    self.assertEqual(g.evaluate("window.docs")[n]["comment"], text)
                    self.assertEqual(g.evaluate(self.PLACES), before, (size, shape, n))
                g.keyboard.press("Escape")
                before = g.evaluate(self.PLACES)
                g.reload()
                g.wait_for_timeout(300)
                self.assertEqual(g.evaluate(self.PLACES), before, (size, shape))
                g.locator(".tools button").last.click()  # arranged again: each comment has its line
                self.assertEqual(g.locator(".tree [data-n=name3] i").inner_text(), "crisp, but long to say")
                self.assertEqual(g.locator(".tree [data-n=name5] i").count(), 0)
                self.assertEqual(self.errors, [])

    def test_a_box_closed_gives_the_view_back(self):
        view = "document.querySelector('.tree').style.transform"
        flip = "k => document.querySelector(`.tree [data-k=\"${k}\"]`).click()"
        for shape, height in ((1, 380), (2, 460), (2, 768)):  # the last one fits whole, until a box opens
            g = self.page(self.families(), size=(1366, height), docs={})
            g.click(f".shapes button:nth-child({shape})")
            g.keyboard.press("Escape")
            first = g.evaluate(view)
            low = g.evaluate("[...document.querySelectorAll('.tree .sum')].map(e => e.dataset.k).slice(-3)")
            for k in low:
                g.evaluate(flip, k)
                g.wait_for_timeout(500)
            if height < 768:
                self.assertNotEqual(g.evaluate(view), first, shape)
            for k in low:  # in another order than they were opened
                g.evaluate(flip, k)
                g.wait_for_timeout(500)
            self.assertEqual(g.evaluate(view), first, shape)
            g.evaluate(flip, low[-1])
            g.wait_for_timeout(500)
            box = g.locator(".wood-box").bounding_box()
            g.mouse.move(box["x"] + 300, box["y"] + 60)
            g.mouse.wheel(0, -30)  # moved by hand since: the view is the reader's
            root = "document.querySelector('.tree .s-root').getBoundingClientRect().top"
            stood = g.evaluate(root)
            g.evaluate(flip, low[-1])
            g.wait_for_timeout(500)
            self.assertAlmostEqual(g.evaluate(root), stood, delta=1)
            self.assertEqual(self.errors, [])

    def test_a_box_closed_gives_the_view_back_after_a_name_was_picked_or_the_page_loaded_again(self):
        view = "document.querySelector('.tree').style.transform"
        # a count, or the sign of a branch: "/no" or a name
        flip = "k => (document.querySelector(`.tree [data-k=\"${k}\"]`) || document.querySelector(`.tree .br:has(> .hold > [data-n=\"${k}\"]) > .hold > .twig`)).click()"
        pick = """k => [...(document.querySelector(`.tree [data-of="${k}"]`) || document.querySelector(`.tree .br:has(> .hold > [data-n="${k}"]) > .kids`)).querySelectorAll('[data-n]')].at(-1)?.click()"""
        for shape, height in ((1, 380), (2, 460)):
            for again in (False, True):
                g = self.page(self.families(), size=(1366, height), docs={})
                g.emulate_media(reduced_motion="reduce")
                g.click(f".shapes button:nth-child({shape})")
                g.keyboard.press("Escape")
                first, moved = g.evaluate(view), 0
                for k in g.evaluate("[...document.querySelectorAll('.tree .sum')].map(e => e.dataset.k).slice(-6)") + g.evaluate("[...document.querySelectorAll('.tree .twig[aria-expanded=\"false\"]')].map(e => e.parentElement.firstChild.dataset.n)"):
                    g.evaluate(flip, k)
                    g.wait_for_timeout(60)
                    opened = g.evaluate(view)
                    g.evaluate(pick, k)
                    g.wait_for_timeout(60)
                    moved += g.evaluate(view) != opened
                    g.keyboard.press("Escape")
                    if again:
                        g.reload()
                        g.wait_for_timeout(300)
                    g.evaluate(flip, k)
                    g.wait_for_timeout(60)
                    self.assertEqual(g.evaluate(view), first, (shape, again, k))
                if shape == 2:
                    self.assertTrue(moved)
                self.assertEqual(self.errors, [])

    def test_a_name_turned_down_says_what_else_is_in_the_way(self):
        """A yes would be refused when the opinions are read: the page offers to bring the name back instead."""
        c = search()
        c["names"]["hublot"]["homonym"] = {"verdict": "same-field", "evidence": "https://example.org/hublot", "near": ""}
        behind = lambda x: names.behind(c, x)
        path = os.path.join(self.dir.name, "behind.html")
        self.assertEqual(names.refusal(c, c["names"]["hublot"])[0], "field")  # heavier than the opinion: ruled out
        c["brief"].update(exposure="commercial", classes=[42])
        c["names"]["hublot"].update(homonym={"verdict": "none"}, screen={"trademarks-fr": ["taken", "identical: HUBLOT (cl. 14)", 1]})
        html = board.page(c, {**parts(c), "behind": behind, "weight": "block", "known": names.known})
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        g = self.page(docs={})
        g.goto("file://" + path)
        g.wait_for_timeout(150)
        g.click(".tabs .s-no")
        self.assertEqual(g.locator(".row[data-n=hublot] button[data-v]").evaluate_all("L => L.map(b => b.dataset.v)"), ["no", "accept"])
        g.locator(".row[data-n=hublot] .pick").click()
        self.assertIn("identical: HUBLOT", g.inner_text(".card"))
        self.assertEqual(g.inner_text(".card .state"), "no")
        g.locator(".row[data-n=hublot] [data-v=no]").click()  # the opinion withdrawn, the mark remains
        self.assertEqual(g.inner_text(".card .state"), "trade mark")
        g.locator(".row[data-n=hublot] [data-v=accept]").click()
        self.assertEqual(g.evaluate("window.docs.hublot.verdict"), "accept")
        self.assertIsNone(names.opine(c, c["names"]["hublot"], "accept", ""))
        self.assertIsNone(names.refusal(c, c["names"]["hublot"]))
        self.assertEqual(self.errors, [])

    def test_the_view_follows_the_reader(self):
        """Letting go moves nothing; the end of a wave, or a new one, shows the tree from its top again."""
        view = "document.querySelector('.tree').style.transform.match(/-?[\\d.]+/g).map(Number)"
        c = self.families()
        g = self.page(c, size=(1366, 460), docs={})
        g.click(".shapes button:nth-child(2)")
        g.click(".tabs .s-maybe")
        g.locator(".row[data-n=name7] .pick").click()
        before = g.evaluate(view)
        self.assertLess(before[1], 0)
        g.keyboard.press("Escape")
        self.assertEqual(g.evaluate(view), before)
        g = self.page(c, size=(1366, 460), docs={})
        g.keyboard.press("Escape")
        g.click(".shapes button:nth-child(2)")
        g.evaluate("[...document.querySelectorAll('.tree .sum')].at(-1).click()")
        g.wait_for_timeout(500)
        self.assertLess(g.evaluate(view)[1], 0)
        c["names"]["fresh"] = {**copy.deepcopy(c["names"]["name10"]), "name": "Fresh", "wave": 3}
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(board.page(c, parts(c)))
        g.reload()
        g.wait_for_timeout(300)
        self.assertEqual(g.evaluate(view)[1], 8)
        g.keyboard.press("Escape")
        g.evaluate("[...document.querySelectorAll('.tree .sum[aria-expanded=false]')].at(-1)?.click()")
        box = g.locator(".wood-box").bounding_box()
        g.mouse.move(box["x"] + 200, box["y"] + 60)
        g.mouse.wheel(0, 200)
        self.assertLess(g.evaluate(view)[1], 0)
        g.click(".tabs .s-new")
        g.locator(".row[data-n=fresh] [data-v=no]").click()
        g.keyboard.press("Escape")
        self.assertEqual(g.evaluate(view)[1], 8)

    def test_an_opinion_keeps_its_buttons_in_the_frame(self):
        c = self.families()
        for a, b in (("name10", "Name3"), ("name20", "Name10"), ("name21", "Name20")):
            c["names"][a].update(wave=2, **{"from": b})
            c["names"][a].pop("reaction", None)
        for width in range(1360, 1800, 40):
            g = self.page(c, size=(width, 900), docs={})
            g.click(".shapes button:nth-child(2)")
            g.click(".tabs .s-new")
            g.locator(".row[data-n=name21] .pick").click()
            g.locator(".row[data-n=name21] [data-v=no]").click()
            box, acts = g.locator(".wood-box").bounding_box(), g.locator(".tree .hold .acts").bounding_box()
            self.assertLessEqual(acts["x"] + acts["width"], box["x"] + box["width"], width)
            g.context.close()

    def test_new_names_open_a_branch_closed_by_hand(self):
        c = self.families()
        g = self.page(c, size=(1884, 1000), docs={})
        twig = ".tree .hold:has([data-n=name3]) .twig"
        g.click(twig)
        self.assertEqual(g.locator(twig).get_attribute("aria-expanded"), "false")
        g.reload()
        g.wait_for_timeout(300)
        self.assertEqual(g.locator(twig).get_attribute("aria-expanded"), "false")  # kept as long as nothing comes in it
        c["names"]["fresh"] = {**copy.deepcopy(c["names"]["name10"]), "name": "Fresh", "wave": 3}
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(board.page(c, parts(c)))
        g.reload()
        g.wait_for_timeout(300)
        self.assertEqual(g.locator(twig).get_attribute("aria-expanded"), "true")

    def test_an_opinion_from_the_list_brings_its_name_in_the_tree(self):
        c = self.families()
        for x in c["names"].values():
            if x.get("reaction", [""])[0] == "no":
                x["reaction"][1] = "dull"
        for shape in (1, 2):
            g = self.page(c, docs={})
            g.click(f".shapes button:nth-child({shape})")
            g.click(".tabs .s-new")
            for n in ("name46", "name23", "name47"):
                box = g.locator(".wood-box").bounding_box()
                g.mouse.move(box["x"] + 200, box["y"] + 60)
                g.mouse.wheel(0, 1500)  # moved away from the name before
                g.locator(f".row[data-n={n}] [data-v=no]").click()
                g.wait_for_timeout(60)
                self.assertTrue(g.evaluate(self.IN_FRAME), (shape, n))

    def test_a_card_of_another_height_does_not_push_the_name_out(self):
        """The frame changes under names that are still sliding: where they are going counts, not where they pass."""
        for size, shape in (((1366, 768), 2), ((1366, 768), 1), ((390, 844), 1)):
            c = self.families()
            for x in c["names"].values():
                if x.get("reaction", [""])[0] == "no":
                    x["reaction"][1] = "dull"  # a card of its own in the full tree, which grows tall
            g = self.page(c, size=size, docs={})
            if size[0] < 640:
                g.click(".tabs .wood")
            g.click(f".shapes button:nth-child({shape})")
            for n in ("name10", "name48", "name23", "name80", "name35", "name61", "name12"):
                if size[0] < 640:
                    g.evaluate(f"document.querySelector('.tree [data-n={n}]')?.click()")
                else:
                    g.click(f".tabs .s-{(c['names'][n].get('reaction') or ['new'])[0]}")
                    g.locator(f".row[data-n={n}] .pick").click()
                g.wait_for_timeout(120)
                self.assertTrue(g.evaluate("document.querySelector('.card').hidden") or g.evaluate(self.IN_FRAME), (size, shape, n))

    def test_a_tree_moved_away_is_not_brought_back(self):
        g = self.page(self.families(), docs={})
        g.click(".tabs .s-new")
        g.locator(".row .pick").nth(1).click()
        box = g.locator(".wood-box").bounding_box()
        g.mouse.move(box["x"] + 200, box["y"] + 100)
        g.mouse.wheel(0, 900)
        g.wait_for_timeout(100)
        self.assertFalse(g.evaluate(self.IN_FRAME))
        g.evaluate("document.querySelector('.card').style.minHeight = '400px'")
        g.wait_for_timeout(200)
        self.assertFalse(g.evaluate(self.IN_FRAME))
        g.locator(".row .pick").nth(2).click()  # another choice calls it back
        self.assertTrue(g.evaluate(self.IN_FRAME))

    def test_names_slide_unless_motion_is_unwelcome(self):
        for motion in ("no-preference", "reduce"):
            g = self.page(self.families(), docs={}, reduced_motion=motion)
            g.click(".shapes button:nth-child(2)")
            g.wait_for_timeout(500)
            g.evaluate("document.querySelector('.tree .twig[aria-expanded=true]').click()")
            self.assertEqual(g.evaluate("document.querySelector('.tree').getAnimations({ subtree: true }).length > 0"), motion != "reduce")

    def test_the_picture_says_what_is_folded(self):
        spy = "window.said = []; { const w = CanvasRenderingContext2D.prototype.fillText; CanvasRenderingContext2D.prototype.fillText = function (t, x, y) { said.push([t, x + this.measureText(t).width, this.canvas.width / this.getTransform().a]); w.call(this, t, x, y); }; } null"
        c = self.families()
        c["brief"]["project"] = "A project whose name is much longer than its tree would be wide"
        for x in c["names"].values():
            x["reaction"] = x.get("reaction") or ["no", "", 5]
        g = self.page(c, size=(1366, 560), accept_downloads=True)
        g.locator(".tree .twig").first.click()
        folded = g.evaluate("""[...document.querySelectorAll('.tree .twig[aria-expanded="false"]')].map(e => e.textContent)""")
        self.assertTrue(folded)
        g.evaluate(spy)
        g.click(".out-menu summary")
        with g.expect_download():
            g.click(".to-png")
        said = g.evaluate("window.said")
        self.assertIn(folded[0], [t for t, _, _ in said])
        self.assertEqual([t for t, end, width in said if end > width], [])

    def test_the_picture_leaves_out_a_replaced_comment(self):
        """The old one still holds its width in the page, unseen."""
        c = self.families()
        c["names"]["name5"]["reaction"] = ["yes", "outdated", 5]
        g = self.page(c, size=(1366, 768), accept_downloads=True)
        g.click(".tabs .s-yes")
        g.locator(".row[data-n=name5] .pick").click()
        g.fill(".card textarea", "current")
        g.locator(".card textarea").blur()
        g.keyboard.press("Escape")
        g.evaluate("window.said = []; { const w = CanvasRenderingContext2D.prototype.fillText; CanvasRenderingContext2D.prototype.fillText = function (t, x, y) { said.push(t); w.call(this, t, x, y); }; } null")
        for button in (".to-png", ".to-pdf"):
            g.click(".out-menu summary")
            with g.expect_download():
                g.click(button)
        said = g.evaluate("window.said")
        self.assertIn("current", said)
        self.assertFalse("outdated" in said)

    def test_general_notes_have_their_place(self):
        c = search()
        c["notes"] = [["prefers <b>short names</b>", 1767225600000], ["no colour", 1767225660000]]
        for size in ((1366, 768), (390, 844)):
            g = self.page(c, size=size)
            g.click(".ask summary")
            self.assertIn("prefers <b>short names</b>", g.inner_text(".ask dl"))
            self.assertNotIn("short names", g.inner_text("main"))
            self.assertEqual(g.locator(".count").is_visible(), size[0] > 1040)
        self.assertIn("## General notes", board.plain(c, parts(c)))

    def test_exports(self):
        for size in ((1366, 768), (390, 844)):
            g = self.page(size=size, accept_downloads=True)
            for button, start in ((".to-png", b"\x89PNG"), (".to-pdf", b"%PDF")):
                g.click(".out-menu summary")
                with g.expect_download() as d:
                    g.click(button)
                with open(d.value.path(), "rb") as f:
                    data = f.read()
                self.assertTrue(data.startswith(start))
            self.assertIn(b"definition/%E9cubier", data)
            self.assertEqual(self.errors, [])

    def test_the_page_of_tastes_fits_and_cuts_no_word(self):
        text = ("# Tastes\n\n| Name | Surface | Second layer | Why | Source | Verdict |\n|---|---|---|---|---|---|\n"
                f"| Constellation | Carpentry | a rather long account of what lies behind | soft | https://example.org/{'a' * 120} | refused |\n")
        cut = """() => { const cut = []; for (const c of document.querySelectorAll('main th, main td')) { if (c.querySelector('span')) continue;
          const w = document.createTreeWalker(c, 4); while (w.nextNode()) for (const m of w.currentNode.data.matchAll(/\\w+/g)) {
            const r = document.createRange(); r.setStart(w.currentNode, m.index); r.setEnd(w.currentNode, m.index + m[0].length);
            if (new Set([...r.getClientRects()].map(x => Math.round(x.top))).size > 1) cut.push(m[0]); } } return cut; }"""
        for width in (1366, 820, 721, 720, 390, 360):
            x = self.browser.new_context(viewport={"width": width, "height": 800})
            self.addCleanup(x.close)
            g = x.new_page()
            g.set_content(prefs.page(text))
            self.assertEqual(g.evaluate(cut), [], width)
            self.assertEqual(g.evaluate("document.documentElement.scrollWidth"), width)


if __name__ == "__main__":
    unittest.main()
