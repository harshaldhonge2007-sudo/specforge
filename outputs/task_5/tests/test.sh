#!/bin/bash
mkdir -p /logs/verifier
cp /tests/test_feature.py /app/tests/test_feature.py
cd /app
PYTHONPATH="/app/src:/tests" SF_REPORT_JSON="/logs/verifier/report.json" COLUMNS=300 \
  python -m pytest -p no:cacheprovider -p _sf_report -q -rA --no-header tests > /logs/verifier/pytest.txt 2>&1
python /tests/grade.py /logs/verifier/report.json /tests/fail_to_pass.json /tests/pass_to_pass.json > /logs/verifier/reward.txt
cat /logs/verifier/reward.txt
