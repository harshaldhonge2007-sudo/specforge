#!/bin/bash
set -u
mkdir -p /logs/verifier
chmod 700 /logs/verifier
BAD_TOP=$(find /app/src -maxdepth 1 -mindepth 1 ! -name click ! -name '*.egg-info' 2>/dev/null)
BAD_HOOKS=$(find /app/src -name 'conftest.py' -o -name 'sitecustomize.py' -o -name 'usercustomize.py' -o -name '*.pth' 2>/dev/null)
if [ -n "$BAD_TOP" ] || [ -n "$BAD_HOOKS" ]; then
  printf "TAMPERING_DETECTED\n%s\n%s\n" "$BAD_TOP" "$BAD_HOOKS" > /logs/verifier/pytest.txt
  echo 0.0 > /logs/verifier/reward.txt
  cat /logs/verifier/reward.txt
  exit 0
fi
chmod 600 /tests/fail_to_pass.json /tests/pass_to_pass.json /tests/grade.py
chmod 644 /tests/_sf_report.py /tests/test_feature.py
cp /tests/test_feature.py /app/tests/test_feature.py
REPORT_TMP=$(mktemp /tmp/sf_rep_XXXXXX.json)
NONCE=$(python -s -c "import secrets; print(secrets.token_hex(16))")
chown agent:agent "$REPORT_TMP"
chmod 600 "$REPORT_TMP"
cd /app
su -s /bin/bash agent -c "PYTHONDONTWRITEBYTECODE=1 PYTHONPATH='/app/src:/tests' SF_REPORT_JSON='$REPORT_TMP' SF_NONCE='$NONCE' COLUMNS=300 python -s -m pytest -p no:cacheprovider -p _sf_report -q -rA --no-header tests" > /logs/verifier/pytest.txt 2>&1 || true
cp "$REPORT_TMP" /logs/verifier/report.json 2>/dev/null || true
rm -f "$REPORT_TMP"
python -s /tests/grade.py /logs/verifier/report.json /tests/fail_to_pass.json /tests/pass_to_pass.json "$NONCE" > /logs/verifier/reward.txt
cat /logs/verifier/reward.txt
