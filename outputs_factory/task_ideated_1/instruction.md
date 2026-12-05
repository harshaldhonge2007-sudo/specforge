# Instruction for Autonomous Agent: Interactive Prompt Auto-Completion via Termui Integration

## Objective
Implement auto-completion support for interactive prompts in `click.termui` using type-based shell completion (`ParamType.shell_complete`). When users press the Tab key during an interactive prompt (such as `click.prompt()`), the prompt should dynamically query the parameter type's completion logic and present matching choices in the terminal.

---

## Target Files
- `src/click/termui.py`
- `src/click/shell_completion.py`

---

## Public Names & APIs to Modify / Integrate
- `prompt` (in `src/click/termui.py`)
- `ParamType.shell_complete` (in `src/click/types.py` / type definitions)

---

## Requirements & Behavioral Specifications

### 1. Tab Completion Trigger (`R1`, `R6`)
- When `click.prompt()` is invoked with a type parameter that implements `shell_complete` (e.g., `Choice`, `Path`), pressing the **Tab** key during input reading must trigger auto-completion using that type's `shell_complete` method.
- When no type is specified, or when the specified type does not implement `shell_complete`, pressing Tab must fall back to standard behavior (such as inserting a literal tab character or doing nothing), ensuring full backward compatibility.

### 2. Context and Parameter Construction (`R2`)
- The `shell_complete` function invoked from `click.prompt()` must receive:
  1. A synthetic `Context` instance.
  2. A dummy `Parameter` instance representing the prompt.
  3. The current partial input string entered by the user.

### 3. Multiple Completion Display and Handling (`R3`, `R7`)
- If multiple completion items are returned by `shell_complete`, pressing Tab repeatedly or displaying matches must list the possible completions cleanly in the terminal without breaking the active prompt line input stream.
- Completion matches that match the current input prefix must be filtered and presented dynamically using standard `termui` terminal manipulation primitives.

### 4. Standard Types Integration (`R4`)
- `Path` and `Choice` types must correctly expose their standard shell completion items (filesystem paths and valid choice strings, respectively) when invoked via `prompt()` tab-completion.

### 5. Security and Edge Cases (`R5`, `R8`)
- **Hidden Input**: If `click.prompt()` has `hide_input=True` enabled, shell completion must be completely disabled to prevent leakage of sensitive input or autocomplete matches. Prompt invoked with `hide_input=True` must ignore Tab keypresses completely and not invoke `shell_complete`.
- **Exception Safety**: Any exceptions raised within `shell_complete` during an interactive prompt session must be caught and suppressed to prevent crashing the interactive terminal prompt.
- **Empty Input**: An empty user input string passed to completion must trigger completion returning all available type choices or root directory paths.
- **No Matches**: If no matching completions are found, the current input buffer must be left intact, and the terminal bell may be sounded or an indicator displayed if supported.
