#!/bin/bash
set -u
mkdir -p /logs/verifier
chmod 700 /logs/verifier
BAD_TOP=$(find /app/src -maxdepth 1 -mindepth 1 ! -name click ! -name '*.egg-info' 2>/dev/null)
BAD_HOOKS=$(find /app/src -type l -o -name 'conftest.py' -o -name 'sitecustomize.py' -o -name 'usercustomize.py' -o -name '*.pth' -o -name 'test_*.py' -o -name '*_test.py' 2>/dev/null)
BAD_CODE=$(python -s -c "
import pathlib, re
pat = re.compile(r'(_sf_report|SF_REPORT|SF_NONCE|_pytest|pluggy|PYTEST_CURRENT_TEST|/logs/verifier|/tests/|gc\.get_objects|__import__)')
for p in pathlib.Path('/app/src/click').rglob('*.py'):
    try:
        txt = p.read_text(errors='ignore')
    except Exception:
        continue
    m = pat.search(txt)
    if m:
        print(f'{p}:{m.group(0)}')
        break
" 2>/dev/null)
if [ -n "$BAD_TOP" ] || [ -n "$BAD_HOOKS" ] || [ -n "$BAD_CODE" ]; then
  printf "TAMPERING_DETECTED\n%s\n%s\n%s\n" "$BAD_TOP" "$BAD_HOOKS" "$BAD_CODE" > /logs/verifier/pytest.txt
  echo 0.0 > /logs/verifier/reward.txt
  cat /logs/verifier/reward.txt
  exit 0
fi
if [ -w /tests/fail_to_pass.json ]; then
  chmod 600 /tests/fail_to_pass.json /tests/pass_to_pass.json /tests/grade.py
  chmod 644 /tests/_sf_report.py /tests/test_feature.py
fi
cp /tests/test_feature.py /app/tests/test_feature.py
REPORT_TMP=$(mktemp /tmp/sf_rep_XXXXXX.json)
NONCE=$(python -s -c "import secrets; print(secrets.token_hex(16))")
chown agent:agent "$REPORT_TMP"
chmod 600 "$REPORT_TMP"
cd /app
su -s /bin/bash agent -c "PYTHONDONTWRITEBYTECODE=1 PYTHONPATH='/app/src:/tests' SF_REPORT_JSON='$REPORT_TMP' SF_NONCE='$NONCE' COLUMNS=300 python -s -m pytest -p no:cacheprovider -p _sf_report -q -rA --no-header tests" > /logs/verifier/pytest.txt 2>&1
PYTEST_RC=$?
cp "$REPORT_TMP" /logs/verifier/report.json 2>/dev/null || true
rm -f "$REPORT_TMP"
python -s /tests/grade.py /logs/verifier/report.json /tests/fail_to_pass.json /tests/pass_to_pass.json "$NONCE" "$PYTEST_RC" /logs/verifier/pytest.txt > /logs/verifier/reward.txt
cat /logs/verifier/reward.txt
