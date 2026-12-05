# Instruction for Autonomous Agent: Declarative Parameter Type Coercion Pipeline and Custom Validators (`task_ideated_4`)

## Objective
Implement a declarative parameter type coercion pipeline and custom validator registration mechanism in `click` (`pallets/click` version 8.5.0), specifically within `src/click/types.py` and `src/click/core.py`. This feature enables developers to attach custom validation and transformation callables to any `ParamType` instance via method chaining, creating a sequential pipeline that executes during parameter conversion.

---

## Target Files
- `src/click/types.py`
- `src/click/core.py`

---

## Public Names & API Requirements
You must implement or update the following public names:
1. `CoercionPipeline` (class in `click.types`)
2. `ParamType.add_validator` (method on `ParamType`)

---

## Detailed Requirements

### R1: `CoercionPipeline`
- Introduce a `CoercionPipeline` class (or equivalent internal structure) in `click.types` that stores and executes an ordered sequence of validator and transformer callables.

### R2: `ParamType.add_validator`
- Add a method to `ParamType`:
  ```python
  def add_validator(self, validator: t.Callable[..., t.Any]) -> ParamType:
      ...
  ```
- Supports method chaining by returning `self`.
- Appends the provided callable to the parameter type's coercion pipeline.

### R3: Automatic Execution in `ParamType.convert`
- Update `ParamType.convert(self, value: t.Any, param: t.Optional[Parameter], ctx: t.Optional[Context]) -> t.Any` so that it automatically runs all registered validators and transformers in registration order after the base type conversion completes successfully.

### R4: Flexible Callable Signatures
- Support validator callables accepting varying signatures inspected or handled flexibly during pipeline execution:
  - `(value)`
  - `(value, param)`
  - `(value, param, ctx)`

### R5: Exception Handling & Wrapping
- If a validator raises `BadParameter`, allow it to propagate unmodified (preserving its message and parameter context).
- If a validator raises `ValueError` or `TypeError`, catch it automatically and wrap it into a `BadParameter` exception.

### R6: Inheritance & Compatibility
- Preserve pipeline state and chainability across inherited parameter types (e.g., `IntRange`, `Choice`, `Path`, etc.) without interfering with their standard built-in validation logic.

### R7: Cloning and Copying
- Ensure `ParamType` cloning or copying operations properly duplicate or retain the attached coercion pipeline callables so that cloned types do not share mutable references to other instances' pipelines unexpectedly.

### R8: Backwards Compatibility
- Maintain 100% backwards compatibility with existing `ParamType` subclasses and default behavior when `add_validator()` is not used.

---

## Edge Cases & Behavior Specification
1. **Sequential Pipeline**: Calling `add_validator` multiple times builds a sequential pipeline where the output value of step $N$ becomes the input value of step $N+1$.
2. **Transformers**: A validator callable can return a transformed value (acting as a transformer), which is then passed forward to subsequent validators in the pipeline and returned as the final converted value.
3. **Direct `BadParameter` Propagation**: Raising `BadParameter` directly inside a custom validator passes the message and parameter context through unmodified.
4. **`ValueError`/`TypeError` Translation**: Raising `ValueError` or `TypeError` inside a custom validator is caught and converted into a `BadParameter` exception.
5. **Composite / Custom Parameter Types**: `add_validator` must work seamlessly on custom parameter types or composite parameter types (such as `Tuple` or `Choice`) without breaking their internal arity or choice-checking logic.

---

## Error Messages
When `ValueError` or `TypeError` exceptions raised by validators are caught and wrapped into `BadParameter`, ensure standard Click parameter error formatting applies, adhering to the template format:
- `"Invalid value for {param}: {message}"` (or standard Click exception formatting matching `BadParameter`).
