"""Weekly watch of the public price lists the skill reads: exits 1 when one is unreadable or doubtful.
Run by .github/workflows/price-lists.yml. By hand: python3 tools/price_lists.py"""
import os, signal, sys, tempfile, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), *"plugin/skills/rfn1178/scripts".split("/")))
import domains, net, registrars

TRIES, PAUSE = 3, 180
LONGEST = 20 * 60  # below the job's own limit: the alert reads a failure, not a job cut by GitHub
IANA = "IANA (list of extensions)"


def drop(*names):
    """Removes a kept list, so that the next reading downloads it; pacing.json stays, it holds the rests sites asked for."""
    for name in names:
        path = os.path.join(net.cache_dir(), name)
        if os.path.exists(path):
            os.remove(path)


def read(key):
    """What is wrong with one list, freshly downloaded; None when it cannot be judged."""
    if key == IANA:
        drop("iana-tlds.txt")
        return [] if len(domains.real_tlds()) > 500 else ["not readable, or cut short"]
    drop(os.path.basename(registrars._kept_at(key)))
    if key == "porkbun" and not domains.real_tlds():
        return None  # its reader leaves out what IANA does not list
    L = registrars.prices(key)
    print(f"{registrars.KNOWN[key][0]}: {len(L)} extensions", flush=True)
    return registrars.faults(key, L)


def main(pause=PAUSE):
    left = {k: [] for k in (IANA, *registrars.FEWEST)}
    for attempt in range(TRIES):
        if attempt:
            time.sleep(pause)
        left = {k: wrong for k in left if (wrong := read(k)) != []}
        if not left:
            print("Every list is readable, whole and fresh.")
            return 0
        print(f"Attempt {attempt + 1} of {TRIES}, to see again: {', '.join(left)}", flush=True)
    for k, wrong in left.items():
        name = registrars.KNOWN[k][0] if k in registrars.KNOWN else k
        print(f"::error::{name}: {'; '.join(wrong)}" if wrong else f"{name}: not judged, the list of extensions is missing")
    return 1


def too_long(*_):
    print(f"::error::Not finished after {LONGEST // 60} minutes: a site answers too slowly.", flush=True)
    os._exit(1)


if __name__ == "__main__":
    os.environ["NAMING_CACHE"] = tempfile.mkdtemp(prefix="price-lists-")
    signal.signal(signal.SIGALRM, too_long)
    signal.alarm(LONGEST)
    sys.exit(main())
