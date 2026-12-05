import json, os
_OUT = {}
def pytest_runtest_logreport(report):
    if report.when == "call":
        _OUT[report.nodeid] = report.outcome
    elif report.when in ("setup", "teardown") and report.outcome == "failed":
        _OUT[report.nodeid] = "failed"
def pytest_sessionfinish(session, exitstatus):
    p = os.environ.get("SF_REPORT_JSON")
    if p:
        with open(p, "w") as fh:
            json.dump(_OUT, fh)
