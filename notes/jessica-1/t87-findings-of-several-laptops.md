# t87: python -m log.findings --with reads other laptops' findings files and prints one table of labels and counts; the files are checked again and nothing of them is written here

## Built or measured

Task 8.3a in `PLAN.md`. 8.3b (which laptop runs the service and the sentinel, and how a findings file gets from one laptop to the others) is a person's and is not touched.

- `log/findings.py`: `uv run python -m log.findings --with sofia=<file> carlos=<file>` rebuilds this laptop's `findings.jsonl` as before, then prints one table over this laptop and the files named: per finding its ID, asset, technique, goal, hits over trials summed, the checks that were on at a hit, and per laptop its own hits over trials. A label is a short lower-case name; without one, the file's name is used. Without `--with` the command does what it did.
- Another laptop's file is treated as data from elsewhere: every label goes through `name` again, a count must be a whole number, hits may not exceed trials, the ID must look like an ID, and a line that fails is skipped and counted. A file over 5 MB, a line over 20,000 characters, a file that cannot be read, and a file that is byte for byte one already read (this laptop's own included) are named in one sentence and not counted. An ID that another file uses for a different asset, attack or goal is left out and counted.
- Nothing from another laptop's file is written to this laptop's `findings.jsonl`. The table is printed and kept nowhere.
- `proof/test_findings.py`: 4 new tests (20 in the file), on stand-in values.

To reproduce: `uv run pytest proof/test_findings.py`. The whole proof is 720 tests. No model, no spend.

## Result

On stand-ins: two laptops' findings of the same attack and goal merge into one row with each laptop's counts; a finding only others have is listed with who has it; a file with planted text in every label, in a field of its own, in a count and in the ID yields one row of labels and hashes and ten skipped lines, with none of the text in the output. No real findings file from a second laptop exists yet, so the table has only been seen on stand-ins and on an empty log.

## Does not show

- That the table is what the Defence lead needs during the arena; nobody has used it.
- Anything about how a file reaches another laptop (8.3b). The command reads a path it is given.
- That findings from two laptops are the same attack when they are not from the corpus or the benchmark: a hit of unknown origin is named after its log line, log IDs differ per laptop, so the same attack seen live on two laptops is two rows.
- That another laptop's counts are true. They are whatever its file says.

## Possible attacks

- A findings file is now an input. A file made by hand can claim any finding with any counts, and the table shows it beside real ones with only the label to tell them apart. The checks keep text out of the session and the table; they do not make a count true.
- A label that looks like a name passes: up to 80 characters of letters, digits and `_ . : + / -` reach the table and the session. That is the rule of the index since 5.1; with files from elsewhere it is now reachable by whoever can hand over a file.
- A crafted file can use a real finding's ID for a different goal before the real one is read: files are read in the order given and the first to use an ID keeps it, so the later, true one is left out (and counted as left out). This laptop's own findings are always read first.
- Many small valid lines (up to 5 MB) make a long table. Nothing caps the number of rows.
- If findings files are passed through the team channel or the repo, the place they are kept becomes a place to plant one.

## Still exposed

Each laptop's log and state still stay on it: this reads what is brought, and how it is brought is not decided (8.3b). Live hits of unknown origin do not merge across laptops. The line "over N laptop(s)" counts the files named, also one that could not be read. The command is not in `CLAUDE.md` "Commands" until this note is gathered.

## Decisions

- Confirmed by Jessica 2026-12-10: "ok to the choices", said of those listed for t67 to t83 in `DESIGN.md`, "The trial of 8.2" (the three tasks of 8.2, `from_thursday` kept, the three `ops/` files going to Sofia, the two trial changes to `CLAUDE.md`, and the choices of 8.2b).
- Confirmed by Jessica 2026-12-10: do 8.3 next.
- For Jessica to confirm, chosen in this task:
  - an option on the existing command (`--with`), not a new command or module;
  - labels given as `sofia=<file>`, and `this` for this laptop;
  - merging by finding ID, and leaving out an ID that two files use for different things;
  - sums of hits and trials across laptops in one column, with each laptop's own beside it;
  - nothing of another laptop's file written to disk here, and the table not saved;
  - the limits (5 MB a file, 20,000 characters a line, 50 places a finding);
  - no finding times in the table;
  - no way built to move a file between laptops, since that is 8.3b.

## For the shared files

- `PLAN.md`: tick 8.3a; 8.3 stays open for 8.3b. "Where we are": 8.3a is done (2026-12-10, t87); the proof is 720 tests; next is Jessica's to name, and 8.3b is hers.
- `CLAUDE.md`, "Commands", the line for `uv run python -m log.findings`: add "`--with <label>=<file> ...` also prints one table of this laptop's findings and other laptops' findings files, labels and counts only (seconds, no model; fine from a session: the files hold no payload and are checked again)". The proof count becomes 720 tests on 2026-12-10; without the team tests it is 628.
- `DESIGN.md`, "The findings index": other laptops' files are read as untrusted data and never written here; the choices above.
- `EXPOSURES.md`, "The findings index": the four parts above.
- `FINDINGS.md`: nothing measured; "Current truths" item 47 (each laptop's log and state stay on it) still holds.
- `REHEARSAL.md`: where it has her blank for who runs the sentinel and on which laptop, the findings of the other laptops can be read with `--with` once a file is brought over. `SETUP.md`: nothing.
