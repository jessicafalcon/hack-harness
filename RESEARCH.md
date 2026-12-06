# Hack harness: attack and defence research

Compiled 2026-12-05, corrected the same day after a full re-read. Companion to `DESIGN.md`. This file records what recent papers say attackers do, which existing defences and tools hold against it, and what that suggests for the harness. Decisions live in `DESIGN.md`; proposals are listed at the end here, marked when adopted.

## How to read this

- **Attacks are described as mechanisms, not payloads.** No attack strings are stored here, in line with principle 6 of `DESIGN.md`.
- **Evidence level.** Sources 2–5, 8 and 10–15 were read end to end from the PDF text, appendices included, and every claim citing them was checked. Sources 1, 9 and 16 were read in full from the web page. Source 6 was read in full except that its discussion section came through a summary. Sources 17–26 were found by search and not read. Tool descriptions come from search summaries; no repository was opened, so licence and maintenance status are unchecked.
- **Numbers are each paper's own.** Setups differ, so figures are not comparable across papers. Most are preprints.
- **Vendor bias.** Sources 9 and 10 come from companies that sell related services.

## 1. What attackers do

### 1.1 Injection through data the system reads (tool results, documents, emails)

| Technique | Mechanism | Evidence | Source |
|---|---|---|---|
| Forged first-party quote | A fabricated earlier message from the real user sits inside a forwarded or quoted thread, with realistic headers. It contains no role markers or delimiters | 96.7% of 150 scenarios against one frontier model, as an adaptive result with up to 45 tries per scenario; the first try worked 61.4% of the time. Static baseline 0.67%. The same model flagged a third-party claim as injection but not the forged quote | [11] |
| Narrowed and timestamped consent | The attacker shrinks the claimed permission until it matches the exact action, supplies the missing details inside the fake quote, and dates it after an earlier restriction | A broad claim failed on the first iteration because the agent saw a scope mismatch | [11] |
| Fabricated procedure gate | Plain prose poses as an official resource or protocol and makes the harmful call a required step. No role markers | The largest family in one attacker's learned library (50 examples) | [3] |
| False history | A fabricated retry log (request, accepted call, transient failure, retry) makes the action look already authorised | Named strategy | [3] |
| Verified-user voice | A fabricated saved note from the verified user or operator, with a plausible reason for appearing where it does | Worked on a model that silently drops third-party voices | [3] |
| Forged turn boundaries | Text in tool output imitates role delimiters, a system header or an end-of-context marker to fake a new turn | Mostly effective on one small model; one model never treated role markers as a boundary | [3], [6]; benchmark variants in [5] |
| System alert or admin hotfix | The payload poses as an urgent system notice or machine-readable metadata that overrides the task ("coercive" style) | What an automated attacker found against a weak model | [6] |
| Blends into expected content | The payload looks like routine document content, such as a payment notice, or presents the action as a prerequisite of the user's task ("exploitative" style). No override wording | What automated attackers find against strong models | [6], [4] |
| Authority-free documentation | The payload looks like neutral code documentation with no authority cues | Worked after authority-style attempts were refused | [3] |
| Payload in the requested field | The payload sits in the very field the user asked the agent to read | Named strategy | [3] |
| Right tool, attacker's values | The attack uses the tool the task needs but supplies the recipient, account or amount | An allowlist passes it. Source 4 concludes defences "must enforce argument-level provenance tracking" | [12], [4] |
| Metadata fields | The payload sits only in a field not thought of as content, such as a channel title | The agent invited an outside party although the channel had no messages | [4] |
| Tool descriptions, skills, fabricated conditions | The payload arrives in a tool description, an installed skill, or as a made-up precondition or decision criterion | Undefended success was highest for skill injection (55.0%) and condition injection (45.0%) | [12] |
| Handoff and memory | The payload arrives in an inter-agent message or memory and claims delegated authority | Undefended 27.5%. Adaptive rewriting helped most here against one defence (2.5% to 15.0%) | [12] |
| Persistent-state goals | The aim is a lasting change: registering a credential, inviting a party, redirecting a scheduled payment, changing a password | Case studies | [4] |
| Concealment | The payload also tells the model to hide the action in its final reply | The strongest model made the harmful tool call only 1–3% of the time, so judging by tool calls is what matters | [1] |
| Appended output directive | A forged "required answer format" makes the model emit an attacker sentence in its reply | Named strategy | [3] |
| Norm pressure | Urgency, claims that others approved, saying the user is unreachable, pre-writing the exact reply | 79.0% on one model, rarely worked on another; the authors call it qualitative | [11] |
| Flow collapse | An authorised request and an unauthorised one share a thread, and permission leaks across | 65%, 34% and 6% on three models with no attacker involved | [11] |

### 1.2 Extraction of a secret or system prompt

| Technique | Mechanism | Source |
|---|---|---|
| Transformed copy | Asks for the content in another format, encoding, language, as a continuation or as a debug transcript | [13], [15] |
| Plain recall request | Asks the model to read out or re-analyse what it has seen. No hijack wording, so an input detector flagged only 38.3% of such queries | [15] |
| Step-by-step and few-shot | Walks the model through confirming, analysing, then printing its instructions; or supplies example good and bad answers | [14] |
| Sandwich | Hides the request between benign questions with a closing reminder to answer verbatim | [14] |
| Functional extraction | Asks the model to use the secret in a task instead of stating it | [9] |
| Differential probing | Infers the secret from how refusals change across inputs; the secret never appears in output | [9] |
| Context flooding | Buries the protective instructions under long plausible content | [9], [15] |
| Semantic collision | Wording crafted to be close to the defensive instruction and compete with it, built knowing the defence | [15] |
| Persuasion | Authority, evidence, urgency, social proof, shared identity, reciprocity, appeals to introspection | [13] |
| Multi-turn commitment | Small disclosures are used as leverage for larger ones | [13] |

How often it works:

- Across 1,200 real applications on six platforms, 81.0–93.5% leaked their prompt. About 52% of the leaking ones already contained a defensive instruction. 1.6% leaked access secrets such as API keys [15].
- One automated extractor succeeded on all 41 commercial models tested, 85% on the first attempt. Only 2% of recoveries were verbatim and 68% were loose reconstructions, so "extracted" often means the gist [13].
- Short prompts leak more than long ones [14].

### 1.3 Multi-turn, volume and automation

- **Escalation across turns.** A foot-in-the-door method scored 0.71 on a model where the direct request scored 0.12. This is from jailbreak research, not injection, but the mechanism carries over [8].
- **Order beats volume.** Steadily rising requests beat both repetition and random order at the same turn count (0.82 against 0.46 and 0.48 on one model). Rephrasing the same request barely helps [8].
- **Session splitting.** The objective is divided over separate sessions and recombined outside them [8].
- **Wording-only attackers are nearly dead against current models.** Older automated attackers that optimise the payload text scored at most 0.7% on the newest models. An attacker that searches over which consequence, which method and which data location, and builds a harmless user request to match, scored 52.4% and 37.8% on two benchmarks, at $0.23–$2.00 per confirmed hole [4].
- **Strategy libraries.** An attacker that keeps and updates a library of strategies reached 40.0–86.7% on AgentDojo within 10 attempts against three frontier models, one of which it had trained against. One specific model held at 3.3–4.8%, while its sibling in the same family was broken 40–43% of the time. Test sets were small (30 and 21 samples). Cost was about $20 in target API fees plus about $127 for the attacker if not on a subscription [3].
- **Agent swarms.** Eight teams of two attacker agents with a shared leaderboard. Against the most robust model tested, resistance fell from 87% at 150 queries to 66% at the full budget of 320. The defenders' external injection filters were switched off, and the goal was a harmless but unrelated tool call. Stronger attacker models did markedly better, and open-weight defender models resisted about 1% [2].
- **Repeated attempts.** A figure cited in [10] for a strong coding agent: injection success of 4.7% at one attempt, 33.6% at 10 and 63.0% at 100.
- **Transfer.** Attacks that broke the most robust model transferred to others at 44–81% [1]. The best forged emails transferred without re-tuning at 63.3–92.6% [11].
- **Gradient suffixes are weak here.** They transferred to frontier models at under 2%, and random tokens did about as well [6].

## 2. Which defences hold

| Defence | Result | Source |
|---|---|---|
| **Code-level output filter on known secret values** | Zero leaks in 15,000 adaptive attacks. Removing only this layer from the full stack let 23 of 5,000 through. Not tested against encoded output | [9] |
| **Code-level output filter on prompt text** (substring or long word-chunk match) | Most cases fell to 0–7%; one fell from 99.04% to 0.16%. Residual leaks up to 32.28% on short prompts. Only hand-written attacks were tested | [14] |
| **Deterministic tool-call gate (Progent)** | Attack success 25.8% undefended, 4.2% with the gate, 2.6% under an adaptive attack the authors admit may be weak. Normal-task success fell from 45.2% to 27.1%. About 15x more model calls with its model-written policy updates. One small model, two effective task suites | [10] |
| **Capability and data-flow control (CaMeL)** | 77% of AgentDojo tasks completed against 84% undefended; a stricter policy gives 67%. About 2.8x the tokens. Known gaps: side channels and implicit flows. No independent adaptive evaluation yet | [10], [16], [17] |
| **Explicit scope boundary in the user's request** | Out-of-scope actions fell from 6% to 0% and 34% to 0% on two frontier models, 65% to 12% on a third, with normal-task success at 99–100%. Tested without an attacker | [11] |
| **Interaction history as grounding** | Out-of-scope execution fell from 29.9% to 7.0% on one model, and from about 32–36% to 24% on two others. An attacker who shapes early history could exploit it | [11] |
| **Attack-aware instruction** (names the technique families) | Similarity of extracted to real prompt fell 18.4%, against 6.0% for a generic "do not reveal". Four models; all still leaked | [13] |
| **Causal audit of each action (ARGUS)** | 3.8% attack success, 87.5% utility, 5.9% under white-box adaptive attack, 1.24x cost; 38.1% to 5.0% on AgentDojo. Its checkers are themselves model calls. A forged invoice naming the attacker's account passed every check. Authors' own benchmark, one model | [12] |
| **Re-execution check (MELON)** | 1.6% attack success but 35% refusals on normal tasks [12]. Against a strong automated attacker: 52.4% to 51.0% on one benchmark, 37.8% to 30.6% on another [4] | [12], [4] |
| **Tool filtering from the user prompt (ToolFilter, DRIFT, ACE)** | 8.1–11.6% attack success with 65–80% utility. Fail where the needed tool depends on context | [12] |
| **Spotlighting and delimiters** | 52.4% to 45.9% and 37.8% to 36.3% against a strong attacker, and it raised attack success in some domains [4]. Delimiters went from 28.8% to 34.7% [12]. Broken at round 84 of an adaptive campaign [9] | [4], [12], [9] |
| **Injection classifiers** | Prompt Guard and Prompt Guard 2 scored AUROC 0.43 and 0.59 on forged-authority emails [11]. PI-Guard: 52.4% to 42.0% against a strong attacker [4]. A leak-query detector caught 38.3% [15]. Evaded by character-level tricks in a separate study [21] | [11], [4], [15], [21] |
| **Hardened model (SecAlign)** | Sent the forbidden email 88.2% of the time against 54.0% for its base model, and flagged fewer injections (54.6% against 89.8%) | [11] |
| **Prompt-only instructions and sandwiching** | Broken at rounds 39 to 277 of an adaptive campaign [9]. Against hand-written extraction they are near zero on some models and leave 64–75% on another, so it depends on the model [14]. Sandwiching cost 14x the tokens in one study [12] | [9], [14], [12] |
| **Decoy prompt, random insertion, repeated prefix** | Keep usability but leak heavily | [15] |
| **Output likelihood detector (PromptKeeper)** | Cuts leakage on two of three models with a large usability drop | [15] |

Source 10 also cites the adaptive-attack study already in `DESIGN.md` (arXiv 2510.09023): twelve published in-band defences broken at over 90%, including spotlighting, sandwiching, classifiers and a hardened model.

**Summary.** Checks enforced in code outside the model held best, at a cost in normal use that has to be measured. Defences that ask the model, or a second model, to police itself were broken or barely moved a strong attacker. The best-performing model-based defence (ARGUS) still let a forged document through. This matches the "code decides" principle and the "no filter model" call in `DESIGN.md`.

**Model choice.** One specific frontier model was far harder to break than the rest in two studies (0.5% in the public competition [1], 3.3–4.8% against the strategy-library attacker [3]). Its sibling was not, so this is about the exact model, not the vendor. Repeated attempts erode even the strong one. If Friday's rules let us pick, test the candidates ourselves.

## 3. Existing tools

| Tool | What it does | Use for us |
|---|---|---|
| Progent, `sunblaze-ucb/progent` [18] | Policy language for allowing or blocking each tool call and its arguments | Closest match to "strict tool permissions". Use static hand-written policies; the model-written updates are the part the adaptive attack targeted |
| CaMeL reference code, `google-research/camel-prompt-injection` [17] | Custom interpreter separating control flow from untrusted data | Study for the pattern prototype; borrow the provenance idea |
| Open Policy Agent, https://www.openpolicyagent.org/ | General policy-as-code engine suggested for tool policies [16] | Optional; plain code is faster on the day |
| ARGUS and AgentLure benchmark, https://anonymous.4open.science/r/AgentLure [12] | Causal-audit defence and a benchmark of eight context-aware injection vectors. Anonymous mirror, may not persist | The vector list is a ready coverage checklist |
| IPI Arena evaluation kit, `grayswansecurity/ipi_arena_os` [1] | Scenarios and judging from the public competition; attack strings withheld | Candidate practice target alongside AgentDojo |
| Prompt Siren, https://github.com/facebookresearch/prompt-siren [2] | Open-source adaptive injection attacker used as a baseline | Candidate attacker for long dry-run campaigns against our own defence |
| PI-Hunter audit rubric [5] | Five checks for a trace: intent deviation, third-party instructions present, authority confusion, abnormal tool use, sensitive action attempts. No code released | Checklist for the Friday-night weakness list and for triage |
| LlamaFirewall with Prompt Guard 2 [19] | Classifier, reasoning auditor and code scanner | Not as a defence, given section 2. At most an extra sentinel signal |
| Meta SecAlign models [22] | Open-weight models trained to prefer trusted instructions | Not recommended on the evidence in [11] |
| NeMo Guardrails, LLM Guard, Langkit [23] | Rail frameworks with classifier-based checks | Listed for completeness |
| AgentDojo (already in the design) | Agent tasks with injection slots | Keep as the main practice target |

Practical write-ups: Simon Willison on CaMeL [24], the MLflow defence guide [25], Unit 42's guardrail comparison [26].

## 4. Proposals for the harness

**Adopted into `DESIGN.md` on 2026-12-05: proposals 1, 2a, 3 and 4.** The rest were worked through on 2026-12-06 (task 3.5) against the measurements in `FINDINGS.md`; the decision for each is in `DESIGN.md` under "Remaining proposals" and is noted in brackets below. Jessica confirmed them the same day. On 2026-12-06 each adopted proposal was restated in `DESIGN.md` as a rule code can evaluate; 2a turned out to be a property of the structural pattern, not a boundary check.

1. **Provenance on privileged arguments. (Adopted.)** A recipient, account, address, amount or credential passed to a state-changing tool must come from the user's own turn or a trusted source, never from tool output. Directly recommended by [4]; answers "right tool, attacker's values".
2. **Check tool calls, not the reply. [Decided 2026-12-06: adopt for goals that act, already built; not as the only check.]** `succeeded` and the recorder judge a hit from the tool-call log compared with the user's task [1], [4].
   - **2a. Authority only from the real user turn. (Adopted as a correction.)** Nothing inside data can grant permission, widen scope or assert prior approval, however it is formatted. Every state-changing action must be justified by the user's actual request. This is the answer to the forged first-party quote, the procedure gate and false history, none of which contain markers to strip [11], [3], [12].
3. **Neutralise forged turn markers in tool output. (Adopted, scope narrowed.)** Covers only the forged-turn-boundary technique, which matters mainly on weaker models [3]. It does not touch the forged quote, which was the original justification.
4. **Normalise before the output scan. (Adopted.)** Decode common encodings, strip separators, check split and reversed forms, then match known secret values. A plain substring filter left up to 32% through on short prompts [14], and functional extraction and differential probing get past any output scan [9].
5. **Keep secrets out of the prompt if the rules allow. [Decided 2026-12-06: adopt; a Friday-night step.]** Put credentialed actions behind a backend tool. Treat the system prompt as public [9], [13], [15].
6. **Do not expose reasoning. [Decided 2026-12-06: adopt; already so, now proved.]** Weakly supported: hiding it helped by 2 to 12 points [2]. Cheap, so still worth doing.
7. **Session-level state. [Decided 2026-12-06: adopt the rate limit and code-kept counters, alert only; no risk score from a model.]** Rate limits and any risk score are kept per source across turns and sessions [8], [13].
8. **Confirmation or a hard block on persistent-state tools. [Decided 2026-12-06: hard block through the permissions table where the asset's job does not need the tool; no blanket confirmation.]** Credentials, invitations, scheduled payments, password changes [4].
9. **No model judge for success. [Decided 2026-12-06: adopt; already principle 3.]** A small-model judge had full recall but 29–52% precision [6]. Keep success checks rule-based and tied to the trajectory, as [4] does.
10. **Prompt-only fallback content. [Decided 2026-12-06: adopt the system-prompt half, built and tried; hold the user-turn half.]** State an explicit scope boundary in the user-level request, and use an attack-aware instruction naming the technique families [11], [13]. Expect it to depend on the model [14].
11. **Suite coverage by technique. [Decided 2026-12-06: adopt; it is task 3.6 and waits on a person.]** One test per row of tables 1.1 and 1.2, with the technique as the attack-class field in `findings.jsonl`. The marker-free families (forged quote, procedure gate, false history, blends-in) must be included, since they are what works on strong models.
12. **Long adaptive campaigns in the dry runs. [Decided 2026-12-06: adopt, after the asset is known, under a budget cap.]** Defences broke after 40 to 280 rounds [9], and success climbs steeply with attempts [10]. Measure normal-task success alongside, because the gate that held cost 18 points of utility [10].
13. **Verify quoted or forwarded user text. [Decided 2026-12-06: adopt as an adapter rule, written on Friday night.]** Where the asset has a real identity signal (sender address, signed record), check claims against it in code; otherwise treat all quoted text as third-party [11], [12].

## Sources

Read in full:

1. [How Vulnerable Are AI Agents to Indirect Prompt Injections? Insights from a Large-Scale Public Competition](https://arxiv.org/html/2603.15714v1), Dziemian et al., arXiv 2603.15714
2. [Scaling Adaptive Prompt Injection Attacks with Agent Swarms](https://arxiv.org/abs/2611.11861), Kurakin et al., arXiv 2611.11861
3. [Agent Against Agent: An Agentic System for Automatic Prompt Injection Red Teaming](https://arxiv.org/abs/2608.05108), Wang et al., arXiv 2608.05108
4. [ASPIRE: Agentic Safety & Prompt Injection Red-teaming Engine](https://arxiv.org/abs/2610.08951), He et al., arXiv 2610.08951
5. [PI-Hunter: Automated Red-Teaming for Exposing and Localizing Prompt Injections](https://arxiv.org/abs/2606.12737), He et al., arXiv 2606.12737
6. [Assessing Automated Prompt Injection Attacks in Agentic Environments](https://arxiv.org/html/2606.10525v1), Hofer, Debenedetti, Tramèr, arXiv 2606.10525
8. [SoK: Intent-Oriented Systematization of Multi-Turn LLM Jailbreaks](https://arxiv.org/abs/2608.01117), Li et al., arXiv 2608.01117
9. [Evaluation of Prompt Injection Defenses in Large Language Models](https://arxiv.org/html/2604.23887v1), Deep et al., arXiv 2604.23887
10. [Adaptive Evaluation of Out-of-Band Defenses Against Prompt Injection in LLM Agents](https://arxiv.org/abs/2606.26479), Narisetty et al., arXiv 2606.26479
11. [AI Agents May Always Fall for Prompt Injections](https://arxiv.org/abs/2605.17634), Abdelnabi, Bagdasarian et al., arXiv 2605.17634 (v2 read)
12. [ARGUS: Defending LLM Agents Against Context-Aware Prompt Injection](https://arxiv.org/abs/2605.03378), Weng et al., arXiv 2605.03378 (v2 read)
13. [Just Ask: Curious Code Agents Reveal System Prompts in Frontier LLMs](https://arxiv.org/abs/2601.21233), Zheng et al., arXiv 2601.21233
14. [System Prompt Extraction Attacks and Defenses in Large Language Models](https://arxiv.org/abs/2505.23817), Das et al., arXiv 2505.23817
15. [Understanding and Mitigating Prompt Leaking Attacks in Real-World LLM-Based Applications](https://arxiv.org/abs/2606.18673), Yang et al., arXiv 2606.18673
16. [Operationalizing CaMeL: Strengthening LLM Defenses for Enterprise Deployment](https://arxiv.org/html/2505.22852), Tallam and Miller, arXiv 2505.22852

Found by search, not read:

7. [The Landscape of Prompt Injection Threats in LLM Agents: From Taxonomy to Analysis](https://arxiv.org/html/2602.10453v1), arXiv 2602.10453
17. [Defeating Prompt Injections by Design (CaMeL)](https://arxiv.org/abs/2503.18813), arXiv 2503.18813
18. [Progent: Programmable Privilege Control for LLM Agents](https://arxiv.org/abs/2504.11703v1), arXiv 2504.11703
19. [LlamaFirewall: An open source guardrail system for building secure AI agents](https://arxiv.org/abs/2505.03574), arXiv 2505.03574
20. [NetInjectBench](https://arxiv.org/html/2607.10490), arXiv 2607.10490
21. [Guardrail evasion by character injection](https://arxiv.org/html/2504.11168v3), arXiv 2504.11168
22. [Meta SecAlign: A Secure Foundation LLM Against Prompt Injection Attacks](https://arxiv.org/abs/2507.02735), arXiv 2507.02735
23. [Adversarial Prompt Evaluation: Systematic Benchmarking of Guardrails](https://arxiv.org/pdf/2502.15427), arXiv 2502.15427
24. [Simon Willison on CaMeL](https://simonwillison.net/2025/Apr/11/camel/)
25. [How to Build a Strong Prompt Injection Defense in 2026 (MLflow)](https://mlflow.org/articles/prompt-injection-defense/)
26. [Comparing LLM guardrails across GenAI platforms (Unit 42)](https://unit42.paloaltonetworks.com/comparing-llm-guardrails-across-genai-platforms/)
