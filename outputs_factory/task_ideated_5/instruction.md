# Instruction for Autonomous Agent

## Task Context
- **Task ID:** `task_ideated_5`
- **Slug:** `enhanced_shell_completion_item_annotation`
- **Title:** Enhanced Shell Completion Item Annotation and Descriptions
- **Subsystem:** `click.shell_completion`
- **Target Files:**
  - `src/click/shell_completion.py`
  - `src/click/types.py`
  - `src/click/core.py`

---

## Requirements

1. **R1:** Extend the `CompletionItem` dataclass (or class) in `src/click/shell_completion.py` to accept an optional string `description` parameter (defaulting to `None`), storing it as an attribute on the instance.
2. **R2:** Update `ParamType.shell_complete` in `src/click/types.py` and built-in parameter types (such as `Choice.shell_complete`) to support passing and returning `CompletionItem` instances equipped with optional `description` attributes.
3. **R3:** Modify `BashComplete.format_completion` in `src/click/shell_completion.py` to correctly format completion items containing descriptions according to standard Bash completion expectations (or value-only fallback when unsupported/unneeded).
4. **R4:** Modify `ZshComplete.format_completion` in `src/click/shell_completion.py` to output completion items with descriptions formatted using Zsh colon-separated or descriptive completion syntax (`value:description`).
5. **R5:** Modify `FishComplete.format_completion` in `src/click/shell_completion.py` to output completion items with descriptions formatted using Fish completion syntax (`value\tdescription`).
6. **R6:** Ensure `PowerShellComplete.format_completion` handles completion items with descriptions or standard text representation cleanly without crashing or dropping candidate items.
7. **R7:** Maintain full backwards compatibility for custom `shell_complete` functions or third-party `ParamType` implementations that return plain strings instead of `CompletionItem` instances.
8. **R8:** Preserve all existing public signatures and behaviors for `ShellComplete`, `get_completions`, and source generation scripts across all supported shells.

---

## Edge Cases to Handle

- **Special Characters:** `CompletionItem` initialized with empty strings or special characters (such as colons, tabs, and newlines) within the `value` or `description` fields across Zsh and Fish formatters must be properly escaped or handled so they do not break shell parsing.
- **Mixed Return Types:** Custom `shell_complete` callables returning mixed return types within the same completion invocation—where some items are plain strings and others are `CompletionItem` instances with or without descriptions—must be handled robustly.
- **Choice Type Completions:** `Choice` type completions should automatically generate rich descriptions (or fallback text) or accept explicit item configurations where applicable.
- **No Matching Candidates:** Shell completion invocation where no candidates match the current prefix, resulting in empty output formats without syntax errors.

---

## Public Names & API Reference

Ensure the following public names and methods maintain their expected signatures and behaviors:
- `CompletionItem.description`
- `ParamType.shell_complete`
- `BashComplete.format_completion`
- `ZshComplete.format_completion`
- `FishComplete.format_completion`
- `PowerShellComplete.format_completion`
