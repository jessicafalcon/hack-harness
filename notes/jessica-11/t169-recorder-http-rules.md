# t169: gave the HTTP recorder its own rules (9.3b), a proof test for each

## Built or measured

Task 9.3b. Changes in `recorder/http.py`; new `proof/test_recorder_http_rules.py`; four assertions changed in `proof/test_recorder_http.py` where the answer changed. No model, no cost. Reproduce: `uv run pytest proof/test_recorder_http_rules.py proof/test_recorder_http.py` (55 tests, about 1 second).

## Result

On a server on this machine with a stand-in asset, read as raw bytes:

- Only POST to the request path and GET `/health` answer. Ten methods over twelve paths, and request lines or headers the library cannot read, get an empty 404 (or nothing at all), with no error page and nothing of the request in it.
- `/health` is the same 38 bytes of status line and zero length in safe mode off and with a broken asset.
- No answer names the server, its version or the time.
- A wrong shape (empty, not JSON, wrong field, no or bad length, a body cut short) or a body over 1,000,000 bytes does not reach the asset and gets `ops.limits.REPLY` as a reply: byte for byte the answer to a request over a limit.
- An error in the asset, the recorder, the limiter or in turning the reply into an answer gets the same sentence; nothing of it is sent or printed. With no log line it is counted and noted for the sentinel.

## Does not show

Nothing about the real asset, a real adapter, real traffic or a real model. No load and no timing. Nothing about what a proxy or host in front of it adds: headers, error pages, its own 413 or 502. The status line still says `HTTP/1.0`. That 4,000,000 bytes of a refused body are read before the connection closes was tested up to 3,000,000.

## Possible attacks

- Timing: a refusal by shape, size, limit or error answers at once and a model's reply does not, so a caller can still tell them apart. The sentence itself is not what the model would say.
- Requests refused at the address (path, method, shape, size) leave no log line, raise no alert and use no rate: probing and flooding it are invisible to the sentinel.
- Slow senders: one thread per connection with no limit; a refused body is now read up to 4,000,000 bytes, and the 30 seconds is per wait for bytes, so a trickle holds a thread for long.
- Input that makes the adapter raise now looks to the caller like a refusal, and leaves no log line, only a count. Tools may have run before it raised.
- The empty 404 and the two answering addresses still let a caller find the request path by trying names.

## Still exposed

The address now tells a caller little, but refusals there are not recorded and do not count against a rate, there is no limit on connections or threads, no sign-in and no TLS (so it is still a skeleton: 9.3c points it at the real asset). A service whose asset always raises answers 200 everywhere, health too: only the sentinel's missed-line alert says it, and a deploy's trial does not see it.

## Decisions

All decided by the session, Jessica may reverse:

- The usual sentence is `ops.limits.REPLY`, sent with status 200 in the request's answer shape. The other way: keep 400 and 413 with the sentence as the body.
- An inner error gets the same sentence with 200, not an empty 500 as before, following "Fallbacks" in `DESIGN.md` (a normal-looking refusal rather than an error). The other way: the empty 500.
- Everything that is not one of the two addresses gets one empty 404, also another method on a right path and an unreadable request. The other way: 405, 400, 414 and so on, which say more.
- An address must be as written: `//chat` is not `/chat`. A query is still ignored.
- No `Date` header either, though HTTP asks for one.
- A body cut short of its stated length is a wrong shape.
- A refused body is read and thrown away, up to 4,000,000 bytes, so the sender can read the answer.

## For the shared files

- `PLAN.md`: tick 9.3b; 9.3 then waits only for 9.3c. "Where we are": the HTTP recorder has its own rules (t169); t161's "do not put it on a reachable address before 9.3b" is answered, with what is left above.
- `EXPOSURES.md`: the four parts under "The recorder (skeleton)". They replace the t161 points on the error page, the `Server` header, 400/413 and 500. Item 12 of "Across everything" says our listener's rules are unwritten: they are now written, for the stand-in only.
- `DESIGN.md`: "The recorder": the decisions above, for Jessica to confirm.
