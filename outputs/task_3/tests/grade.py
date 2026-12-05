import json, sys
try:
    data = json.load(open(sys.argv[1]))
    if not isinstance(data, dict) or data.get("nonce") != sys.argv[4]:
        raise ValueError("missing or mismatched verifier nonce")
    res = data["results"]
except Exception:
    print(0.0)
    sys.exit(0)
f2p = json.load(open(sys.argv[2]))
p2p = json.load(open(sys.argv[3]))
if not f2p or len(res) < len(p2p) + len(f2p) or any(res.get(t) != "passed" for t in p2p):
    print(0.0)
else:
    print(round(sum(res.get(t) == "passed" for t in f2p) / len(f2p), 6))
