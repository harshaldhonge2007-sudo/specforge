# Instruction: Implement `CliRunner.invoke_async` and `StreamMixer.multiplex` in `src/click/testing.py`

## Objective
Extend `click.testing` in Click 8.5.0 to support asynchronous command invocation and real-time stdio stream multiplexing. You must implement `StreamMixer.multiplex` and `CliRunner.invoke_async` adhering strictly to the specifications, edge cases, and exact error messages outlined below.

---

## Detailed Requirements

### 1. `StreamMixer.multiplex`
* **Signature**: `StreamMixer.multiplex(stdout, stderr, callback=None)`
* **Behavior**: Accept raw or wrapped byte/text output streams (`stdout` and `stderr`) and interleave them in real time into a unified stream sequence.
* **Callback Support**: Support custom callback functions via the `callback` parameter. The callback must receive chunk-level stream events indicating whether the data originated from stdout or stderr (e.g., passing structured events or tuples like `(stream_type, data)` where `stream_type` distinguishes stdout vs stderr).
* **Stream Types**: Support both text and binary streams concurrently without raising codec or decode errors. Handle non-blocking file descriptors or custom stream objects that may lack standard `fileno()` support gracefully.
* **Exceptions in Callbacks**: If exceptions are raised inside user-supplied multiplex callback functions, handle them robustly without corrupting underlying process streams or hanging the mixer.

### 2. `CliRunner.invoke_async`
* **Signature**: `CliRunner.invoke_async(cli, args=None, input=None, env=None, catch_exceptions=True, color=False, **extra)`
* **Behavior**: Execute CLI commands asynchronously or under stream-multiplexed conditions, returning an awaitable or handle exposing live streams and the final result.
* **Isolated Subprocesses**: Handle isolated subprocess execution contexts correctly when combined with stream multiplexing, fully preserving exit codes and exception propagation (matching the semantics of standard `CliRunner.invoke` regarding `catch_exceptions`).
* **Result Integration**: Integrate `StreamMixer` into the command `Result` object so that multiplexed interleaved streams are accessible via specialized result attributes or standard output accessors.
* **Buffering & Concurrency**: Handle stream buffer flushing correctly during high-throughput asynchronous writes to prevent deadlocks or race conditions in isolated subprocesses. Handle concurrent reading and writing on closed or half-closed pipes during sudden process termination.
* **Resource Cleanup**: Ensure strict thread-safety and proper cleanup of file descriptors, temporary pipes, and subprocess handles when `invoke_async` or `StreamMixer.multiplex` terminates.
* **Backward Compatibility**: Preserve complete backward compatibility with existing synchronous `CliRunner.invoke` invocations while routing shared helper utilities through the updated stream architecture.

---

## Edge Cases to Handle

1. **Empty Streams**: Invoking a command with empty stdout and stderr streams simultaneously.
2. **Custom/Non-Standard Streams**: Passing non-blocking file descriptors or custom stream objects lacking standard `fileno()` support to `StreamMixer.multiplex`.
3. **Callback Exceptions**: Handling exceptions raised inside user-supplied multiplex callback functions without corrupting underlying process streams.
4. **Sudden Termination**: Concurrent reading and writing on closed or half-closed pipes during sudden process termination.
5. **Mixed Encodings**: Mixing text and binary streams concurrently without raising codec or decode errors.

---

## Exact Error Messages
Your implementation must raise or report the exact error message strings specified below under the corresponding error conditions:

* When invalid or unsupported stream types are provided to `StreamMixer.multiplex`:
  ```python
  raise TypeError("StreamMixer multiplex error: invalid stream type provided")
  # (or ValueError, depending on stream validation; ensure the message substring matches exactly)
  ```
* When subprocess stream capture times out during `invoke_async`:
  ```python
  raise TimeoutError("CliRunner invoke_async failed: subprocess stream capture timeout")
  ```
* When an unhandled exception occurs inside a user-supplied callback during multiplexing:
  ```python
  # Raise or wrap such that the error message contains:
  "StreamMixer callback raised an unhandled exception during multiplexing"
  ```
