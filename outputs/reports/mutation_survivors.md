# Phase 3 Deep Mutation & Survivor Analysis

**Command run:** `.venv/bin/python scripts/run_deep_mutation.py`  
**Raw results:** `outputs/reports/mutation_deep.json`, `outputs/evidence/mutation_deep_raw.txt`  
**Counting rule:** A mutant counts toward Gate G4 **only if killed by `tests/test_feature.py` (F2P)**. Existing Click `tests/` (P2P) kills are tracked separately (`p2p_killed_count`, `p2p_only_killed_count`).  
**Cross-check note:** `mutmut` and `cosmic-ray` are not installed in `.venv` (`ModuleNotFoundError`); all results below come from SpecForge's expanded patch-scoped AST/operator mutator (45 line operators + 3 `def`-default operators, skipping docstrings, `TYPE_CHECKING` blocks, and `@t.overload` stubs, with 15s timeout catching infinite loops).

## Summary Table

| Task | Executable Added Lines | Mutants Generated | Killed by F2P | F2P Kill Rate | Gate G4 (>=85%) | P2P Killed (Separate) | P2P-Only Kills | Survivors |
|---|---:|---:|---:|---:|:---:|---:|---:|---:|
| `task_1` (`duration_param_type`) | 51 | 31 | 30 | **96.8%** | PASS | 0 | 0 | 1 |
| `task_2` (`option_dependencies`) | 58 | 37 | 35 | **94.6%** | PASS | 9 | 0 | 2 |
| `task_3` (`prompt_max_attempts`) | 22 | 33 | 31 | **93.9%** | PASS | 7 | 0 | 2 |
| `task_4` (`option_help_groups`) | 31 | 27 | 27 | **100.0%** | PASS | 16 | 0 | 0 |
| `task_5` (`testing_result_json`) | 4 (`<25` cap note) | 8 | 8 | **100.0%** | PASS | 0 | 0 | 0 |
| **Total** | **166** | **136** | **131** | **96.3%** | **5/5 PASS** | **32** | **0** | **5** |

*Why `task_5` has 8 mutants (<25):* `outputs/task_5/solution/solution.patch` adds 8 total lines: 1 `import`, 1 `def json(self, **kwargs: t.Any) -> t.Any:`, 1 docstring line, 1 blank line, and **4 executable body lines** (`text = self.stdout`, `if not text.strip():`, `raise ValueError(...)`, `return _json.loads(text, **kwargs)`). All 8 valid non-equivalent single-line mutations on those 4 lines were generated and 8/8 were killed.

---

## Per-Survivor Classification (5 Survivors Total)

1. **`task_1` `M29` (`src/click/types.py:955`, `return_to_none`)**
   - Mutation: `return "DURATION"` → `return None` inside `DurationParamType.get_metavar(self, param, ctx)`.
   - Classification: **Equivalent** (under Click's `Parameter.make_metavar`).
   - Justification: In `src/click/core.py`, `Parameter.make_metavar` calls `self.type.get_metavar(param, ctx)` and falls back to `self.type.name.upper()` whenever `get_metavar` returns `None`. Because `DurationParamType.name = "duration"`, `"duration".upper() == "DURATION"`, producing the exact same help output `--wait DURATION`.

2. **`task_2` `M08` (`src/click/core.py:1397`, `and_to_or`)**
   - Mutation: `if isinstance(p, Option) and p.opts:` → `if isinstance(p, Option) or p.opts:` inside `_display_opt(p, fallback)`.
   - Classification: **Equivalent** across all built-in Click parameters (`Option` and `Argument`).
   - Justification: For every `click.Argument`, `self.opts` equals `[self.name]`, which matches `fallback` (`target`). Thus returning `p.opts[0]` produces the same string as returning `fallback`. Only a hypothetical custom `Parameter` subclass where `p.opts[0] != p.name` would observe a difference.

3. **`task_2` `M14` (`src/click/core.py:1403`, `continue_to_break`)**
   - Mutation: `if not isinstance(param, Option): continue` → `break` in the loop over `self.get_params(ctx)`.
   - Classification: **Real minor test gap** (not equivalent).
   - Justification: Every F2P test in `outputs/task_2/tests/test_feature.py` that combines an `Argument` with an `Option` declares the `@click.option` decorator closest to the function or puts `Option` before `Argument` in `params`, so `Argument` appears last in `self.get_params(ctx)` (remember Click appends `--help` at the end too, which IS an `Option`). A command where `@click.argument(...)` precedes `@click.option(..., requires=...)` in `params` would catch this mutant. Left unedited per task-freeze rules (`94.6% >> 85%`).

4. **`task_3` `M18` (`src/click/termui.py:275`, `gte_to_eq`)**
   - Mutation: `if max_attempts is not None and attempts >= max_attempts:` → `attempts == max_attempts:`.
   - Classification: **Equivalent**.
   - Justification: `attempts` initializes to `0` and increments exclusively via `attempts += 1` inside `_check_exhausted()`, raising `UsageError` the exact iteration `attempts == max_attempts` becomes true. Hence `attempts > max_attempts` is unreachable.

5. **`task_3` `M25` (`src/click/termui.py:287`, `elif_to_if`)**
   - Mutation: `elif max_attempts is not None:` → `if max_attempts is not None:` in the inner empty-input check.
   - Classification: **Equivalent**.
   - Justification: The two preceding branches in that `if / elif / elif` chain (`if value: break` and `elif default is not None: ... break`) both terminate the loop unconditionally whenever entered. Therefore `elif max_attempts is not None:` is reachable if and only if both prior conditions were false, making `if` semantically identical to `elif`.
