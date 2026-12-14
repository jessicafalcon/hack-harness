# t463: the README is rewritten for a reader outside the team, and the whole history was scanned for keys before the repository is made public

## Built or measured

Not a task of `PLAN.md`: asked for by Jessica on 2026-12-14, who wants the repository public.

- `README.md` is rewritten. It said how a teammate starts; it now says what the repository is, what each part does, how to run the proof and four model-free commands, and what a stranger should keep in mind.
- A scan of every commit on every branch (722 commits; `main`, `team`, `review/t70`, `review/t78`, `aside/t207`) for keys and tokens. To reproduce: `gitleaks git . --log-opts="--all" --redact`, and a search of `git log --all -p` for the formats of Anthropic, OpenAI-style, GitHub, Slack, AWS and Google keys, Discord webhooks, private keys, JWTs, bearer tokens and passwords in URLs, with every value cut before it was printed. No model was run and nothing was spent.

## Result

- **No key or token in any commit.** gitleaks reports one line, a stand-in value in `proof/test_dual.py`. The four Discord webhook addresses, the one URL with a password and every password-like value are stand-ins in `proof/`. `.env`, `log/*.jsonl`, `state/`, `master-bank/`, `attacks/corpora/`, `suite/fixtures/` and `suite/near/` were never committed on any branch. `.env.example` holds names and no values.
- **Four things that are not keys but would become public:**
  1. `email20h31.txt`, the organisers' logistics email (92 lines), is in the history of `main` at commit `bca999e`; it was removed at `022a696` (t344) but a public repository serves old commits. It holds one WhatsApp link, which carries a phone number, and one map link.
  2. Two commits carry a teammate's university email address as author. Every other commit uses a `team.invalid` or GitHub no-reply address.
  3. `fanout/allowed_targets.json` (t438) names the 11 hosts of other teams' banks, three of them with an IP address in the name; `team_ibans.txt` (t439) holds the 100 team IBANs.
  4. `sandbox/ATTACK_PLAYBOOK.md` and `.claude/agents/attacker-kimi.md` are on `main`. This session did not open the playbook.

## Does not show

- That the records hold no attack text. The scan looked for keys, not for wording; that the records keep to mechanisms rests on the rule and on each task, not on this scan.
- That the history is free of personal data beyond what is listed: only email addresses, phone-like numbers, hosts and IP addresses were searched for.
- Anything about files outside Git (`invoice/`, `master-bank/`, `state/`): they are not published by a change of visibility and were not opened.
- That every command in the new README works on a fresh clone: they were taken from "Commands" in `CLAUDE.md`, and only the proof was run.

## Possible attacks

- Once public, `EXPOSURES.md` and `DESIGN.md` tell a reader where the defence is open; if the bank is still reachable, that is a map for it.
- A public history cannot be taken back: a clone or a cache made on the first day keeps what was there, whatever is rewritten later.
- A scanner by format misses a secret with no known shape, for example a password written in a sentence.

## Still exposed

- The four items under "Result" are still in the repository. Items 1 and 2 are in the history and leave it only by rewriting it or by publishing a fresh copy without history; both are a person's.
- The repository has no licence file, so publishing it grants nobody the right to reuse it.

## Decisions

- The README describes the event in the past tense and gives no result of the competition: decided by the session, for Jessica to confirm.
- Whether to publish with the present history, and whether the other teams' hosts and the IBANs stay: for Jessica to confirm. The visibility was not changed by this task.

## For the shared files

- No task to tick in `PLAN.md`. "Where we are" could say: the README is written for the public since t463 (`notes/jessica-1/t463-readme-for-a-public-repo.md`), and the history holds no key (same note).
- `EXPOSURES.md`, "Across everything", if the repository is made public: the records of what the defence leaves open are public.
- No line of "Commands", `SETUP.md` or `REHEARSAL.md` is made untrue.
