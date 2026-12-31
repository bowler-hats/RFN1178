"""What an extension costs at the registrars the person uses. Read from public price lists only, none of which sees a name.
A registrar without such a list, or that forbids robots to read it, is given as a page to open."""
import concurrent.futures as cf, datetime, json, os, re, time
import domains, net, prefs
from wording import flat

OVH = "/1.0/order/catalog/public/domain?ovhSubsidiary="
OVH_AT = {"CA": "https://ca.api.ovh.com"}  # the others share the European address; the American branch publishes no such list
OVH_COUNTRIES = ("FR", "BE", "CZ", "DE", "ES", "FI", "GB", "IE", "IT", "LT", "NL", "PL", "PT", "CA")
# name: (shown as, page of its prices, is there a list to read)
KNOWN = {"ovh": ("OVH", "https://www.ovhcloud.com/fr/domains/tld/", True),
         "cloudflare": ("Cloudflare", "https://pricing.registrar.cloudflare.com/", True),
         "porkbun": ("Porkbun", "https://porkbun.com/products/domains", True),
         "infomaniak": ("Infomaniak", "https://www.infomaniak.com/fr/domaines/tarifs", False),
         "gandi": ("Gandi", "https://www.gandi.net/domain/tld", False)}
FEWEST = {"ovh": 500, "cloudflare": 250, "porkbun": 300}  # about half of what each list held on 2026-12-23 (947, 430, 545)
OLDEST = 7  # days: the copy of Cloudflare's prices is refreshed daily
SAME = {"ovhcloud": "ovh", "cloudflareregistrar": "cloudflare", "gandinet": "gandi", "porkbuncom": "porkbun"}


def mine():
    """[(key or None, name as written, country)] from the line "My registrars" of the preferences, in the person's order."""
    out = []
    for w in re.split(r"[,;/&]|\s(?:and|et)\s", prefs.setting(r"(my registrars|mes registra(ires|rs))")):
        m = re.fullmatch(r"\s*(.+?)\s*(?:\((\w\w)\))?\s*", w.strip(" \t*_."))
        if m and (k := flat(m[1])):
            k = SAME.get(k, k)
            out.append((k if k in KNOWN else None, net.clean(KNOWN[k][0] if k in KNOWN else m[1], 40) + (f" ({m[2].upper()})" if m[2] else ""), (m[2] or "FR").upper()))
    return out


def _slim_ovh(body):
    """The catalogue weighs 30 MB: one line an extension is kept."""
    j, out = json.loads(body), {}
    for p in j["plans"]:
        at = {(x["mode"], x["phase"]): x for x in p["pricings"]}
        first, then, back = at.get(("create-default", 0)), at.get(("create-default", 1)), at.get(("restore-default", 1))
        if first and then:
            sale = min(((q["total"]["value"], q.get("endDate") or "") for q in first.get("promotions") or () if q.get("total")), default=None)
            out[p["planCode"]] = [first["price"] / 1e8, then["price"] / 1e8, back["price"] / 1e8 if back else 0, sale and sale[0] / 1e8, sale and sale[1][:10]]
    return json.dumps({"currency": j["locale"]["currencyCode"], "tax": j["locale"]["taxRate"], "tlds": out}).encode()


def _money(v, currency):
    return f"${v:.2f}" if currency == "USD" else f"{v:.2f} {'€' if currency == 'EUR' else currency}"


def prices(key, country="FR"):
    """{tld: {"first", "then", "back", "sale", "until", "currency", "tax"}}; empty when the list cannot be read.
    back: what it costs to recover a lapsed name; tax: the rate to add, None when the list does not say."""
    try:
        if key == "ovh":
            if country not in OVH_COUNTRIES:  # never the prices of another country in their place
                return {}
            b = net.cached(f"ovh-{country}.json", OVH_AT.get(country, "https://eu.api.ovh.com") + OVH + country, days=2, keep=_slim_ovh)
            j = json.loads(b) if b else {"tlds": {}}
            return {t: {"first": v[0], "then": v[1], "back": v[2], "sale": v[3], "until": v[4], "currency": j["currency"], "tax": j["tax"]}
                    for t, v in j["tlds"].items() if v[0] > 0 and v[1] > 0}
        if key == "cloudflare":  # its own page refuses robots: a copy made by a third party, refreshed daily
            b = net.cached("cloudflare.json", "https://cfdomainpricing.com/prices.json", days=2)
            L = {t: (v.get("registration"), v.get("renewal")) for t, v in json.loads(b).items() if isinstance(v, dict)} if b else {}
        elif key == "porkbun":
            L = domains.prices()
        else:
            return {}
    except (ValueError, KeyError, TypeError, AttributeError, IndexError):
        return {}
    number = lambda v: float(str(v).replace(",", ""))
    return {t: {"first": number(a), "then": number(b), "back": 0, "sale": None, "until": None, "currency": "USD", "tax": None}
            for t, (a, b) in L.items() if domains._paid(a) and domains._paid(b)}


def _kept_at(key, country="FR"):
    return os.path.join(net.cache_dir(), {"ovh": f"ovh-{country}.json", "cloudflare": "cloudflare.json", "porkbun": "prices.json"}[key])


def copied_on():
    """The day the copy of Cloudflare's prices says it was last refreshed, "" when it does not say."""
    try:
        with open(_kept_at("cloudflare"), encoding="utf-8") as f:
            said = [str(v.get("updatedAt"))[:10] for v in json.load(f).values() if isinstance(v, dict)]
    except (OSError, ValueError, AttributeError):
        return ""
    latest = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()  # tomorrow: the site's day may be ahead of ours
    return max((d for d in said if re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])", d) and d <= latest), default="")


def _old_copy():
    """What to say of a copy that is no longer refreshed: it still reads well, with prices of another time."""
    said = copied_on()
    if said >= (datetime.date.today() - datetime.timedelta(days=OLDEST)).isoformat():
        return ""
    return f"copy not refreshed since {said}" if said else "copy without a date"


def faults(key, L, country="FR"):
    """What makes a list that was read doubtful: cut short, prices out of proportion, or no longer refreshed."""
    if not L:
        return ["not readable"]
    out = [f"only {len(L)} extensions, {FEWEST[key]} at least expected"] if len(L) < FEWEST[key] else []
    com = L.get("com")
    if not com:
        out.append(".com is missing")
    elif com["currency"] in ("EUR", "USD") and not all(3 <= com[k] <= 60 for k in ("first", "then")):
        out.append(f".com at {_money(com['first'], com['currency'])} then {_money(com['then'], com['currency'])}: not a likely price")
    if key == "cloudflare" and (old := _old_copy()):
        out.append(old)
    return out


def _first(p):
    """The price of the first year today: a sale that is over no longer counts."""
    return p["sale"] if p["sale"] and (p["until"] or "9999") >= datetime.date.today().isoformat() else p["first"]


def _all(asked):
    """The lists of several registrars, read together."""
    with cf.ThreadPoolExecutor(4) as ex:
        return list(ex.map(lambda x: prices(x[0], x[2]), asked))


def tariffs():
    """({tld: "4.99 € then 7.79 €/year at OVH"}, where it comes from): the first of the person's
    registrars that sells it and whose list can be read; else the first of two public lists, always named."""
    asked = [x for x in mine() if x[0] and KNOWN[x[0]][2]]
    asked += [(k, KNOWN[k][0], "FR") for k in ("porkbun", "ovh") if k not in [x[0] for x in asked]]
    lists = [(name, L) for (_, name, _), L in zip(asked, _all(asked)) if L]
    out, used = {}, {}
    for t in {t for _, L in lists for t in L}:
        name, p = next((n, L[t]) for n, L in lists if t in L)
        out[t] = f"{_money(_first(p), p['currency'])} then {_money(p['then'], p['currency'])}/year{' before tax' if p['tax'] is not None else ''} at {name}"
        used[name] = True
    old = _old_copy() if KNOWN["cloudflare"][0] in used else ""
    return out, ", ".join(n + (f" ({old})" if old and n == KNOWN["cloudflare"][0] else "") for n, _ in lists if n in used)


def told(p):
    """The cells of one line: first year, following years, recovery."""
    m = lambda v: _money(v, p["currency"]) + (f" ({_money(v * (1 + p['tax'] / 100), p['currency'])})" if p["tax"] else "")
    first = m(_first(p)) + (f", on sale until {p['until']}, {_money(p['first'], p['currency'])} otherwise" if _first(p) != p["first"] else "")
    return first, m(p["then"]), m(p["back"]) if p["back"] else "ask"


def read_on(key, country="FR"):
    """The day the prices date from: for a copy, the day it was made, not the day it was downloaded."""
    if key == "cloudflare":
        return copied_on() or "?"
    path = _kept_at(key, country)
    return time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(path))) if os.path.exists(path) else "?"


def show(tlds):
    """One table an extension, the person's registrars first, then the others whose list is public."""
    own = mine()
    rows = own + [(k, KNOWN[k][0], "FR") for k in KNOWN if KNOWN[k][2] and k not in [x[0] for x in own]]
    asked = [x for x in rows if x[0] and KNOWN[x[0]][2]]
    lists = {(k, c): L for (k, _, c), L in zip(asked, _all(asked))}
    for t in tlds:
        print(f"\n## .{t}\n\n| Registrar | First year | Then, a year | To recover it once lapsed | Prices of |\n|---|---|---|---|---|")
        for k, name, c in rows:
            if (k, c) not in lists:
                page = KNOWN[k][1] if k else "its own site"
                print(f"| {name} | to read at {page} | | | no public list for robots |")
            elif t in lists[k, c]:
                print(f"| {name} | {' | '.join(told(lists[k, c][t]))} | {read_on(k, c)} |")
            else:
                print(f"| {name} | {'not sold there' if lists[k, c] else f'list not readable today, see {KNOWN[k][1]}'} | | | |")
    print()
    for k, name, c in asked:
        if lists[k, c] and (wrong := faults(k, lists[k, c], c)):
            print(f"DOUBTFUL LIST, {name}: {'; '.join(wrong)}. Confirm at {KNOWN[k][1]} before relying on it.")
    print("OVH is before tax, with tax in brackets; the lists in dollars do not say what tax is added. Cloudflare comes from a copy made by a third party"
          " (cfdomainpricing.com): confirm at " + KNOWN["cloudflare"][1])
    if not own:
        print("The person named no registrar: ask which accounts they already have, once, and write them on the line \"My registrars\" of the preferences.")
    print("What protects a name at each of them, and what happens when it lapses: references/registrars.md.")
