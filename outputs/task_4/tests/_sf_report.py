def _sf_build():
    import json, os, sys
    _out = {}
    _path = os.environ.pop("SF_REPORT_JSON", None)
    _nonce = os.environ.pop("SF_NONCE", None)
    _locked_fail = set()
    def _logreport(report):
        nid = getattr(report, "nodeid", "")
        when = getattr(report, "when", "")
        outc = getattr(report, "outcome", "")
        if when == "call":
            if nid in _locked_fail or outc != "passed":
                _locked_fail.add(nid)
                _out[nid] = outc
            else:
                _out[nid] = "passed"
        elif when in ("setup", "teardown") and outc in ("failed", "error"):
            _locked_fail.add(nid)
            _out[nid] = "failed"
    def _finish(session, exitstatus):
        if _path:
            payload = {"nonce": _nonce, "results": _out} if _nonce else _out
            with open(_path, "w") as fh:
                json.dump(payload, fh)
    return _logreport, _finish
pytest_runtest_logreport, pytest_sessionfinish = _sf_build()
del _sf_build
