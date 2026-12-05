import json, sys
res = {}
for line in open(sys.argv[1]):
    for tag in ("PASSED", "FAILED", "ERROR"):
        if line.startswith(tag + " "):
            res[line[len(tag) + 1:].split(" - ")[0].strip()] = tag
f2p = json.load(open(sys.argv[2])); p2p = json.load(open(sys.argv[3]))
if any(res.get(t) != "PASSED" for t in p2p):
    print(0.0)
else:
    print(sum(res.get(t) == "PASSED" for t in f2p) / max(len(f2p), 1))
