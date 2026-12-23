# Evaluation: routing, measured

What the [README](../README.md) summarises, in full: the method, every table and what each run taught.

## Evaluation: is "auto" worth it?

`evals/tasks.jsonl` holds 24 tasks, 12 simple and 12 complex (multi-step arithmetic, structured
extraction, rules, constraints). Each has a difficulty label assigned by a person and a
**deterministic answer check**, so no model grades another model and scores are reproducible.
The evaluation runs every task through four strategies (always strong, always fast, always
local, and `auto`) and reports pass rate, cost, latency and the models used:

```bash
llmgw eval evals/tasks.jsonl --config gateway.json --recordings evals/recordings --out evals/results
```

The first run records every model answer (including failures). After that, the same evaluation
replays offline, identically and for free, and CI runs it on every push.

### Results (live run, October 2026)

Claude Sonnet 5 as the strong model, Claude Haiku 4.5 as the fast one, Llama 3.1 8B through
Ollama on a laptop as the local one. CI replays this run on every push.

| Strategy | Pass rate | Cost (USD) | Cost vs strong | Avg latency | Models used |
|---|---|---|---|---|---|
| strong | 19/24 (79%) | 0.0124 | 100% | 1183 ms | claude-strong ×24 |
| fast | 20/24 (83%) | 0.0046 | 37% | 875 ms | claude-fast ×24 |
| local | 19/24 (79%) | 0.0000 | 0% | 18545 ms | local ×24 |
| auto | **24/24 (100%)** | 0.0102 | 83% | 1012 ms | claude-fast ×14, claude-strong ×10 |

**Router agreement with human labels: 22 of 24** (all 12 simple tasks routed to the fast tier;
10 of 12 complex tasks to the strong tier). The two complex tasks routed to the fast tier were
ones it passes anyway.

What this shows:

- **Routing beat every single model.** The strong model's five misses are all on simple tasks,
  and all format: it wrapped one-word answers in bold or added an explanation where the prompt
  asked for one word. The checks are strict on purpose, because a program reading "Lisbon"
  breaks on "\*\*Lisbon\*\*". The fast model follows terse instructions well but fails four
  complex tasks: one arithmetic error, and three where it ignored the requested output format or
  length. Sending each task to the tier that suits it passed all 24, at 17% less than always using
  the strong model.
- **The local model is viable for some work, at a price in time.** It passed as many tasks as
  the strong model at zero API cost, but took 18 seconds per answer on a laptop CPU. On a GPU
  server that gap closes; for sensitive teams it is already the right default.
- **Twenty-four tasks is a small set.** These results are directional, not a benchmark: they
  show the method and where each model fails. The set grows with the cases that matter to the
  teams using the gateway.

## Judged routing

The rules miss hard tasks that look simple: short prompts with no reasoning words. Router mode
`judged` asks a **local** model instead, as a bounded judgment: it answers `simple` or
`complex` with a confidence, and nothing else counts.

```json
"router": {"mode": "judged", "judge_model": "local", "min_confidence": 0.7}
```

- **Anything outside the two answers is no decision.** An invalid reply, a confidence below
  `min_confidence` or a failed call leaves it to the rules, and the route reason says which
  ("judge unsure (complex, 0.55), rules used").
- **The judge is local, by configuration.** It reads every `auto` request before the data policy
  has chosen a route, so an external judge is refused at startup. Local-only teams are not
  judged: every route is local anyway.
- **The data policy comes after the judgment.** A prompt that talks the judge into "complex" can
  raise the cost of its own answer; it cannot change where the request may go.
- **Its cost is counted.** A priced local model's judge tokens are added to the request's cost.

Measure it on the same tasks before turning it on:

```bash
llmgw eval evals/tasks.jsonl --config gateway.json --strategies auto \
  --router judged --judge-model local --recordings evals/recordings --out evals/results-judged
```

The report gives the auto strategy's pass rate, cost and latency, and its agreement with the
human labels, next to the rules.

### Results (live runs, October 2026): the rules stay the default

Llama 3.1 8B, then Mistral's Ministral 3 8B, through Ollama on a laptop CPU as the judge; the
answers come from the same recorded Claude Haiku 4.5 and Sonnet 5 runs as the table above.
`evals/results-judged/eval.md` and `evals/results-judged-ministral-3-8b/eval.md` have the reports;
CI replays both.

| Router for auto | Pass rate | Cost (USD) | Agreement with human labels | Models used |
|---|---|---|---|---|
| rules | **24/24** | 0.0102 | **22/24** | claude-fast ×14, claude-strong ×10 |
| judged by Llama 3.1 8B | 21/24 | 0.0049 | 14/24 | claude-fast ×22, claude-strong ×2 |
| judged by Ministral 3 8B | 22/24 | 0.0084 | 17/24 | claude-fast ×19, claude-strong ×5 |

- **The judge called almost everything simple, and was sure of it.** 22 of 24 tasks were judged
  `simple`, every one with confidence 0.9 or 1.0, including 10 of the 12 complex tasks. Only
  one complex task was judged `complex`. The confidence threshold (0.7) never came into play:
  every judgment cleared it. This is the failure P7 warns about, a valid value that is wrong with
  high confidence, and a stated confidence that carries no information.
- **The closed answer set caught the one malformed reply.** On one complex task the judge
  answered twice in one reply (`simple`, then `complex`); that counted as no decision and the
  rules routed it to the strong tier, which is one of the two strong routes above.
- **Ministral judged better than Llama, with the same blind spot.** It called 19 of 24 tasks
  `simple`, seven of the twelve complex tasks among them, every judgment with confidence 0.95
  to 1.0. Its four `complex` calls were all right, and one reply that gave two answers counted as
  no decision and went to the rules. Of the seven hard tasks it sent to the fast tier, two
  failed (c03 and c09), so it passed 22 of 24 at 82% of the rules' cost.
- **Cheaper, and wrong where it matters.** Half the cost of the rules, because hard tasks went to
  the fast model, which failed three of them (an arithmetic answer, and two that ignored the
  requested format). A router that saves money by sending hard work to a weaker model is not
  saving money.
- **An upgrade-only judge would add nothing here.** Letting the judge only move a request up a
  tier (never down) gives exactly the rules' routing on this set, since the one task it judged
  `complex` the rules already sent to the strong tier.
- **What would change the conclusion:** a stronger or differently prompted judge, measured the
  same way. Ministral 3 8B came closer (17/24) without beating the rules; until a judge beats
  22/24 on this set, `judged` stays off.
