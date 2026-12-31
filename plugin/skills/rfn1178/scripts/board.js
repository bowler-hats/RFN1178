"use strict";
// The page of a search: names to judge, the tree they form, one card. Opinions are saved by the page where the session
// offers a database, else in this browser with a text to copy. Everything shown is set as text, never as markup.
(() => {
  const read = id => JSON.parse(document.getElementById(id).textContent),
    { T, names: N, project, notes } = read("view");
  const $ = q => document.querySelector(q),
    table = () => Object.create(null), // a name may well be "constructor"
    by = table(),
    now = table(),
    dirty = new Set(),
    busy = new Set(),
    open = new Set(),
    fresh = new Set(), // to judge, and come since the last visit; until they are seen
    shelf = "naming:" + project;
  const main = $("main"),
    list = $(".list"),
    tree = $(".tree"),
    card = $(".card"),
    tabs = $(".tabs"),
    told = $(".told");
  let store = null,
    local = false,
    tab = "",
    on = null,
    field = null,
    ready = false, // the place is kept once it has been found again
    tucked = false, // the bar of a small screen, out of the way
    calm = 0, // until then, what scrolls is not the reader's doing
    wait = 0;
  for (const x of N) {
    by[x.id] = x;
    now[x.id] = { verdict: x.v, comment: x.c, at: x.at };
  }

  function el(tag, props = {}, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(props))
      k === "on" ? e.addEventListener("click", v) : k in e && k !== "list" ? (e[k] = v) : e.setAttribute(k, v);
    e.append(...kids.filter(k => k != null && k !== ""));
    return e;
  }
  // drawn here: a star, a check, a wave (more or less), a cross; taking a name back has no sign, only its word
  const SHAPES = {
    yes: "M2.5 8.5l3.5 3.5 7.5-8",
    adopt: "M8 1.8l1.9 4 4.3.6-3.1 3 .7 4.3L8 11.6l-3.8 2.1.7-4.3-3.1-3 4.3-.6z",
    maybe: "M2 9.5c2-4 4-4 6-1.5s4 2.5 6-1.5",
    no: "M3.5 3.5l9 9M12.5 3.5l-9 9",
  };
  function icon(v) {
    if (!SHAPES[v]) return null;
    const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"),
      p = document.createElementNS(s.namespaceURI, "path");
    s.setAttribute("viewBox", "0 0 16 16");
    s.setAttribute("class", "icon");
    s.setAttribute("aria-hidden", "true");
    p.setAttribute("d", SHAPES[v]);
    s.append(p);
    return s;
  }
  const state = n => {
    const v = now[n].verdict;
    return v === "accept" ? "new" : v || by[n].idle;
  };
  const label = n => {
    const v = now[n].verdict;
    return v ? T["s_" + v] : by[n].label;
  };
  const group = n => ({ adopt: "adopt", yes: "yes", maybe: "maybe", no: "no", out: "out", rest: "rest" })[state(n)] || "judge";
  const changed = () => N.filter(x => now[x.id].verdict !== x.v || now[x.id].comment.trim() !== x.c.trim()).map(x => x.id);
  function linked(text) {
    const out = [],
      re = /https?:\/\/[^\s<>"'`|()]+/g;
    let at = 0,
      m;
    while ((m = re.exec(text))) {
      const u = m[0].replace(/[.,;:]+$/, "");
      out.push(
        text.slice(at, m.index),
        el("a", { href: u, target: "_blank", rel: "noopener", textContent: u.replace(/^https?:\/\//, "").slice(0, 48) }),
      );
      at = m.index + u.length;
    }
    return [...out, text.slice(at)];
  }
  const press = (box, n) =>
    box.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.v === now[n].verdict)));
  function acts(n) {
    const box = el(
      "div",
      { className: "acts" },
      ...by[n].acts.map(v => {
        const word = T["v_" + v];
        const b = el(
          "button",
          {
            type: "button",
            "aria-label": `${word}, ${by[n].name}`,
            on: () => {
              typed();
              if (n !== on && wide()) {
                on = n;
                away = false;
                drawCard();
              }
              say(n, { verdict: now[n].verdict !== v ? v : by[n].v === "adopt" ? "adopt" : "" }); // a second click takes it back
            },
          },
          icon(v),
          el("span", { textContent: word }),
        );
        b.dataset.v = v;
        return b;
      }),
    );
    press(box, n);
    return box;
  }

  // ---- the list: its rows stay in place while opinions are given, and are sorted again when a tab is opened
  function look() {
    // opening the tab shows the new names, except those a scrolled list still holds above; true when some are told no more
    const before = fresh.size;
    if (tab !== "judge" || !list.offsetParent) return false;
    const top = list.getBoundingClientRect().top + 1;
    for (const n of fresh) if (!(row(n)?.getBoundingClientRect().bottom <= top)) fresh.delete(n);
    return fresh.size !== before;
  }
  const higher = el("button", {
    type: "button",
    className: "above s-new",
    hidden: true,
    on: () => {
      show("judge");
      tabs.querySelector('[aria-pressed="true"]')?.focus();
    },
  });
  higher.addEventListener("wheel", e => (list.scrollTop += e.deltaY), { passive: true });
  list.before(higher); // over the list, whose lines never move when it comes or goes
  function count() {
    const n = [...fresh].filter(k => group(k) === "judge").length;
    return n > 1 ? T.freshN.replace("{n}", n) : n ? T.fresh1 : "";
  }
  function tellAbove() {
    const news = count();
    higher.hidden = tab !== "judge" || !list.offsetParent || !news;
    higher.textContent = "↑ " + news;
    higher.setAttribute("aria-label", `${news}, ${T.above}`);
  }
  function drawTabs() {
    const n = { adopt: 0, judge: 0, yes: 0, maybe: 0, no: 0, out: 0, rest: 0 },
      woods = main.classList.contains("woods"),
      focused = [...tabs.children].indexOf(document.activeElement);
    look();
    tellAbove();
    const news = higher.hidden ? count() : "";
    N.forEach(x => n[group(x.id)]++);
    tabs.replaceChildren(
      ...Object.keys(n)
        .filter(k => n[k] || k !== "adopt")
        .map(k =>
          el(
            "button",
            {
              type: "button",
              className: "s-" + (k === "judge" ? "new" : k),
              "aria-pressed": String(k === tab && !woods),
              "aria-label": `${n[k]} ${T["t_" + k]}${k === "judge" && news ? ", " + news : ""}`,
              on: () => show(k),
            },
            el("b", { textContent: n[k] }),
            " ",
            icon(k),
            el("span", { textContent: T["t_" + k] }),
            k === "judge" && news ? el("span", { className: "fresh", textContent: news }) : null,
          ),
        ),
      el("button", {
        type: "button",
        className: "wood s-root",
        "aria-pressed": String(woods),
        textContent: T.tree,
        on: () => {
          main.classList.add("woods");
          tuck(false);
          drawTabs();
          drawTree();
          keepPlace();
        },
      }),
    );
    tabs.children[focused]?.focus();
  }
  function show(k, also = [], woods = false) {
    // woods: the tree keeps the place of the list on a small screen
    tab = k;
    main.classList.toggle("woods", woods);
    const L = N.filter(x => group(x.id) === k || also.includes(x.id)).sort((a, b) => b.wave - a.wave),
      waves = new Set(L.map(x => x.wave));
    list.replaceChildren(
      ...L.flatMap((x, i) => {
        const r = el(
          "div",
          { className: "row" },
          el(
            "button",
            { type: "button", className: "pick", on: () => pick(x.id) },
            el("span", { className: "name", textContent: x.name }),
            el("span", { className: "soft", textContent: x.idle === "out" ? x.reason.replace(/https?:\/\/(www\.)?/g, "") : x.second }),
          ),
          acts(x.id),
        );
        r.dataset.n = x.id;
        r.addEventListener("mouseenter", () => trace(x.id));
        r.addEventListener("mouseleave", () => trace(on));
        return [waves.size > 1 && (!i || L[i - 1].wave !== x.wave) ? el("h2", { textContent: T.wave.replace("{n}", x.wave) }) : "", r];
      }).filter(Boolean),
    );
    list.prepend(el("p", { className: "hint soft", textContent: T["h_" + k] }));
    if (!L.length) list.append(el("p", { className: "soft", textContent: k === "judge" && N.length ? T.nojudge : T.none }));
    list.scrollTop = 0;
    if (ready) tuck(false);
    drawTabs();
    paintRows();
    keepPlace();
  }
  function paintRows() {
    list.querySelectorAll(".row").forEach(r => {
      const n = r.dataset.n;
      r.className = `row s-${state(n)}${n === on ? " on" : ""}`;
      press(r.querySelector(".acts"), n);
    });
  }

  // ---- the card of one name, where comments are written
  const wide = () => matchMedia("(min-width:641px)").matches,
    row = n => list.querySelector(`.row[data-n="${n}"]`);
  function pick(n) {
    // one selection for the list, the tree and the card
    typed();
    if (n === on) return drop(); // a second click lets go
    on = n;
    if (!row(n)) show(group(n), [], main.classList.contains("woods"));
    drawCard();
    paintRows();
    calm = Date.now() + 350; // moved by the page, not by the reader
    if (row(n)?.offsetParent) row(n).scrollIntoView({ block: "nearest" });
    glide(() => {
      drawTree();
      const { x, y } = view;
      reveal(n);
      if ((x !== view.x || y !== view.y) && ![...lent.values()].some(l => tree.querySelector(l.what)?.contains(spot(n)))) lent.clear(); // the view is now that of this name
      keepPlace();
    });
  }
  function drop() {
    typed();
    on = null;
    drawCard();
    paintRows();
    glide(() => {
      drawTree();
      keepPlace();
    });
  }
  function drawCard() {
    if (!on) {
      card.hidden = true;
      return;
    }
    const x = by[on],
      n = on,
      line = (k, ...v) => el("p", {}, el("span", { className: "soft", textContent: k + T.colon }), ...v);
    card.hidden = false;
    card.className = "card s-" + state(n);
    field = el("textarea", { placeholder: T.comment, value: now[n].comment });
    field.setAttribute("aria-label", `${T.comment}, ${x.name}`);
    field.addEventListener("input", () => {
      clearTimeout(wait);
      wait = setTimeout(typed, 700);
    });
    field.addEventListener("blur", typed);
    card.replaceChildren(
      el(
        "div",
        { className: "top" },
        el("h2", { className: "name", textContent: x.name }),
        el("span", { className: "soft state", textContent: label(n) }),
        acts(n),
        el("button", { type: "button", className: "shut", textContent: "×", "aria-label": T.shut, on: drop }),
      ),
      el(
        "div",
        { className: "cols" },
        el(
          "div",
          {},
          x.reason ? line(T.why, ...linked(x.reason)) : null,
          el("p", { textContent: x.surface }),
          x.acronym ? line(T.acronym, x.acronym) : null,
          line(
            T.second,
            x.second,
            x.source
              ? el("span", {}, " (", el("a", { href: x.source, target: "_blank", rel: "noopener", textContent: T.source }), ")")
              : el("i", { className: "soft", textContent: ` (${T.unverified})` }),
          ),
          line(T.weak, x.weak),
          by[x.from]
            ? line(T.born, el("button", { type: "button", className: "link", textContent: by[x.from].name, on: () => pick(x.from) }))
            : x.origin
              ? line(T.born, x.origin)
              : null,
        ),
        el(
          "div",
          {},
          field,
          ...x.places.map(([s, where]) =>
            el(
              "p",
              { className: s },
              T.found[s] + T.colon,
              ...where.map(w => (typeof w === "string" ? [w, "https://" + w] : w)).flatMap(([name, url], i) => [
                i ? ", " : "",
                url ? el("a", { href: url, target: "_blank", rel: "noopener", textContent: name }) : name,
              ]),
            ),
          ),
          x.elsewhere ? line(T.elsewhere, ...linked(x.elsewhere)) : null,
          x.near ? line(T.near, x.near) : null,
          x.searched ? null : el("p", { className: "soft", textContent: T.unsearched }),
        ),
      ),
    );
  }
  function typed() {
    clearTimeout(wait);
    if (field && on && field.value !== now[on].comment) say(on, { comment: field.value });
  }

  // ---- the tree, in two shapes that follow the same rules. Pruned, set from the top: room is earned; a name that is liked has a card,
  // one that only led to a name still in the running is outlined, a name to judge holds in one word, the others become a count
  // that opens. Full, each name facing the middle of what it gave: a card for each name still in the running, or that led to one; the others are counted there too.
  //
  // When it changes: a name keeps the place it had when the tree was arranged, and only takes the colour of its opinion. A family
  // is arranged again once its last name to judge is judged and let go; the whole tree, once no name is left to judge, when new
  // names come, or on demand. A name taken back into the running has its place at once.
  const kin = table();
  N.forEach(x => (kin[x.from] ||= []).push(x.id));
  let pruned = true,
    level = null, // how tight the pruned tree is, 0 to 2: found when the tree is arranged, then kept with the rest
    closed = new Set(), // branches closed by the page: nothing alive in them, or no room
    carded = new Set(); // names that had a card then, or were liked since: they keep it while in the running
  const stood = table(), // the state each name was placed by
    noted = table(), // the comment each name was drawn with: one written since then takes no more room, which would push the others
    rank = table(); // among its brothers: what its branch holds best comes first
  const loosen = () => (level = null);
  const liked = n => ["adopt", "yes", "maybe"].includes(state(n));
  const runs = s => ["adopt", "yes", "maybe", "new"].includes(s),
    alive = n => runs(stood[n]);
  const above = n => {
    const L = [];
    for (let k = by[n]?.from; by[k] && !L.includes(k); k = by[k].from) L.push(k);
    return L;
  };
  const below = n => (kin[n] || []).flatMap(k => [k, ...below(k)]);
  const shut = new Map(), // branches opened or closed by hand, and the latest wave they held then
    waveOf = n => Math.max(0, ...below(n).map(k => by[k].wave)),
    isShut = n => !!kin[n] && (shut.get(n)?.[0] ?? closed.has(n));
  const best = n => Math.min(...[n, ...below(n)].map(k => ({ adopt: 0, yes: 1, maybe: 2, new: 3 })[stood[k]] ?? 9)),
    dead = n => !below(n).some(alive);
  const remark = n => now[n].comment || (by[n].was && state(n) === "out" ? `${T["s_" + by[n].was]}, ${T.but} ${by[n].label}` : "");
  function arrange(L) {
    for (const n of L) {
      stood[n] = state(n);
      noted[n] = remark(n);
    }
    for (const n of L) {
      rank[n] = 2 * best(n) + !["adopt", "yes", "maybe"].includes(stood[n]);
      for (const k of [n, ...above(n)]) if (!pruned && kin[k] && dead(k)) closed.add(k);
    }
  }
  function settled() {
    // what the opinions given since then change in the tree
    const waits = n => state(n) === "new" || (n === on && stood[n] !== state(n));
    if (N.some(x => stood[x.id] === "new") && !N.some(x => waits(x.id))) return loosen();
    for (const L of Object.values(kin)) {
      const news = L.filter(n => stood[n] !== state(n));
      if (!news.length) continue;
      if (!L.some(waits)) arrange(L);
      else for (const n of news) if (!alive(n) || (stood[n] === "maybe" && !carded.has(n) && runs(state(n)))) stood[n] = state(n); // it was in a count
      for (const n of news) if (runs(state(n))) above(n).forEach(k => closed.delete(k));
    }
  }
  const sign = n => [...tree.querySelectorAll("[data-has]")].find(e => e.dataset.has.split(" ").includes(n)); // of what is folded
  const spot = n => tree.querySelector(`[data-n="${n}"]`) || sign(n);
  function trace(n) {
    // the way from the request to this name, in the tree; its line in the list
    const way = new Set();
    for (let k = n; by[k] && !way.has(k); k = by[k].from) way.add(k);
    tree.querySelectorAll("path").forEach(p =>
      p.classList.toggle(
        "way",
        (p.dataset.to || "").split(" ").some(k => way.has(k)),
      ),
    );
    const there = n && spot(n);
    tree.querySelectorAll(".node,.chip,.sum").forEach(e => e.classList.toggle("near", e === there));
    list.querySelectorAll(".row").forEach(r => r.classList.toggle("near", r.dataset.n === n));
  }
  function over(e, n) {
    e.addEventListener("mouseenter", () => trace(n));
    e.addEventListener("mouseleave", () => trace(on));
    return e;
  }
  function node(n) {
    const pass = pruned && !runs(state(n)) && !alive(n); // only outlined: the way to its children
    const b = el(
      "button",
      { type: "button", className: `node s-${state(n)}${pass ? " pass" : ""}${n === on ? " on" : ""}`, on: () => pick(n) },
      el("span", { className: "name", textContent: by[n].name }),
      noted[n] && remark(n) !== noted[n] ? el("i", { className: "was", textContent: noted[n] }) : null, // unseen, it keeps the width
      noted[n] ? el("i", { textContent: remark(n) || "\u00a0" }) : null,
    );
    b.dataset.n = n;
    const hold = el("div", { className: "hold" + (kin[n] ? " kin" : "") }, over(b, n), n === on ? acts(n) : null); // the selected name is judged right here too
    if (kin[n]) {
      const folded = isShut(n),
        L = below(n);
      const twig = el("button", {
        type: "button",
        className: `twig s-${state(n)}`,
        textContent: folded ? "+" + L.length : "−",
        "aria-expanded": String(!folded),
        "aria-label": `${folded ? T.unfold : T.fold}, ${by[n].name}`,
        on: () => {
          shut.set(n, [!folded, waveOf(n)]);
          keepView();
          redraw(n, n, folded && `.br:has(> .hold > [data-n="${n}"]) > .kids`);
          keepPlace();
        },
      });
      if (folded) twig.dataset.has = L.join(" ");
      hold.append(twig);
    }
    return hold;
  }
  const still = () => tree.getAnimations({ subtree: true }).forEach(a => a.finish()); // a place is read once names have arrived
  function glide(work) {
    // names slide to their new place instead of jumping
    const places = () => new Map([...tree.querySelectorAll("[data-n]")].map(e => [e.dataset.n, [e, e.getBoundingClientRect()]]));
    const was = places();
    still();
    work();
    if (!was.size || matchMedia("(prefers-reduced-motion:reduce)").matches) return;
    let slid = false;
    for (const [n, [e, r]] of places()) {
      const o = was.get(n)?.[1],
        x = o && (o.left - r.left) / view.k,
        y = o && (o.top - r.top) / view.k;
      if (o && Math.abs(x) + Math.abs(y) > 1) {
        slid = true;
        e.animate([{ transform: `translate(${x}px,${y}px)` }, { transform: "none" }], { duration: 340, easing: "cubic-bezier(.3,.7,.2,1)" });
      }
    }
    if (slid) tree.querySelector("svg").animate([{ opacity: 0 }, { opacity: 0, offset: 0.5 }, { opacity: 1 }], { duration: 440 });
  }
  const lent = new Map(); // what was opened, in order, and the view it was opened from: given back when it closes, unless the reader has moved the tree since
  const down = () => tree.querySelector(".s-root").getBoundingClientRect().top - tree.getBoundingClientRect().top;
  const redraw = (id, key, what) =>
    glide(() => {
      if (what) lent.set(id, { what, x: view.x, y: view.y, down: down(), moved });
      drawTree(key);
      if (what) return bring(key, what);
      const loan = lent.get(id);
      if (!loan) return;
      const L = [...lent];
      let next = null;
      for (const [k, l] of L.slice(L.findIndex(([k]) => k === id) + 1)) {
        if (tree.querySelector(l.what)) next ||= [k, l];
        else lent.delete(k); // hidden since, with the branch that held it
      }
      lent.delete(id);
      if (next) lent.set(next[0], { ...loan, what: next[1].what }); // opened later and still open: it is the one to give that view back
      else {
        const slid = down() - loan.down; // what was folded or judged meanwhile may have moved the request
        view.x = loan.x;
        view.y = loan.y - (Math.abs(slid) > 0.5 ? slid : 0);
        moved = loan.moved;
        place();
      }
      regain();
    });
  const bring = (key, what) => {
    // what has just been opened is brought into the frame, without pushing out what it was opened from
    const e = tree.querySelector(what);
    if (!e) return;
    const kids = e.matches(".kids"),
      a = (kids ? e : e.firstChild).getBoundingClientRect(), // the box, not its row, as wide as the widest branch
      b = box.getBoundingClientRect(),
      from = a.top - (kids || !pruned ? 0 : 30) - b.top - 8; // in the pruned tree, its count is written just above
    let up = from < 0 ? (pruned ? 0 : from) : Math.max(0, Math.min(a.bottom + 52 - b.bottom, from));
    const o = kids && spot(key).getBoundingClientRect();
    if (o && o.top >= b.top && o.bottom <= b.bottom) up = Math.max(Math.min(0, o.bottom + 52 - b.bottom), Math.min(up, Math.max(0, o.top - b.top - 8)));
    const near = a.left - b.left - 8,
      left = kids || pruned ? 0 : near < 0 ? near : Math.max(0, Math.min(a.right + 8 - b.right, near));
    if (!up && !left) return;
    view.x -= left;
    view.y -= up;
    moved = "opened"; // kept until new names come, unlike a view set by hand
    place();
  };
  const flip = (id, key) => () => {
    open.has(id) ? open.delete(id) : open.add(id);
    redraw(id, key, open.has(id) && `[data-of="${id}"]`);
    keepPlace();
  };
  const many = (s, L) => `${L.length} ${T["g_" + s].replace("(s)", L.length > 1 ? "s" : "")}`;
  function chip(n, key) {
    // a name in one word; in an opened count, one that comes from deeper says through which
    const far = key != null && by[by[n].from] && by[n].from !== key ? el("small", { textContent: ` ${T.via} ${by[by[n].from].name}` }) : null;
    const b = el("button", { type: "button", className: `chip s-${state(n)}${n === on ? " on" : ""}`, on: () => pick(n) }, by[n].name, far);
    b.dataset.n = n;
    return over(b, n);
  }
  const spread = () => {
    // a bunch takes the room left to the edge of the frame; its own width moves nothing before it
    const o = tree.getBoundingClientRect().left,
      L = [...tree.querySelectorAll(".bunch:not(.pack)")].map(e => [e, (e.getBoundingClientRect().left - o) / view.k]);
    for (const [e, x] of L) e.style.maxWidth = Math.max(210, Math.min(460, (box.clientWidth - 16) / least() - x)) + "px";
  };
  function branch(head, key) {
    const bunch = L => el("div", { className: "br" }, el("div", { className: "bunch " + [...L[0].classList].find(c => c.startsWith("s-")) }, ...L));
    if (key && isShut(key)) // the name in hand is written even so
      return el("div", { className: "br" }, head, below(key).includes(on) ? el("div", { className: "kids" }, bunch([chip(on, key)])) : null);
    const cards = [],
      chips = { maybe: [], new: [] },
      cold = { maybe: [], old: [], no: [], out: [], rest: [] },
      rows = [];
    for (const n of kin[key] || []) {
      const s = stood[n];
      if (s === "adopt" || s === "yes" || !dead(n) || (runs(s) && !pruned) || (s === "maybe" && (carded.has(n) || !level || (level === 1 && noted[n])))) cards.push(n);
      else {
        (s === "new" || (s === "maybe" && level === 1) ? chips : cold)[s].push(n);
        for (const k of below(n)) cold[stood[k]].push(k);
      }
    }
    cards.sort((a, b) => rank[a] - rank[b] || below(b).length - below(a).length);
    if (chips.maybe.length) rows.push(bunch(chips.maybe.map(n => chip(n))));
    const opened = [],
      sums = Object.entries(cold)
        .filter(([, L]) => L.length)
        .flatMap(([s, L]) => {
          const id = key + "/" + s,
            out = open.has(id);
          if (out && pruned) opened.push([id, L.map(n => chip(n, key))]);
          const b = el("button", { type: "button", className: `sum s-${s}`, textContent: pruned ? many(s, L) : out ? "−" : "+ " + many(s, L), "aria-expanded": String(out), on: flip(id, key) });
          b.dataset.has = L.join(" ");
          b.dataset.k = id;
          if (!pruned) {
            // a box of its own, which holds the names once opened
            const r = bunch(out ? [...L.map(n => chip(n, key)), b] : L.includes(on) ? [b, chip(on, key)] : [b]);
            if (out) {
              b.setAttribute("aria-label", T.fold);
              r.firstChild.classList.add("pack");
              r.dataset.of = id;
            }
            rows.push(r);
            return [];
          }
          return !out && L.includes(on) ? [b, chip(on, key)] : [b]; // beside its count: no row comes or goes
        });
    if (chips.new.length || sums.length) rows.push(bunch([...chips.new.map(n => chip(n)), ...sums]));
    for (const [id, L] of opened) {
      rows.push(bunch(L));
      rows.at(-1).dataset.of = id;
    }
    const kids = [...cards.map(n => branch(node(n), n)), ...rows];
    return el("div", { className: "br" }, head, kids.length ? el("div", { className: "kids" }, ...kids) : null);
  }
  const box = tree.parentElement,
    view = { x: 8, y: 8, k: 1 };
  let moved = false,
    sight = null; // where the tree was before the page was loaded again
  const place = () => {
    // never out of sight
    if (!box.offsetWidth) return;
    const w = tree.offsetWidth * view.k,
      h = tree.offsetHeight * view.k,
      some = 70;
    view.x = Math.min(box.clientWidth - some, Math.max(some - w, view.x));
    view.y = Math.min(box.clientHeight - some, Math.max(some - h, view.y));
    put();
  };
  const put = () => (tree.style.transform = `translate(${view.x}px,${view.y}px) scale(${view.k})`);
  const slim = () => box.clientWidth < 560,
    least = () => (pruned ? 0.88 : 0.85); // smaller, names are no longer read
  function fit(whole) {
    // at first, readable before complete; the button shows it all
    if (!box.offsetWidth) return;
    const w = tree.offsetWidth,
      h = tree.offsetHeight,
      W = box.clientWidth - 16,
      H = box.clientHeight - 16;
    const all = Math.min(1, W / w, H / h),
      deep = down() / view.k;
    moved = false;
    lent.clear();
    if (sight && !whole && sight.w === box.clientWidth) {
      Object.assign(view, { x: sight.x, y: sight.y, k: sight.k });
      moved = sight.moved;
      if (sight.names === N.length) for (const [id, loan] of ids(sight.lent)) if (loan.what && tree.querySelector(loan.what)) lent.set(id, { ...loan });
      return place();
    }
    view.k = whole ? Math.max(0.35, all) : slim() ? 1 : Math.max(least(), all);
    view.x = 8;
    view.y = pruned || slim() || h * view.k <= H || deep * view.k < H * 0.9 ? 8 : H / 2 - deep * view.k; // the request in sight
    place();
  }
  function zoom(times, cx = box.clientWidth / 2, cy = box.clientHeight / 2) {
    const k = Math.min(2, Math.max(0.35, view.k * times));
    view.x = cx - ((cx - view.x) * k) / view.k;
    view.y = cy - ((cy - view.y) * k) / view.k;
    view.k = k;
    moved = true;
    place();
    stray();
  }
  const rest = e => {
    // where it will stand once it has slid there; a sign of what is folded never slides
    const { left, right, top, bottom } = e.getBoundingClientRect(),
      m = new DOMMatrix(e.dataset.n ? getComputedStyle(e).transform : "none"),
      x = m.e * view.k,
      y = m.f * view.k;
    return { left: left - x, right: right - x, top: top - y, bottom: bottom - y };
  };
  const shown = n => {
    const e = spot(n),
      a = e && rest(e),
      b = box.getBoundingClientRect();
    return !!a && box.offsetWidth > 0 && a.left >= b.left && a.right <= b.right && a.top >= b.top && a.bottom <= b.bottom;
  };
  let away = false; // the reader has moved the tree, and the name in hand out of its frame: it is not brought back
  const stray = () => {
    // the reader has moved the tree
    lent.clear();
    away = !!on && !shown(on);
  };
  function reveal(n) {
    const e = spot(n);
    away = false;
    if (!e || !box.offsetWidth) return;
    const a = rest(e),
      b = box.getBoundingClientRect(),
      room = small.matches || e.matches(".chip") ? 12 : 90; // for the buttons of its opinion
    if (a.left < b.left + 8) view.x += b.left + 8 - a.left;
    else if (a.right + room > b.right) view.x -= Math.min(a.right + room - b.right, a.left - b.left - 8);
    if (a.top < b.top + 8) view.y += b.top + 30 - a.top;
    else if (a.bottom + 48 > b.bottom) view.y -= a.bottom + 52 - b.bottom; // above the buttons of the tree
    place();
  }
  const regain = () => on && !away && !shown(on) && reveal(on); // whatever has pushed it out: new names, another card, a late place
  function redrawEdges() {
    const svg = tree.querySelector("svg"),
      thinned = tree.classList.contains("slim");
    const o = tree.getBoundingClientRect(),
      at = e => {
        const r = (e.matches(".bunch:not(.pack)") ? e.firstChild : e).getBoundingClientRect(),
          k = view.k;
        return { l: (r.left - o.left) / k, r: (r.right - o.left) / k, b: (r.bottom - o.top) / k, m: (r.top - o.top + (pruned ? Math.min(12 * k, r.height / 2) : r.height / 2)) / k };
      };
    const won = tree.querySelector(".node.s-adopt"),
      thin = [],
      thick = [];
    for (const kid of tree.querySelectorAll(".kids>.br")) {
      const face = e => (e.firstChild.classList.contains("hold") ? e.firstChild.firstChild : e.firstChild);
      const to = face(kid),
        a = at(face(kid.parentElement.parentElement)),
        b = at(to),
        x = (a.r + b.l) / 2,
        big = won ? kid.querySelector(".node.s-adopt") : kid.children[1] || to.matches(".s-yes,.s-maybe");
      const p = document.createElementNS(svg.namespaceURI, "path");
      p.setAttribute(
        "d",
        thinned
          ? `M${a.l + 11} ${a.b}V${b.m - 6}Q${a.l + 11} ${b.m} ${a.l + 17} ${b.m}H${b.l}`
          : `M${a.r} ${a.m}C${x} ${a.m} ${x} ${b.m} ${b.l} ${b.m}`,
      );
      p.setAttribute(
        "class",
        [...to.classList].find(c => c.startsWith("s-")) + (big ? (to.matches(".s-yes,.s-adopt") ? " main strong" : " main") : ""),
      );
      p.dataset.to = to.dataset.n || to.dataset.has || [...to.querySelectorAll("[data-n],[data-has]")].map(e => e.dataset.n || e.dataset.has).join(" ");
      (big ? thick : thin).push(p);
    }
    svg.replaceChildren(...thin, ...thick);
  }
  function drawTree(hold = on) {
    // the name in hand stays where it is on the screen, whatever opens or closes around it
    if (!box.offsetWidth) return;
    still();
    const held = () => {
        const e = hold && spot(hold);
        return (e && e.matches(".chip") && !e.closest(".pack") && sign(hold)) || e || tree.querySelector(".s-root"); // written beside its count, which is what stays
      },
      was = held()?.getBoundingClientRect(),
      first = !was;
    const thinned = slim();
    tree.classList.toggle("slim", thinned);
    tree.classList.toggle("pruned", pruned);
    tree.style.width = thinned ? box.clientWidth - 16 + "px" : "";
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    const focused = tree.contains(document.activeElement) ? document.activeElement : null,
      name = focused && (focused.dataset.n || focused.closest(".hold")?.firstChild.dataset.n),
      id = focused?.dataset.k;
    const root = () => el("div", { className: "node s-root" }, el("span", { className: "name", textContent: project }));
    const build = () => {
      tree.replaceChildren(svg, branch(root(), ""));
      if (!thinned) spread();
    };
    if (level !== null) {
      settled();
      if (level === null) moved = false; // the wave is over: seen whole again
    }
    const anew = level === null,
      tall = tree.offsetHeight;
    if (level === null) {
      lent.clear();
      const fits = () => tree.offsetHeight * least() <= box.clientHeight - 16;
      level = 0;
      closed.clear();
      carded.clear();
      arrange(N.map(x => x.id));
      build();
      while (pruned && level < 2 && !fits()) {
        level++;
        build();
      }
      // then branches close until it holds: those which only have maybes, the ones asleep for longest first
      const idle = N.map(x => x.id).filter(n => kin[n] && !dead(n) && !below(n).some(k => ["adopt", "yes", "new"].includes(stood[k])));
      for (const n of idle.sort((a, b) => waveOf(a) - waveOf(b) || below(b).length - below(a).length)) {
        if (fits()) break;
        closed.add(n);
        build();
      }
      carded = new Set([...tree.querySelectorAll(".hold > .node")].map(e => e.dataset.n));
    } else build();
    if (id) [...tree.querySelectorAll("[data-k]")].find(e => e.dataset.k === id)?.focus({ preventScroll: true });
    if (name) {
      const there = spot(name);
      ((focused.matches(".twig") && there?.parentElement.querySelector(".twig")) || there)?.focus({ preventScroll: true });
    }
    redrawEdges();
    trace(on);
    if (first || (anew && !moved && hold == null)) return fit();
    const is = held().getBoundingClientRect();
    view.x += was.left - is.left;
    view.y += was.top - is.top;
    if (!moved) {
      // what fits whole stays whole
      const spare = box.clientHeight - 8 - tree.offsetHeight * view.k;
      if (spare >= 0) view.y = Math.min(spare, Math.max(8, view.y));
      if (!on && tree.offsetWidth * view.k <= box.clientWidth - 8) view.x = 8; // else its buttons would leave the frame
    } else if ((hold == null || hold !== on) && tree.offsetHeight < tall) view.y = Math.max(view.y, Math.min(8, box.clientHeight - 60 - tree.offsetHeight * view.k)); // no blank under a tree that has shrunk
    place();
  }

  // moved by hand: drag, wheel or two fingers; pinch, ctrl + wheel or the buttons to zoom
  const fingers = new Map();
  let from = null,
    dragged = false;
  box.addEventListener("pointerdown", e => {
    if (e.target.closest(".tools")) return;
    fingers.set(e.pointerId, e);
    from = { x: e.clientX - view.x, y: e.clientY - view.y, px: e.clientX, py: e.clientY };
    dragged = false;
  });
  box.addEventListener("pointermove", e => {
    if (!fingers.has(e.pointerId)) return;
    const other = [...fingers.values()].find(f => f.pointerId !== e.pointerId),
      old = fingers.get(e.pointerId),
      o = box.getBoundingClientRect();
    if (other) {
      const gap = f => Math.hypot(f.clientX - other.clientX, f.clientY - other.clientY);
      dragged = true;
      zoom(gap(e) / Math.max(1, gap(old)), (e.clientX + other.clientX) / 2 - o.left, (e.clientY + other.clientY) / 2 - o.top);
    } else if (dragged || Math.hypot(e.clientX - from.px, e.clientY - from.py) > 4) {
      if (!dragged) box.setPointerCapture(e.pointerId);
      dragged = moved = true;
      view.x = e.clientX - from.x;
      view.y = e.clientY - from.y;
      place();
      stray();
    }
    fingers.set(e.pointerId, e);
  });
  const lift = e => {
    fingers.delete(e.pointerId);
    const f = [...fingers.values()][0];
    if (f) from = { x: f.clientX - view.x, y: f.clientY - view.y, px: f.clientX, py: f.clientY };
  };
  box.addEventListener("pointerup", lift);
  box.addEventListener("pointercancel", lift);
  box.addEventListener(
    "click",
    e => {
      if (dragged) {
        dragged = false;
        e.stopPropagation();
        e.preventDefault();
      } else if (on && !e.target.closest("button")) drop(); // a click beside lets go
    },
    true,
  );
  box.addEventListener(
    "wheel",
    e => {
      e.preventDefault();
      const o = box.getBoundingClientRect();
      if (e.ctrlKey || e.metaKey) zoom(Math.exp(-e.deltaY * 0.01), e.clientX - o.left, e.clientY - o.top);
      else {
        view.x -= e.deltaX;
        view.y -= e.deltaY;
        moved = true;
        place();
        stray();
      }
    },
    { passive: false },
  );
  // both shapes stay: what is still in the running, or that with a card for each
  const shapes = el(
    "div",
    { className: "shapes", role: "group", "aria-label": T.tree },
    ...[true, false].map(p =>
      el("button", {
        type: "button",
        textContent: p ? T.pruned : T.full,
        on: () => {
          if (pruned === p) return;
          pruned = p;
          loosen();
          moved = false;
          shaped();
          drawTree(null);
          fit();
          if (on) reveal(on);
          keepPlace();
        },
      }),
    ),
  );
  const shaped = () => [...shapes.children].forEach((b, i) => b.setAttribute("aria-pressed", String(pruned === !i)));
  shaped();
  box.append(
    el(
      "div",
      { className: "tools" },
      shapes,
      ...[
        ["−", T.smaller, () => zoom(1 / 1.2)],
        ["+", T.larger, () => zoom(1.2)],
        [
          "⤢",
          T.whole,
          () => {
            open.clear();
            for (const [n, [s]] of shut) if (!s) shut.delete(n);
            keepView();
            loosen();
            drawTree(null);
            fit(true);
            moved = true;
            stray();
          },
        ],
      ].map(([t, l, f]) => el("button", { type: "button", textContent: t, "aria-label": l, on: f })),
    ),
  );
  addEventListener("keydown", e => {
    if (e.key !== "Escape" || $("dialog").open) return;
    const menu = $("header details[open]");
    if (menu) {
      menu.open = false;
      menu.firstElementChild.focus();
    } else if (on) drop();
  });

  // the width of the list, set by hand, and the closed branches, kept in this browser
  const split = $(".split"),
    seen = "naming-view:" + project;
  let left = 0;
  const keepView = () => {
    try {
      localStorage.setItem(seen, JSON.stringify({ left, shut: [...shut].map(([n, [s, wave]]) => [n, s, wave]) }));
    } catch {}
  };
  const widen = x => {
    left = x ? Math.round(Math.min(main.clientWidth - 340, Math.max(300, x))) : 0;
    main.style.setProperty("--left", left ? left + "px" : "");
    split.setAttribute("aria-valuenow", Math.round((100 * list.offsetWidth) / main.clientWidth));
  };
  split.setAttribute("aria-label", T.split);
  split.addEventListener("pointerdown", e => {
    split.setPointerCapture(e.pointerId);
    e.preventDefault();
  });
  split.addEventListener("pointermove", e => {
    if (split.hasPointerCapture(e.pointerId)) widen(e.clientX - main.getBoundingClientRect().left - 18);
  });
  split.addEventListener("pointerup", keepView);
  split.addEventListener("dblclick", () => {
    widen(0);
    keepView();
  });
  split.addEventListener("keydown", e => {
    const d = { ArrowLeft: -24, ArrowRight: 24 }[e.key];
    if (d) {
      widen(list.offsetWidth + d);
      keepView();
    }
  });
  try {
    const v = JSON.parse(localStorage.getItem(seen)) || {};
    widen(+v.left || 0);
    for (const [n, s, wave] of v.shut || []) if (by[n] && waveOf(n) <= (wave ?? 1 / 0)) shut.set(n, [!!s, wave]); // new names open what was closed by hand
  } catch {}

  // ---- light, dark or the system's, kept in this browser
  const MODES = {
    auto: "M8 2a6 6 0 1 0 0 12zM8 2a6 6 0 0 1 0 12",
    light: "M8 5a3 3 0 1 0 0 6 3 3 0 0 0 0-6M8 1v1.5M8 13.5V15M1 8h1.5M13.5 8H15M3 3l1 1M12 12l1 1M3 13l1-1M12 4l1-1",
    dark: "M13.5 9.5A6 6 0 0 1 6.5 2.5a6 6 0 1 0 7 7z",
  };
  let mode = "auto";
  try {
    mode = localStorage.getItem("theme") || "auto";
  } catch {}
  function dress(m) {
    mode = m in MODES ? m : "auto";
    document.documentElement.dataset.mode = mode;
    const b = $(".theme"),
      s = icon("yes");
    s.firstChild.setAttribute("d", MODES[mode]);
    s.classList.toggle("half", mode === "auto");
    b.replaceChildren(s);
    b.setAttribute("aria-label", T.theme + T.colon + T[mode]);
  }
  $(".theme").addEventListener("click", () => {
    dress({ auto: "light", light: "dark", dark: "auto" }[mode]);
    try {
      localStorage.setItem("theme", mode);
    } catch {}
  });
  dress(mode);

  // ---- opinions: kept, sent, received
  const small = matchMedia("(max-width:640px)");
  function tell() {
    const k = changed().length;
    told.hidden = !k && !small.matches; // on a small screen its room is kept, or the card would jump at the first opinion
    told.firstElementChild.textContent = (k > 1 ? T.many.replace("{n}", k) : k ? T.single : T.nothing) + (k && store && !dirty.size ? " " + T.bysave : "");
    told.lastElementChild.hidden = !local || !k;
  }
  function refresh() {
    drawTabs();
    paintRows();
    tell();
    glide(() => {
      drawTree();
      regain();
    });
    if (!on) return;
    card.className = "card s-" + state(on);
    card.querySelector(".state").textContent = label(on);
    press(card.querySelector(".acts"), on);
    if (field !== document.activeElement && field.value !== now[on].comment) field.value = now[on].comment;
  }
  function take(n, o) {
    // an opinion kept elsewhere; the latest one wins, the campaign's included. True when it changes something
    if (!by[n] || !o || typeof o !== "object" || !(+o.at > now[n].at)) return false;
    const v = o.verdict === "option" ? "maybe" : o.verdict; // the word of an earlier page
    now[n] = {
      verdict: ["adopt", "yes", "maybe", "no", "accept"].includes(v) ? v : "",
      comment: String(o.comment || ""),
      at: +o.at,
    };
    return true;
  }
  const keep = () => {
    try {
      localStorage.setItem(shelf, JSON.stringify(now));
    } catch {}
  };
  const kept = () => {
    // names whose opinion in this browser is the latest
    try {
      return Object.entries(JSON.parse(localStorage.getItem(shelf)) || {})
        .filter(([n, o]) => take(n, o))
        .map(([n]) => n);
    } catch {
      return [];
    }
  };
  async function pump(n) {
    // one write at a time for each name
    if (busy.has(n)) return;
    busy.add(n);
    while (store && dirty.delete(n)) {
      try {
        await store.doc(n).set({ name: by[n].name, ...now[n] });
      } catch {
        dirty.add(n);
        alone();
        break;
      }
    }
    busy.delete(n);
    tell();
  }
  function alone() {
    // no database, or it fails: this browser keeps, and the page offers a text to copy
    local = true;
    tell();
  }
  function say(n, change) {
    now[n] = { ...now[n], ...change, at: Math.max(Date.now(), now[n].at + 1) };
    if (change.verdict && liked(n)) carded.add(n);
    dirty.add(n);
    keep();
    refresh();
    if (store) pump(n);
  }
  told.lastElementChild.addEventListener("click", async e => {
    const text = changed()
      .map(n => [T["s_" + (now[n].verdict || "none")], by[n].name, now[n].comment.replace(/[\n|]+/g, " ")].join(" | "))
      .join("\n");
    try {
      await navigator.clipboard.writeText(text);
      e.target.textContent = T.copied;
    } catch {
      const d = $("dialog");
      d.firstElementChild.value = text;
      d.showModal();
      d.firstElementChild.select();
    }
  });
  $("dialog").addEventListener("click", e => {
    if (e.target === e.currentTarget) e.target.close();
  });
  addEventListener("click", e => {
    document.querySelectorAll("header details").forEach(d => {
      if (d.open && !d.contains(e.target)) d.open = false;
    });
  });

  // ---- a page published again is loaded again under the reader: the tab, the card and the place are found as they were left
  const placed = "naming-place:" + project;
  let width = 0, // of the room of the tree, once known
    lettered = !document.fonts; // the place of the tree is set again until both its room and its letters are there
  let mark = null; // [name, its height in the list]: the one in hand when it shows, else the first one when the list has moved
  function keepPlace() {
    if (!ready) return null;
    const rows = [...list.querySelectorAll(".row")];
    if (list.offsetParent) {
      const { top, bottom } = list.getBoundingClientRect(),
        shows = r => r.getBoundingClientRect().bottom > top + 1 && r.getBoundingClientRect().top < bottom;
      const r = rows.find(r => r.dataset.n === on && shows(r)) || (list.scrollTop ? rows.find(shows) : null);
      mark = r ? [r.dataset.n, r.getBoundingClientRect().top - top] : null;
    }
    const place = {
      tab,
      on,
      mark,
      rows: rows.map(r => r.dataset.n),
      woods: main.classList.contains("woods"),
      card: card.scrollTop,
      open: [...open],
      pruned,
      known: N.filter(x => !fresh.has(x.id) && (now[x.id].verdict || !["out", "rest"].includes(x.idle))).map(x => x.id),
      sight: width ? { ...view, w: width, moved, lent: [...lent], away, level, closed: [...closed], carded: [...carded], noted, seats: N.map(x => [x.id, stood[x.id], rank[x.id]]), names: N.length } : sight, // its last width: it may be hidden by the list
    };
    for (const where of ["sessionStorage", "localStorage"])
      try {
        window[where].setItem(placed, JSON.stringify(place));
      } catch {}
    return place;
  }
  function lastPlace() {
    // [place, whether it is this very tab, loaded again]; another day, the names already judged are not shown again as to judge
    for (const where of ["sessionStorage", "localStorage"])
      try {
        const p = JSON.parse(window[where].getItem(placed));
        if (p && typeof p === "object") return [p, where === "sessionStorage"];
      } catch {}
    return [{}, false];
  }
  const latest = kept(),
    ids = v => (Array.isArray(v) ? v : []);
  const some = k => N.some(x => group(x.id) === k),
    first = ["adopt", "judge", "yes", "maybe"].find(some) || "judge";
  function settle(was, again) {
    for (const id of ids(was.open)) open.add(String(id));
    show(T["h_" + was.tab] && (again || some(was.tab)) ? was.tab : first, again ? ids(was.rows) : []);
    if (by[was.on]) on = was.on;
    else if (!again && !small.matches) on = list.querySelector(".row")?.dataset.n || null;
    else on = null;
    pruned = was.pruned !== false;
    shaped();
    loosen();
    if (again && was.sight?.k > 0) {
      const same = was.sight.names === N.length; // new names call for a new view, unless this one was set by hand
      if (same || was.sight.moved === true) sight = was.sight;
      if (same && was.sight.level != null && was.sight.seats) {
        level = was.sight.level;
        closed = new Set(ids(was.sight.closed));
        carded = new Set(ids(was.sight.carded));
        for (const x of N) {
          [stood[x.id], rank[x.id]] = [state(x.id), 9];
          noted[x.id] = String((was.sight.noted ? was.sight.noted[x.id] : remark(x.id)) || "");
        }
        for (const [n, s, r] of ids(was.sight.seats)) if (by[n]) [stood[n], rank[n]] = [s, r];
      }
      away = !!sight?.away;
    }
    drawCard();
    paintRows();
    tell();
    const [name, height] = ids(was.mark),
      there = by[name] && row(name);
    if (there) list.scrollTop += there.getBoundingClientRect().top - list.getBoundingClientRect().top - (+height || 0);
    else if (on && row(on)) row(on).scrollIntoView({ block: "nearest" });
    card.scrollTop = +was.card || 0;
    if (again && was.woods) {
      main.classList.add("woods");
    }
    fresh.clear();
    if (Array.isArray(was.known)) {
      const known = new Set(was.known);
      for (const x of N) if (group(x.id) === "judge" && !known.has(x.id)) fresh.add(x.id);
    }
    drawTabs(); // which forgets those that show
    drawTree();
    if (sight) fit();
    regain();
    if (width && lettered) sight = null; // handed over late: nothing else will come
    calm = Date.now() + 350;
  }
  const [was, again] = lastPlace();
  settle(was, again);
  ready = true;
  let soon = 0;
  for (const e of [list, card])
    e.addEventListener("scroll", () => {
      clearTimeout(soon);
      soon = setTimeout(() => {
        if (look()) tellAbove();
        keepPlace();
      }, 150);
    });
  const leaving = () => {
    typed();
    return keepPlace();
  };
  addEventListener("pagehide", leaving);
  document.addEventListener("visibilitychange", () => document.hidden && leaving());
  try {
    // where the browser keeps nothing, the site itself hands the place and the opinions over to the new page
    const hot = window.claude?.hot;
    hot?.snapshot(() => {
      const place = leaving();
      return JSON.parse(JSON.stringify({ place, opinions: Object.fromEntries(changed().map(n => [n, now[n]])) }));
    });
    const back = d => {
      const news = Object.entries(d?.opinions || {}).filter(([n, o]) => take(n, o));
      for (const [n] of news) dirty.add(n);
      if (!again && d?.place) settle(d.place, true);
      if (!news.length) return;
      keep();
      refresh();
      if (store) dirty.forEach(pump);
    };
    if (hot?.ready) hot.ready(back);
    else back(hot?.data);
  } catch {}

  // ---- on a small screen, the bar leaves as one reads down and comes back as one reads up; what is to pass on goes to the foot
  const seat = () => {
    if (small.matches) main.after(told);
    else $("header .ask").before(told);
    tell();
  };
  small.addEventListener("change", seat);
  seat();
  let led = null, // what was being read when the bar left
    resized = 0; // until then, the list grows or shrinks by the bar
  function tuck(yes, by = null) {
    if (tucked === yes) return;
    if (yes) document.querySelectorAll("header details").forEach(d => (d.open = false)); // their panel would hang without its button
    document.body.classList.toggle("tucked", (tucked = yes));
    led = by;
    resized = Date.now() + 350;
  }
  for (const e of [list, card]) {
    let from = 0;
    e.addEventListener("scroll", () => {
      const y = e.scrollTop,
        far = e.scrollHeight - e.clientHeight;
      const down = y > from + 24 && y > 60 && far > 160,
        up = y < from - 24 || y < 4,
        top = e === led && y < 4; // back at the top at once: the bar alone never does that, and nothing scrolls afterwards to call it back
      if (small.matches && Date.now() >= calm && (Date.now() >= resized || top)) {
        if (down) tuck(true, e);
        else if (up) tuck(false);
        else if (tucked ? y < from : y > from) return; // a slow move adds up
      }
      from = y;
    });
  }
  $("header").addEventListener("focusin", () => tuck(false));
  let tall = innerHeight;
  new ResizeObserver(() => {
    // a new width calls for a new view, whatever was moved before; the card opening below does not
    const w = box.clientWidth,
      taller = tall !== innerHeight;
    tall = innerHeight;
    if (!w) return;
    const back = sight?.w === w;
    if (w !== width || (taller && !moved)) {
      width = w;
      if (!back) {
        loosen();
        away = false;
      }
      drawTree();
      fit();
    }
    regain();
    if (lettered) sight = null;
  }).observe(box);
  document.fonts?.ready.then(() => {
    if (!moved && !sight) loosen();
    drawTree();
    if (!moved || sight) fit();
    regain();
    lettered = true;
    if (width) sight = null;
  });

  /*EXPORTS*/
  if (latest.length) refresh();
  const late = setTimeout(alone, 8000);
  (async () => {
    let db = null;
    try {
      db = await window.claude?.use("db");
    } catch {}
    clearTimeout(late);
    if (!db) return alone();
    let first = true;
    store = db.collection("opinions");
    local = false;
    store.onSnapshot(
      s => {
        const news = s.docs.filter(d => take(d.id, d.data())).length;
        if (first) {
          // what this browser holds and the database does not know yet
          const known = Object.fromEntries(s.docs.map(d => [d.id, +d.data().at || 0]));
          first = false;
          N.filter(x => now[x.id].at > Math.max(x.at, known[x.id] || 0)).forEach(x => dirty.add(x.id));
          dirty.forEach(pump);
          tell();
          if (news && !again) loosen(); // opinions given elsewhere, before this page was opened
        }
        if (news) refresh();
      },
      () => {
        store = null;
        alone();
      },
    );
  })();
})();
