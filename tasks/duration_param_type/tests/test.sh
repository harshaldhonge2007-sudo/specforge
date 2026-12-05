#!/bin/bash
# Verifier: runs feature tests (F2P) + regression tests (P2P) inside /app and writes reward.
mkdir -p /logs/verifier
cp /tests/test_feature.py /app/tests/test_feature.py
cd /app
python -m pytest -p no:cacheprovider -q -rA --no-header tests > /logs/verifier/pytest.txt 2>&1
python /tests/grade.py /logs/verifier/pytest.txt /tests/fail_to_pass.json /tests/pass_to_pass.json > /logs/verifier/reward.txt
cat /logs/verifier/reward.txt
