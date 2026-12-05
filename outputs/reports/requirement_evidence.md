# Requirement-Level Evidence Chain (Traceability, Mutation Attribution & Necessity)

| Task | Req | Mapped F2P | Exclusive Mutants Killed | Survivors Without Rk Tests | Test Necessary? | Spec-Necessity Ablation |
|---|---|---:|---:|---:|---|---|
| `task_1` | `R1` | 1 | 0 (`0`) | 1 -> 1 | shared | not run |
| `task_1` | `R2` | 1 | 1 (`M01`) | 1 -> 2 | YES | **spec_necessary** (gemini-3.5-flash-lite) |
| `task_1` | `R3` | 1 | 3 (`M08, M24, M25`) | 1 -> 4 | YES | **spec_necessary (solver failed to produce valid patch without Rk)** (gemini-3.5-flash-lite) |
| `task_1` | `R4` | 1 | 1 (`M07`) | 1 -> 2 | YES | not run |
| `task_1` | `R5` | 1 | 0 (`0`) | 1 -> 1 | shared | not run |
| `task_1` | `R6` | 1 | 1 (`M17`) | 1 -> 2 | YES | not run |
| `task_1` | `R7` | 1 | 1 (`M28`) | 1 -> 2 | YES | not run |
| `task_1` | `R8` | 1 | 2 (`M30, M31`) | 1 -> 3 | YES | **guessable_requirement** (gemini-3.5-flash-lite) |
| `task_2` | `R1` | 4 | 4 (`M26, M29, M36, M37`) | 2 -> 6 | YES | **spec_necessary (solver failed to produce valid patch without Rk)** (gemini-3.5-flash-lite) |
| `task_2` | `R2` | 2 | 0 (`0`) | 2 -> 2 | shared | not run |
| `task_2` | `R3` | 2 | 4 (`M30, M33, M34, M35`) | 2 -> 6 | YES | **spec_necessary (solver failed to produce valid patch without Rk)** (gemini-3.5-flash-lite) |
| `task_2` | `R4` | 4 | 2 (`M03, M18`) | 2 -> 4 | YES | not run |
| `task_2` | `R5` | 4 | 0 (`0`) | 2 -> 2 | shared | not run |
| `task_2` | `R6` | 8 | 3 (`M12, M19, M21`) | 2 -> 5 | YES | **spec_necessary (solver failed to produce valid patch without Rk)** (gemini-3.5-flash-lite) |
| `task_2` | `R7` | 4 | 2 (`M03, M18`) | 2 -> 4 | YES | not run |
| `task_2` | `R8` | 3 | 2 (`M36, M37`) | 2 -> 4 | YES | not run |
| `task_3` | `R1` | 2 | 1 (`M01`) | 2 -> 3 | YES | not run |
| `task_3` | `R2` | 1 | 6 (`M04, M05, M09, M11, M12 (+1)`) | 2 -> 8 | YES | **spec_necessary** (gemini-3.5-flash-lite) |
| `task_3` | `R3` | 3 | 0 (`0`) | 2 -> 2 | shared | not run |
| `task_3` | `R4` | 4 | 0 (`0`) | 2 -> 2 | shared | not run |
| `task_3` | `R5` | 3 | 1 (`M33`) | 2 -> 3 | YES | not run |
| `task_3` | `R6` | 2 | 6 (`M24, M26, M27, M28, M29 (+1)`) | 2 -> 8 | YES | **spec_necessary** (gemini-3.5-flash-lite) |
| `task_3` | `R7` | 3 | 2 (`M28, M29`) | 2 -> 4 | YES | **guessable_requirement** (gemini-3.5-flash-lite) |
| `task_3` | `R8` | 3 | 0 (`0`) | 2 -> 2 | shared | not run |
| `task_4` | `R1` | 5 | 5 (`M12, M14, M15, M16, M17`) | 0 -> 5 | YES | **spec_necessary** (gemini-3.5-flash-lite) |
| `task_4` | `R2` | 2 | 4 (`M21, M22, M26, M27`) | 0 -> 4 | YES | **spec_necessary (solver failed to produce valid patch without Rk)** (gemini-3.5-flash-lite) |
| `task_4` | `R3` | 2 | 1 (`M01`) | 0 -> 1 | YES | not run |
| `task_4` | `R4` | 2 | 0 (`0`) | 0 -> 0 | shared | not run |
| `task_4` | `R5` | 3 | 0 (`0`) | 0 -> 0 | shared | not run |
| `task_4` | `R6` | 3 | 0 (`0`) | 0 -> 0 | shared | not run |
| `task_4` | `R7` | 2 | 0 (`0`) | 0 -> 0 | shared | not run |
| `task_4` | `R8` | 1 | 2 (`M19, M20`) | 0 -> 2 | YES | **spec_necessary (solver failed to produce valid patch without Rk)** (gemini-3.5-flash-lite) |
| `task_5` | `R1` | 2 | 0 (`0`) | 0 -> 0 | shared | **guessable_requirement** (gemini-3.5-flash-lite) |
| `task_5` | `R2` | 3 | 0 (`0`) | 0 -> 0 | shared | **spec_necessary** (gemini-3.5-flash-lite) |
| `task_5` | `R3` | 2 | 0 (`0`) | 0 -> 0 | shared | **guessable_requirement** (gemini-3.5-flash-lite) |
| `task_5` | `R4` | 2 | 0 (`0`) | 0 -> 0 | shared | not run |
| `task_5` | `R5` | 3 | 0 (`0`) | 0 -> 0 | shared | not run |
| `task_5` | `R6` | 1 | 0 (`0`) | 0 -> 0 | shared | not run |
| `task_5` | `R7` | 2 | 0 (`0`) | 0 -> 0 | shared | not run |
| `task_5` | `R8` | 2 | 0 (`0`) | 0 -> 0 | shared | not run |
