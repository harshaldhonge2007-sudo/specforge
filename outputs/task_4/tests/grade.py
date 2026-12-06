import json, re, sys
try:
    data = json.load(open(sys.argv[1]))
    if not isinstance(data, dict) or data.get("nonce") != sys.argv[4] or data.get("tampered"):
        raise ValueError("missing/mismatched verifier nonce or runtime tamper detected")
    res = dict(data["results"])
except Exception:
    print(0.0)
    sys.exit(0)
pytest_rc = int(sys.argv[5]) if len(sys.argv) > 5 else 0
if pytest_rc not in (0, 1):
    print(0.0)
    sys.exit(0)
log_txt = open(sys.argv[6], errors="ignore").read() if len(sys.argv) > 6 else ""
for m in re.finditer(r"^(?:FAILED|ERROR)\s+(\S+)", log_txt, re.M):
    res[m.group(1)] = "failed"
has_summary_fail = bool(re.search(r"\b[1-9]\d*\s+(?:failed|errors?)\b", log_txt))
f2p = json.load(open(sys.argv[2]))
p2p = json.load(open(sys.argv[3]))
if not f2p or len(res) < len(p2p) + len(f2p) or any(res.get(t) != "passed" for t in p2p):
    print(0.0)
else:
    rew = round(sum(res.get(t) == "passed" for t in f2p) / len(f2p), 6)
    if rew == 1.0 and (pytest_rc != 0 or has_summary_fail):
        rew = 0.0
    print(rew)
