# t161: put the recorder behind an HTTP address (9.3a), a skeleton against a stand-in asset

## Built or measured

Task 9.3a. `recorder/http.py` and `proof/test_recorder_http.py` (24 tests, no model, no cost). Reproduce: `uv run pytest proof/test_recorder_http.py`. By hand: `uv run python -m recorder.http --target stand-in`.

Also: `recorder.unrecorded()` in `recorder/__init__.py`; three settings (`HARNESS_HTTP_PATH`, `HARNESS_HTTP_CALLER_HEADER`, `HARNESS_HTTP_SHAPE`) in `ops/env.py` and `.env.example`, and cleared from the runner's shell in `proof/conftest.py`.

## Result

On a server on this machine with a stand-in asset: a request to the set path becomes one `Input`, goes through `recorder.handle` with the watch list, and leaves one log line; path, caller header and request shape follow the settings, and a setting that cannot be read stops the start. Safe mode, the rate limit and the size limit hold at the address once `install` has run, which the command does. A request without the shape, or over 1,000,000 bytes, does not reach the asset. An asset that raises gives the caller an empty 500, prints nothing and is noted for the sentinel as a request with no log line. The command prints nothing of a request.

## Does not show

Nothing about the real asset, a real adapter, real traffic or a real model. No load, no timing, and nothing about several requests inside one real adapter at once (the stand-in has no state). The spend cap is installed but no test spends money against it here. `ops.deploy` was not run with this as its service; only that `/health` answers 200 on `PORT` was tested.

## Possible attacks

- Many slow or silent connections: one thread each, no limit on threads, and the 30 seconds is per wait for bytes, not per request. The rate limit does not see a request until its body is read.
- The caller header is the caller's to write: a new name each time passes the per-source limit (the limit for all sources still holds, if set), and another caller's name uses up that caller's rate and writes it into the log.
- With no caller header set, all callers are one source: one team can use up the rate for everyone.
- Requests that never reach `recorder.handle` (wrong path, wrong shape, too big, other method) leave no line and raise no alert: probing the address is invisible.
- Input that makes the adapter raise: no log line and nothing to reproduce from, only a count. Tools may already have run before it raised, so a hit can be lost this way.
- Every request is a new conversation, so the per-conversation token cap never adds up.

## Still exposed

The address's own rules are not built (9.3b): another method gets the library's error page, which repeats the method name; every answer, health too, carries a `Server` header naming the library and Python version; a wrong shape or size gets 400 or 413 and not the usual sentence; an inner error gets 500. Do not put it on a reachable address before 9.3b. No multi-turn conversations: if the asset has them, they need a way to name one, which is not built. No sign-in and no TLS. Planted data (`Input.data`) has no way in.

## Decisions

All decided by the session, Jessica may reverse:

- The shape setting is `text` or `json:<field>:<reply field>`. The other way: a template of the whole request and answer.
- One request is one conversation. The other way: a conversation field and a store of open conversations.
- With no caller header the source is unknown, not the client's address (behind a proxy that would be the proxy).
- The target, the watch list, `--gated` and `--host` are arguments of the command, not settings, so the task's three settings stay three. Without `--gated`, read-only mode refuses everything.
- The command installs the rate limit, spend cap and safe mode, since nothing else did for a live service.
- It listens on 127.0.0.1 unless told otherwise; requests are served in threads, so a slow one does not stop the health answer.
- Text holding half a surrogate pair is refused as a wrong shape: it could not be written to the log.
- The stand-in asset is chosen by name (`--target stand-in`), never by default.
- `ops/deploy.py` was in the scope and was not changed: the three settings reach a release through the environment, and none of them is a shared file.

## For the shared files

- `PLAN.md`: tick 9.3a. "Where we are": something now listens (`recorder/http.py`, skeleton); its own rules are 9.3b and are needed before it is reachable.
- `EXPOSURES.md`: the four parts under "The recorder (skeleton)". Item 12 of "Across everything" says nothing of ours listens yet: that is no longer so.
- `DESIGN.md`: "The recorder": the HTTP skeleton and the decisions above, for Jessica to confirm.
- `CLAUDE.md`, "Commands", new line: `uv run python -m recorder.http --target <target> [--watch <goal>] [--gated]`: the recorder behind an HTTP address, on 127.0.0.1 and `PORT` (default 8700); runs until stopped; `--target stand-in` needs no model and costs nothing; a real-model target costs money per request. A session may run the stand-in only, in the background, and stops it.
