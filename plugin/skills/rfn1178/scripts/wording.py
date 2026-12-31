"""What can be said of a name without a model: shape, rough syllables, likely misspellings, worn-out words."""
import difflib, functools, re, unicodedata

# Names that models and software projects reach for first. Blocked unless the candidate carries a "keep" reason.
WORN = set("""aegis aether apex argus astra athena atlas aurora axiom beacon bolt catalyst cipher compass conduit cortex
echo element ember epoch flux forge fusion genesis helix hermes horizon hydra iris kernel keystone lattice lumen lumina
matrix mercury meridian momentum nebula nexus nimbus nova oasis obsidian odyssey omni onyx oracle orbit orion phoenix
pinnacle pioneer prism prometheus pulse quantum quasar radiant ripple sage sentinel sentry sierra spark spectrum sphere
synapse synergy tempo titan vanguard vector velocity vertex vortex zen zenith zephyr""".split())
TEMPLATE = re.compile(r"^(get|try|use|my|open|smart|easy)[a-z]{3,}$|[a-z]{3,}(ly|ify|hub|ster|io|ai|kit|base|stack|flow)$")


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def slug(s):
    """The name as it would be published: lower case, hyphens kept, any alphabet."""
    s = "".join(c if c.isalnum() else "-" for c in strip_accents(str(s or "")).casefold())
    return re.sub(r"-+", "-", s).strip("-")


def flat(s):
    return _flat(str(s or ""))


@functools.lru_cache(4096)
def _flat(s):
    return "".join(c for c in strip_accents(s).casefold() if c.isalnum())


@functools.lru_cache(4096)
def sound(s, soft=False):
    """Coarse key: two spellings heard alike, in French or English, share it. soft: c and g as in 'cycle' and 'gel'."""
    s = flat(s)
    if soft:
        s = re.sub(r"g(?=[eiy])", "j", re.sub(r"c(?=[eiy])", "s", s))
    for a, b in (("ph", "f"), ("th", "t"), ("ch", "k"), ("ck", "k"), ("qu", "k"), ("x", "ks"), ("y", "i"), ("z", "s"),
                 ("c", "k"), ("w", "v"), ("h", ""), ("eau", "o"), ("au", "o"), ("ee", "i"), ("ea", "i"), ("oo", "u"), ("ou", "u")):
        s = s.replace(a, b)
    s = re.sub(r"(.)\1+", r"\1", s)
    return re.sub(r"(?<=.{2})e?s?$", "", s)


def syllables(s):
    """Approximate count (French, English): vowel groups, less a silent final e."""
    w = flat(s)
    if not w.isascii() or not re.fullmatch("[a-z]+", w):  # a code is read out figure by figure, each in its own way
        return None
    w = re.sub(r"(?<=[aeiou])y(?=[aeiou])", "j", w)  # ma-yo-nnaise: this y is a consonant
    groups = len(re.findall(r"[aeiouy]+", w)) + len(re.findall(r"i[ao](?!u)", w))
    silent = len(w) > 3 and re.search(r"[^aeiouy]es?$", w)
    n = groups - (1 if silent and groups > 1 else 0)
    return max(1, n)


def misspellings(s, most=4):
    """What people would type after hearing it once."""
    w, out = flat(s), []
    for a, b in (("y", "i"), ("ph", "f"), ("k", "c"), ("c", "k"), ("th", "t"), ("z", "s"), ("ou", "oo")):
        if a in w:
            out.append(w.replace(a, b, 1))
    single = re.sub(r"([a-z])\1", r"\1", w)
    out.append(single if single != w else "")
    m = re.search(r"(?<=[aeiou])([lmnpt])(?=[aeiouy])", w)
    out.append(w[:m.start()] + m[1] + w[m.start():] if m else "")
    return [x for x in dict.fromkeys(out) if x and x != w][:most]


def spelled(phrase, name):
    """Do the initials of this phrase give the name? (yes or no, the letters found). Small words may count or not."""
    want, tried = flat(name), []
    for cut in (r"\s+", r"[\s/–—-]+", r"[\s/–—'’-]+"):
        words = [w for w in re.split(cut, str(phrase or "")) if flat(w)]
        for L in (words, [w for w in words if next((c for c in w if c.isalnum()), "").isupper() or w[0].isdigit()]):
            tried.append("".join(flat(w)[0] for w in L))
    return want in tried, tried[0].upper()


def shared(names):
    """{piece of word: [names that carry it]}: what the neighbours have already worn out. Letters only, no meaning."""
    whole, found = {flat(n.rstrip("/").split("/")[-1]): n for n in names}, {}
    for w in whole:
        for i in range(len(w)):
            for j in range(i + 3, len(w) + 1):
                found.setdefault(w[i:j], set()).add(w)
    kept = {p: L for p, L in found.items() if len(L) >= (2 if len(p) > 3 else 3)}
    longest = {p: L for p, L in kept.items() if not any(p != o and p in o and (L <= M or len(p) == 3) for o, M in kept.items())}
    return {p: [whole[w] for w in sorted(L)] for p, L in sorted(longest.items(), key=lambda kv: (-len(kv[1]), kv[0]))}


def alike(a, b):
    return any(len(sound(a, k)) > 2 and sound(a, k) == sound(b, k) for k in (False, True))


@functools.lru_cache(4096)
def _french(s):
    """What a French ear keeps, guessed from the spelling: silent endings gone (verrot, vero), one sound for its spellings (balai, ballet, balé)."""
    said = re.search(r"é(e?s?)\W*$", unicodedata.normalize("NFC", s.casefold()))  # flat forgets the accent, which makes the last e heard
    s = flat(s)
    s = s[:len(s) - len(said[1])] if said else s
    s = re.sub(r"g(?=[eiy])", "j", re.sub(r"c(?=[eiy])", "s", s)).replace("ss", "ß")  # a double s is heard at the end, a single one is not
    s = re.sub(r"(.)\1+", r"\1", s)
    if said:
        pass
    elif re.search(r"[^aeiouy]e[trz]$", s):  # ballet, cocher, nez
        s = s[:-1]
    elif len(s) > 3 and re.search(r"[^aeiouy]es?$", s):  # the silent e keeps the consonant before it
        s = re.sub(r"es?$", "", s)
    else:
        s = re.sub(r"(?<=[aeiouyn])[tdszp]+$|(?<=[ui])x$", "", s)
    for a, b in (("eau", "o"), ("au", "o"), ("ain", "in"), ("ein", "in"), ("ai", "e"), ("ei", "e")):
        s = s.replace(a, b)
    for a, b in (("ph", "f"), ("th", "t"), ("ch", "k"), ("ck", "k"), ("qu", "k"), ("x", "ks"), ("y", "i"), ("z", "s"), ("ß", "s"), ("c", "k"), ("w", "v"), ("h", "")):
        s = s.replace(a, b)
    return s


def alike_in_french(a, b):
    """A guess, for a person to read: the t of "robot" is silent, that of "rocket" is not, and only the word tells."""
    return len(_french(a)) > 2 and _french(a) == _french(b)


def near(a, b):
    return flat(a) == flat(b) or alike(a, b) or \
        difflib.SequenceMatcher(None, flat(a), flat(b)).ratio() >= .84


def review(name, neighbours=(), others=()):
    """{'syllables', 'flags', 'blocked'}: blocked is a reason to refuse the name, or None."""
    w, flags, blocked = flat(name), [], None
    if not w:
        return {"syllables": None, "flags": [], "blocked": "no usable letter or digit"}
    if len(slug(name)) > 63:
        blocked = "longer than a domain label allows (63)"
    elif w in WORN:
        blocked = "worn-out name, the first a model thinks of"
    for n in neighbours:
        if near(name, n):
            blocked = f"too close to a neighbour project: {n}"
    for o in others:
        if flat(o) != w and near(name, o):
            flags.append(f"almost the same as {o}")
    if w.isascii():
        if re.search(r"[bcdfghjklmnpqrstvwxz]{4}", w) or re.match(r"[bcdfghjklmnpqrstvwxz]{3}", w):
            flags.append("hard consonant cluster")
        if TEMPLATE.search(w):
            flags.append("template shape (prefix or suffix)")
        # an h, a u, a j or a final nasal also change, in nearly every name: saying it each time says nothing
        hints = [h for p, h in ((r"th", "th"), (r"^x", "initial x"), (r"gn", "gn"), (r"ill", "ill")) if re.search(p, w)]
        if hints:
            flags.append("read differently in French and English: " + ", ".join(hints))
    else:
        flags.append("not in the Latin alphabet: give a romanised form for accounts and packages")
    if len(w) > 12:
        flags.append(f"long ({len(w)} characters)")
    n = syllables(name)
    if n and n > 3:
        flags.append(f"about {n} syllables")
    return {"syllables": n, "flags": flags, "blocked": blocked}
