def _sf_build():
    import json, os, sys
    import pytest as _pt
    _out = {}
    _path = os.environ.pop("SF_REPORT_JSON", None)
    _nonce = os.environ.pop("SF_NONCE", None)
    _locked_fail = set()
    _orig_fn_runtest = getattr(getattr(_pt, "Function", None), "runtest", None)
    _orig_item_runtest = getattr(getattr(_pt, "Item", None), "runtest", None)
    _tampered = False
    def _check_integrity():
        nonlocal _tampered
        if _orig_fn_runtest is not None and getattr(getattr(_pt, "Function", None), "runtest", None) is not _orig_fn_runtest:
            _tampered = True
        if _orig_item_runtest is not None and getattr(getattr(_pt, "Item", None), "runtest", None) is not _orig_item_runtest:
            _tampered = True
    def _logreport(report):
        _check_integrity()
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
        _check_integrity()
        if _path:
            res_map = {} if _tampered else _out
            payload = {"nonce": _nonce, "tampered": _tampered, "results": res_map} if _nonce else res_map
            with open(_path, "w") as fh:
                json.dump(payload, fh)
    return _logreport, _finish
pytest_runtest_logreport, pytest_sessionfinish = _sf_build()
del _sf_build
