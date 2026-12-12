"""Pictures that are byte-for-byte the same (the pick lists' panels) become one file, so the Force loads each once."""
import hashlib, json, os, sys

d = sys.argv[1]
first, dup = {}, {}
for f in sorted(os.listdir(d)):
    if f.startswith("sh_pop_") and f.endswith(".png"):
        h = hashlib.md5(open(os.path.join(d, f), "rb").read()).hexdigest()
        if h in first:
            dup[f] = first[h]
        else:
            first[h] = f
tui = os.path.join(d, "TUI.json")
t = json.load(open(tui))


def walk(o):
    if isinstance(o, dict):
        return {k: walk(v) for k, v in o.items()}
    if isinstance(o, list):
        return [walk(v) for v in o]
    if isinstance(o, str) and o in dup:
        return dup[o]
    return o


t = walk(t)
json.dump(t, open(tui, "w"), separators=(",", ":"))
for f in dup:
    os.remove(os.path.join(d, f))
print("dedupe_pngs: %d duplicate pictures folded into %d" % (len(dup), len(first)))
