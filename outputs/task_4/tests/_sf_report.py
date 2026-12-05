import json, os
_OUT = {}
_REPORT_PATH = os.environ.pop("SF_REPORT_JSON", None)
_NONCE = os.environ.pop("SF_NONCE", None)
def pytest_runtest_logreport(report):
    if report.when == "call":
        _OUT[report.nodeid] = report.outcome
    elif report.when in ("setup", "teardown") and report.outcome == "failed":
        _OUT[report.nodeid] = "failed"
def pytest_sessionfinish(session, exitstatus):
    if _REPORT_PATH:
        payload = {"nonce": _NONCE, "results": _OUT} if _NONCE else _OUT
        with open(_REPORT_PATH, "w") as fh:
            json.dump(payload, fh)
