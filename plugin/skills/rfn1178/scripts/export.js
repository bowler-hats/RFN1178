// ---- exports, placed in board.js by board.py: the tree as a picture, the whole search as a PDF. Drawn here, with no library:
// each box and each word is read from the page where the browser has laid it out, then painted on a canvas.
let saver = null;
(async () => {
  try {
    saver = await window.claude?.use("downloads");
  } catch {}
})();
async function save(name, blob) {
  if (saver) {
    try {
      await saver.save({ filename: name, data: blob });
    } catch (e) {
      if (e?.code !== "declined") note(T.unsaved);
    }
    return;
  }
  const a = el("a", { href: URL.createObjectURL(blob), download: name });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
}
const file = ext => {
  const name = project
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .replace(/[^\p{L}\p{N}]+/gu, "-")
    .replace(/^-|-$/g, "");
  return (name.toLowerCase() || "names") + ext;
};
const clear = c => !c || c === "transparent" || /, 0\)$/.test(c);

function paint(g, root, ox, oy, words = [], links = []) {
  // root and what it holds, its corner at ox, oy
  const o = root.getBoundingClientRect(),
    dx = ox - o.left,
    dy = oy - o.top;
  const walk = e => {
    if (e.nodeType === 3) return write(e);
    if (e.nodeType !== 1 || e.matches('svg.icon,.acts,i.was,.twig[aria-expanded="true"],.pack .sum')) return;
    const s = getComputedStyle(e),
      r = e.getBoundingClientRect(),
      x = r.left + dx,
      y = r.top + dy;
    if (s.display === "none") return;
    if (e.matches(".tree>svg")) {
      for (const p of e.children) {
        const c = getComputedStyle(p);
        g.save();
        g.translate(x, y);
        g.strokeStyle = c.stroke;
        g.lineWidth = parseFloat(c.strokeWidth);
        g.globalAlpha = +c.opacity;
        g.stroke(new Path2D(p.getAttribute("d")));
        g.restore();
      }
      return;
    }
    const top = parseFloat(s.borderTopWidth),
      left = parseFloat(s.borderLeftWidth),
      under = parseFloat(s.borderBottomWidth),
      round = parseFloat(s.borderTopLeftRadius) || 0;
    if (!clear(s.backgroundColor) || top) {
      const box = new Path2D();
      box.roundRect(x, y, r.width, r.height, round);
      if (!clear(s.backgroundColor)) {
        g.fillStyle = s.backgroundColor;
        g.fill(box);
      }
      if (top) {
        g.save();
        g.strokeStyle = s.borderTopColor;
        g.lineWidth = top;
        if (s.borderTopStyle === "dashed") g.setLineDash([4, 3]);
        g.stroke(box);
        g.restore();
      }
      if (left > top) {
        g.save();
        g.clip(box);
        g.fillStyle = s.borderLeftColor;
        g.fillRect(x, y, left, r.height);
        g.restore();
      }
    } else {
      if (left) {
        g.fillStyle = s.borderLeftColor;
        g.fillRect(x, y, left, r.height);
      }
      if (under) {
        g.fillStyle = s.borderBottomColor;
        g.fillRect(x, y + r.height - under, r.width, under);
      }
    }
    if (e.href) for (const q of e.getClientRects()) links.push([e.href, q.left + dx, q.top + dy, q.width, q.height]);
    e.childNodes.forEach(walk);
  };
  const write = t => {
    const s = getComputedStyle(t.parentElement),
      range = document.createRange();
    g.font = `${s.fontStyle} ${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;
    g.fillStyle = s.color;
    g.textBaseline = "alphabetic";
    const m = g.measureText("Hg"),
      up = m.fontBoundingBoxAscent / (m.fontBoundingBoxAscent + m.fontBoundingBoxDescent);
    const put = (from, to) => {
      range.setStart(t, from);
      range.setEnd(t, to);
      const q = range.getClientRects();
      if (q.length > 1 && to - from > 1) {
        const L = [...t.data.slice(from, to)];
        let k = from;
        for (const c of L) {
          put(k, k + c.length);
          k += c.length;
        }
        return;
      }
      if (!q[0]?.width) return;
      const w = t.data.slice(from, to),
        x = q[0].left + dx,
        y = q[0].top + dy + q[0].height * up;
      g.fillText(w, x, y);
      words.push([w, x, y, parseFloat(s.fontSize), q[0].width]);
    };
    for (const w of t.data.matchAll(/\S+/g)) put(w.index, w.index + w[0].length);
  };
  walk(root);
}
const sheet = (w, h, k) => {
  const c = document.createElement("canvas");
  c.width = Math.round(w * k);
  c.height = Math.round(h * k);
  const g = c.getContext("2d");
  g.scale(k, k);
  g.fillStyle = "#fff";
  g.fillRect(0, 0, w, h);
  return [c, g];
};
const blob = (c, type, q) => new Promise(r => c.toBlob(r, type, q));

function drawn(work) {
  // in light colours, whatever the page wears, and without leaving a trace on the screen
  const root = document.documentElement,
    was = root.dataset.mode,
    sel = on,
    seen = { ...view },
    had = moved;
  root.dataset.mode = "light";
  on = null;
  tree.classList.add("print");
  const hid = !box.offsetWidth;
  if (hid) main.classList.add("woods");
  drawTree(null);
  view.k = 1;
  tree.style.transform = "none";
  redrawEdges();
  try {
    return work();
  } finally {
    tree.classList.remove("print");
    on = sel;
    if (hid) main.classList.remove("woods");
    root.dataset.mode = was;
    Object.assign(view, seen);
    place();
    drawTree();
    Object.assign(view, seen);
    moved = had;
    place();
  }
}
async function exportTree() {
  const c = drawn(() => {
    const ruler = document.createElement("canvas").getContext("2d"),
      font = (ruler.font = "600 20px Literata,Georgia,serif");
    const w = Math.max(tree.offsetWidth, ruler.measureText(document.title).width) + 48, // a pruned tree is often narrower than its title
      h = tree.offsetHeight + 84,
      k = Math.min(2, 15000 / w, 15000 / h, Math.sqrt(6e7 / (w * h))),
      [c, g] = sheet(w, h, k);
    g.fillStyle = "#0b2239";
    g.font = font;
    g.fillText(document.title, 24, 38);
    paint(g, tree, 24, 60);
    return c;
  });
  await save(file("-tree.png"), await blob(c, "image/png"));
}

function book() {
  // the search as it reads on paper: the request, then every name, the chosen ones first
  const p = (k, ...v) => el("p", {}, el("span", { className: "soft", textContent: k + T.colon }), ...v),
    out = [];
  out.push(el("h1", { textContent: document.title }), el("p", { className: "soft", textContent: $(".when").textContent }));
  const ask = document.querySelectorAll(".ask dt:not(.note)");
  out.push(
    el("h2", { textContent: $(".ask summary").firstChild.data }),
    ...[...ask].map(d => p(d.textContent, d.nextElementSibling.textContent)),
  );
  if (notes.length) out.push(el("h2", { textContent: T.notes }), ...notes.map(([t, day]) => p(day, t)));
  for (const k of ["adopt", "yes", "maybe", "judge", "no", "out", "rest"]) {
    const L = N.filter(x => group(x.id) === k).sort((a, b) => b.wave - a.wave);
    if (!L.length) continue;
    out.push(
      el("h2", {
        className: "s-" + (k === "judge" ? "new" : k),
        textContent: `${T["t_" + k][0].toUpperCase()}${T["t_" + k].slice(1)} (${L.length})`,
      }),
      el("p", { className: "soft lead", textContent: T["h_" + k] }),
    );
    for (const x of L) {
      const c = now[x.id].comment,
        brief = k === "rest" || k === "no";
      out.push(
        el(
          "div",
          { className: `entry s-${state(x.id)}` },
          el("h3", { className: "name", textContent: x.name }),
          x.reason && k === "out" ? p(T.why, ...linked(x.reason)) : null,
          brief ? null : el("p", { textContent: x.surface }),
          x.acronym ? p(T.acronym, x.acronym) : null,
          p(T.second, x.second, x.source ? el("span", {}, " (", el("a", { href: x.source, textContent: T.source }), ")") : null),
          brief ? null : p(T.weak, x.weak),
          c ? p(T.comment, el("i", { textContent: c })) : null,
          brief || k === "out"
            ? null
            : el("p", {
                className: "soft",
                textContent: x.places.map(([s, L]) => T.found[s] + T.colon + L.map(y => (typeof y === "string" ? y : y[0])).join(", ")).join(" · "),
              }),
        ),
      );
    }
  }
  return out;
}
async function exportBook() {
  const W = 794,
    H = 1123,
    M = 52,
    K = 2,
    pages = [];
  const leaf = (w, h) => {
    const [c, g] = sheet(w, h, K);
    return { c, g, w, h, words: [], links: [] };
  };
  const bind = t => {
    // numbered, then kept as a picture: a long search has too many pages to hold them all as canvases
    pages.push(t);
    t.g.fillStyle = "#56606a";
    t.g.font = "11px system-ui,sans-serif";
    t.g.textAlign = "right";
    t.g.fillText(pages.length, t.w - M, t.h - 24);
    t.width = t.c.width;
    t.height = t.c.height;
    t.picture = Uint8Array.from(atob(t.c.toDataURL("image/jpeg", 0.9).split(",")[1]), c => c.charCodeAt(0));
    t.c.width = t.c.height = 0;
  };
  drawn(() => {
    const blocks = book(),
      hold = el("div", { className: "book" }, ...blocks);
    document.body.append(hold);
    let page = leaf(W, H),
      y = M;
    const grow = () => {
      // the tree on a page of its own, lying down when it is wider than high
      const w = tree.offsetWidth,
        h = tree.offsetHeight,
        lying = w > h * 0.8,
        pw = lying ? H : W,
        ph = lying ? W : H,
        k = Math.min(1.1, (pw - 2 * M) / w, (ph - 2 * M) / h),
        t = leaf(pw, ph);
      t.g.save();
      t.g.scale(k, k);
      paint(t.g, tree, M / k, M / k, t.words);
      t.g.restore();
      t.words = t.words.map(([s, x, y, f, l]) => [s, x * k, y * k, f * k, l * k]);
      bind(t);
    };
    blocks.forEach(b => {
      const m = getComputedStyle(b),
        gap = y > M ? parseFloat(m.marginTop) : 0,
        h = b.offsetHeight,
        after = /^H2/.test(b.tagName) ? 90 : b.matches(".lead") ? 60 : 0;
      if (y + gap + h + after > H - M && y > M) {
        bind(page);
        if (pages.length === 1) grow(); // the tree comes second
        page = leaf(W, H);
        y = M;
      }
      y += y > M ? gap : 0;
      paint(page.g, b, M, y, page.words, page.links);
      y += h + parseFloat(m.marginBottom);
    });
    bind(page);
    if (pages.length === 1) grow();
    hold.remove();
  });
  await save(file(".pdf"), pdf(pages));
}

function pdf(pages) {
  // one picture a page, its links, and its words laid over it unseen, to be searched and copied
  const bytes = s => Uint8Array.from(s, c => c.charCodeAt(0) & 255),
    parts = [],
    at = [],
    pt = 0.75,
    n1 = x => x.toFixed(1);
  let size = 0,
    id = 3;
  const add = b => {
    b = typeof b === "string" ? bytes(b) : b;
    parts.push(b);
    size += b.length;
  };
  const obj = (k, head, body) => {
    at[k] = size;
    add(`${k} 0 obj\n${head}`);
    if (body) {
      add("\nstream\n");
      add(body);
      add("\nendstream");
    }
    add("\nendobj\n");
  };
  const latin = {
    "’": "\x92",
    "‘": "\x91",
    "“": "\x93",
    "”": "\x94",
    "…": "\x85",
    "–": "\x96",
    "—": "\x97",
    œ: "\x9c",
    Œ: "\x8c",
    "€": "\x80",
  };
  const plain = s =>
    [...s]
      .map(c => latin[c] || (c.charCodeAt(0) < 256 ? c : ""))
      .join("")
      .replace(/[\\()]/g, "\\$&");
  const uni = s =>
    "<FEFF" +
    s
      .split("")
      .map(c => c.charCodeAt(0).toString(16).padStart(4, "0"))
      .join("") +
    ">";
  add("%PDF-1.4\n%\xe2\xe3\xcf\xd3\n");
  const kids = [],
    font = id++;
  obj(font, "<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>");
  const g = document.createElement("canvas").getContext("2d");
  g.font = "100px Helvetica,Arial,sans-serif";
  for (const t of pages) {
    const img = id++,
      ink = id++,
      first = id;
    id += t.links.length;
    const self = id++,
      w = t.w * pt,
      h = t.h * pt,
      p = t.picture;
    kids.push(self);
    obj(
      img,
      `<</Type/XObject/Subtype/Image/Width ${t.width}/Height ${t.height}/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/DCTDecode/Length ${p.length}>>`,
      p,
    );
    let s = `q ${n1(w)} 0 0 ${n1(h)} 0 0 cm /I Do Q BT 3 Tr\n`;
    for (const [word, x, y, f, long] of t.words) {
      const l = plain(word),
        wide = (g.measureText(word).width * f) / 100;
      if (l) s += `/F ${n1(f * pt)} Tf ${n1((long / (wide || long)) * 100)} Tz 1 0 0 1 ${n1(x * pt)} ${n1(h - y * pt)} Tm (${l} ) Tj\n`;
    }
    s += "ET";
    obj(ink, `<</Length ${bytes(s).length}>>`, s);
    t.links.forEach(([u, x, y, lw, lh], k) =>
      obj(
        first + k,
        `<</Type/Annot/Subtype/Link/Border[0 0 0]/Rect[${n1(x * pt)} ${n1(h - (y + lh) * pt)} ${n1((x + lw) * pt)} ${n1(h - y * pt)}]/A<</S/URI/URI(${u.replace(/[^\x21-\x7e]/g, encodeURIComponent).replace(/[\\()]/g, "\\$&")})>>>>`,
      ),
    );
    obj(
      self,
      `<</Type/Page/Parent 2 0 R/MediaBox[0 0 ${n1(w)} ${n1(h)}]/Resources<</XObject<</I ${img} 0 R>>/Font<</F ${font} 0 R>>>>/Contents ${ink} 0 R/Annots[${t.links.map((_, k) => `${first + k} 0 R`).join(" ")}]>>`,
    );
  }
  const info = id++;
  obj(info, `<</Title ${uni(document.title)}>>`);
  obj(2, `<</Type/Pages/Count ${kids.length}/Kids[${kids.map(k => `${k} 0 R`).join(" ")}]>>`);
  obj(1, "<</Type/Catalog/Pages 2 0 R>>");
  const x = size;
  add(
    `xref\n0 ${id}\n0000000000 65535 f \n` +
      Array.from({ length: id - 1 }, (_, k) => `${String(at[k + 1]).padStart(10, "0")} 00000 n \n`).join("") +
      `trailer\n<</Size ${id}/Root 1 0 R/Info ${info} 0 R>>\nstartxref\n${x}\n%%EOF`,
  );
  return new Blob(parts, { type: "application/pdf" });
}
const note = text => {
  const d = $("dialog");
  d.firstElementChild.value = text;
  d.showModal();
};
for (const [q, work] of [
  [".to-png", exportTree],
  [".to-pdf", exportBook],
])
  $(q).addEventListener("click", async e => {
    const b = e.currentTarget;
    $(".out-menu").open = false;
    b.disabled = true;
    try {
      await work();
    } catch {
      note(T.unsaved);
    } finally {
      b.disabled = false;
    }
  });
