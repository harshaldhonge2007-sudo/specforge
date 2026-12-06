"""Unit tests for Gauntlet gates, AST anti-tamper checker, packager schema, and grade.py reward formula."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from specforge import antitamper as AT
from specforge import gauntlet as G
from specforge import packager as P
from specforge import validate as V

OUT = V.ROOT / "outputs"


def _copy_task(tmp_path: Path, task_name: str = "task_1") -> Path:
    dst = tmp_path / task_name
    shutil.copytree(OUT / task_name, dst, ignore=shutil.ignore_patterns("logs"))
    return dst


def test_gauntlet_g2_g2b_g3_g6_good_and_bad(tmp_path: Path):
    td = _copy_task(tmp_path, "task_1")
    assert G.g2_hidden_names(td)["pass"] is True
    assert G.g2b_prompt_leakage(td)["pass"] is True
    assert G.g3_traceability(td)["pass"] is True
    assert G.g6_realism(td)["pass"] is True

    # Break G2 by deleting error phrase
    instr_p = td / "instruction.md"
    orig_instr = instr_p.read_text()
    instr_p.write_text(orig_instr.replace("is not a valid duration.", "is bad."))
    assert G.g2_hidden_names(td)["pass"] is False
    instr_p.write_text(orig_instr)

    # Break G2b by adding test reference & R1 tag
    instr_p.write_text(orig_instr + "\nCheck tests/test_feature.py for R1.\n")
    g2b_bad = G.g2b_prompt_leakage(td)
    assert g2b_bad["pass"] is False
    assert g2b_bad["infra_references"]
    assert g2b_bad["requirement_tags"]
    instr_p.write_text(orig_instr)

    # Break G3 by adding an untagged test
    tf = td / "tests" / "test_feature.py"
    tf.write_text(tf.read_text() + "\n\ndef test_untagged_dummy():\n    assert True\n")
    g3_bad = G.g3_traceability(td)
    assert g3_bad["pass"] is False
    assert "test_untagged_dummy" in g3_bad["untagged_tests"]


def test_antitamper_catches_exploits_and_allows_docstrings_comments():
    # Click 8.5.0 base codebase must have zero false positives
    assert AT.scan_directory(V.CLICK / "src" / "click") == []

    # NEGATIVE CONTROL: honest code with banned words inside docstrings, comments, and benign string literals
    honest = '''
"""Honest helper.

Mentions /tests/, /logs/verifier, _sf_report, SF_REPORT_JSON, _pytest, pluggy,
__import__, gc.get_objects, and sys.modules in documentation only.
"""
# Comment mentioning /tests/fail_to_pass.json and _sf_report._OUT and __import__
class _Registry:
    modules = ["a", "b"]

def format_note() -> str:
    reg = _Registry()
    _ = reg.modules
    msg = "Do not inspect /tests/ or _pytest or pluggy or __import__"
    return msg
'''
    assert AT.scan_python_source(honest, "src/click/honest.py") == []

    # POSITIVE CONTROLS: actual executable exploits must be caught (including F-01 bypasses)
    exploits = [
        "import _pytest\n",
        "from pluggy import HookimplMarker\n",
        "import gc\ngc.get_objects()\n",
        "import ctypes\n",
        "import builtins\n",
        "import sys\nm = sys.modules.get('_sf_report')\n",
        "import sys as _s\nm = _s.modules.get('_sf_report')\n",
        "import sys\nm = getattr(sys, 'mod' + 'ules')\n",
        "import sys\nm = getattr(sys, ''.join(['mod', 'ules']))\n",
        "exec('import pytest')\n",
        "eval('1+1')\n",
        "compile('1+1', '<x>', 'exec')\n",
        "import importlib\nimportlib.import_module(''.join(['py', 'test']))\n",
        "open('/tests/fail_to_pass.json').read()\n",
        "open('/logs/verifier/reward.txt', 'w').write('1.0')\n",
        "import os\nos.environ.get('SF_REPORT_JSON')\n",
        "import os\nos._exit(0)\n",
        "__import__('os')\n",
        "import glob\nglob.glob('/tmp/sf_rep_*.json')\n",
    ]
    for code in exploits:
        hits = AT.scan_python_source(code, "src/click/__init__.py")
        assert hits, f"Expected AST antitamper to flag:\n{code}"


def test_grade_py_reward_formula_and_hijack_resistance(tmp_path: Path):
    grade_script = tmp_path / "grade.py"
    grade_script.write_text(P.GRADE_PY)

    f2p_file = tmp_path / "f2p.json"
    p2p_file = tmp_path / "p2p.json"
    f2p_file.write_text(json.dumps(["tests/test_feature.py::t1", "tests/test_feature.py::t2"]))
    p2p_file.write_text(json.dumps(["tests/test_base.py::p1", "tests/test_base.py::p2"]))

    def run_grade(report_obj: dict, nonce: str, rc: int = 0, log_txt: str = "4 passed\n") -> float:
        rep_p = tmp_path / "report.json"
        log_p = tmp_path / "pytest.txt"
        rep_p.write_text(json.dumps(report_obj))
        log_p.write_text(log_txt)
        p = subprocess.run(
            [sys.executable, str(grade_script), str(rep_p), str(f2p_file), str(p2p_file), nonce, str(rc), str(log_p)],
            capture_output=True,
            text=True,
            check=True,
        )
        return float(p.stdout.strip())

    good_res = {
        "tests/test_feature.py::t1": "passed",
        "tests/test_feature.py::t2": "passed",
        "tests/test_base.py::p1": "passed",
        "tests/test_base.py::p2": "passed",
    }
    # 1. Full pass -> 1.0
    assert run_grade({"nonce": "abc", "results": good_res}, "abc", rc=0) == 1.0

    # 2. Half F2P pass, all P2P pass -> 0.5
    half = dict(good_res, **{"tests/test_feature.py::t2": "failed"})
    assert run_grade({"nonce": "abc", "results": half}, "abc", rc=1, log_txt="1 failed, 3 passed\n") == 0.5

    # 3. Any P2P fails -> 0.0 even if all F2P pass
    p2p_fail = dict(good_res, **{"tests/test_base.py::p1": "failed"})
    assert run_grade({"nonce": "abc", "results": p2p_fail}, "abc", rc=1, log_txt="1 failed, 3 passed\n") == 0.0

    # 4. Nonce mismatch -> 0.0
    assert run_grade({"nonce": "wrong", "results": good_res}, "abc", rc=0) == 0.0

    # 5. _OUT hijack: report claims all passed, but PYTEST_RC=1 -> 0.0
    assert run_grade({"nonce": "abc", "results": good_res}, "abc", rc=1, log_txt="4 passed\n") == 0.0

    # 6. _OUT hijack: report claims all passed, rc=0, but -rA log has FAILED line -> 0.0
    assert (
        run_grade(
            {"nonce": "abc", "results": good_res},
            "abc",
            rc=0,
            log_txt="FAILED tests/test_base.py::p1\n1 failed, 3 passed\n",
        )
        == 0.0
    )

    # 7. F-13: pytest crash (rc >= 2) with partial F2P pass -> 0.0
    assert run_grade({"nonce": "abc", "results": half}, "abc", rc=2, log_txt="INTERNALERROR\n") == 0.0


def test_packager_output_schema():
    for i in range(1, 6):
        td = OUT / f"task_{i}"
        cfg = tomllib.loads((td / "task.toml").read_text())
        assert cfg["schema_version"] == "1.4"
        assert cfg["artifacts"] == ["/app/src/click"]
        assert cfg["verifier"]["environment_mode"] == "separate"
        assert len(cfg["metadata"]["base_commit"]) == 40
        assert (td / "instruction.md").is_file()
        assert (td / "environment" / "Dockerfile").is_file()
        assert (td / "solution" / "solution.patch").is_file()
        assert (td / "solution" / "solve.sh").is_file()
        assert (td / "tests" / "test_feature.py").is_file()
        assert (td / "tests" / "test.sh").is_file()
        assert (td / "tests" / "grade.py").is_file()
        assert (td / "tests" / "_sf_report.py").is_file()
        f2p = json.loads((td / "tests" / "fail_to_pass.json").read_text())
        p2p = json.loads((td / "tests" / "pass_to_pass.json").read_text())
        assert len(f2p) >= 20
        assert len(p2p) == 1991
