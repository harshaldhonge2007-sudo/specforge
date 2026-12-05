import json, sys
res = json.load(open(sys.argv[1]))
f2p = json.load(open(sys.argv[2]))
p2p = json.load(open(sys.argv[3]))
if not f2p or any(res.get(t) != "passed" for t in p2p):
    print(0.0)
else:
    print(round(sum(res.get(t) == "passed" for t in f2p) / len(f2p), 6))
