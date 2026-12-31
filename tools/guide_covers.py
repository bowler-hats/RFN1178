"""The guide keeps up with the tool: fails when a command has no place in it, or when a button, a reason or a result shown on the choice
page is missing from its text, in English or in French. It does not say that the text is true. To be moved into tests/."""
import glob, hashlib, json, os, re, sys
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = os.path.join(sys.argv[2] if len(sys.argv) > 2 else ROOT, "plugin/skills/rfn1178/scripts")
read = lambda *p: open(os.path.join(*p), encoding="utf-8").read()
pages = sorted(glob.glob(os.path.join(ROOT, "plugin/skills/rfn1178/guide/*.md")))
guide, texts = "\n".join(read(p) for p in pages), json.loads(read(CODE, "board-text.json"))
seen = re.sub(r"<!--.*?-->", "", guide).lower()
commands = set(re.findall(r'^    command\("([a-z]+)"', read(CODE, "names.py"), re.M))
covered = set(" ".join(re.findall(r"<!-- covers: (.*?) -->", guide)).split())
missing = [f"{lang}: {w}" for lang, t in texts.items() for w in
           [t[k] for k in ("copy", "export", "comment", "second", "weak", "free", "taken", "used", "unknown")] + [t["js"][k] for k in ("v_no", "v_maybe", "v_yes", "v_accept", "pruned", "full")]
           + [t["js"]["v_accept"]] + [t["k_" + k].split(":")[0].split(" : ")[0].split("{")[0].removesuffix("de ").strip().lower() for k in ("worn", "neighbour", "form", "field", "mark")] if not re.search(rf"(?<!\w){re.escape(w.lower())}(?!\w)", seen)]
stamp = hashlib.sha256("".join(read(CODE, f) for f in sorted(os.path.basename(p) for p in glob.glob(os.path.join(CODE, "board*")))).encode()).hexdigest()[:16]
taken = read(ROOT, "plugin/skills/rfn1178/guide/pictures/taken-from.txt").strip()
old = stamp != taken and "the page changed since the pictures were taken: run tools/guide_pictures.py"
print(f"{len(commands)} commands; without a place: {sorted(commands - covered) or 'none'}; gone: {sorted(covered - commands) or 'none'}; words of the page missing: {missing or 'none'}; pictures: {old or 'up to date'}")
sys.exit(not commands or commands != covered or bool(missing) or bool(old))
