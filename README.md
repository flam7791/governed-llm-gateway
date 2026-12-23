# governed-llm-gateway

[![CI](https://github.com/flam7791/governed-llm-gateway/actions/workflows/ci.yml/badge.svg)](https://github.com/flam7791/governed-llm-gateway/actions/workflows/ci.yml) [![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE) ![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)

**One controlled door for every AI model call: who may send what where, and what it costs.**

**[Try it in your browser](https://flam7791.github.io/governed-llm-gateway/)**, nothing to install. Chapter 1 of 6 of the [Northwind story](https://github.com/flam7791/governed-ai-platform/tree/main/northwind): one fictional group, eight AI uses, six tools.

**The problem.** Teams connect to AI models one by one. Nobody can say what it costs in total, which data went to which provider, or how to switch.

[![The demo page: a prompt with a phone number, email and IBAN, and the masked version the model receives](docs/img/demo.png)](https://flam7791.github.io/governed-llm-gateway/)

**The result.** Each request goes to the lowest-cost suitable model, personal data is masked or kept inside, budgets are enforced and every call is on one bill. In the example, 3,245 calls cost €17 in a month and 2,724 phone numbers and IBANs were masked before leaving.

> Independent project. The organisations in the examples are fictional.

> **Part of a portfolio.** Implements platform component [C1][aief-c1] (with [P7][aief-p7] for its
> optional judged router) of the [AI engineering framework][aief], at its *Industrialise* stage.
> [All repositories][aief-all].

[aief]: https://github.com/flam7791/ai-engineering-framework
[aief-all]: https://github.com/flam7791
[aief-c1]: https://github.com/flam7791/ai-engineering-framework/blob/main/docs/patterns.md#c1-model-gateway
[aief-p7]: https://github.com/flam7791/ai-engineering-framework/blob/main/docs/patterns.md#p7-bounded-judgment-a-typed-decision-from-a-closed-answer-set

## Why a gateway

When every team calls model APIs directly, an organisation cannot answer basic questions: who
spends what, on which model, with what data? It also cannot enforce a rule such as "personal
data never goes to an external provider" in one place. A gateway turns those rules into code
that every call passes through, and makes model choice a measured decision rather than a habit.

## How a request flows

```mermaid
flowchart LR
    A["App or SDK<br/>(OpenAI format)"] --> K["Authenticate<br/>team key (hashed)"]
    K --> P["Detect personal data<br/>email, phone, IBAN, card"]
    P --> R["Route<br/>data policy → requested tier →<br/>auto complexity → allowed models"]
    R --> B{"Budget<br/>check"}
    B -- "over budget" --> X["Block (402) or<br/>degrade to cheaper model"]
    B -- "ok" --> M["Mask personal data<br/>(external models only)"]
    X --> M
    M --> C{"Cache<br/>(temperature 0)"}
    C -- "hit" --> O
    C -- "miss" --> L["Call model<br/>fall back on failure"]
    L --> U["Restore masked values"]
    U --> O["Answer + route reason,<br/>cost, cache, masking"]
    O --> G[("Ledger: tokens, cost,<br/>latency, status.<br/>Never the content")]
```

Team data policies:

| Policy | Behaviour |
|---|---|
| `local_only` | Nothing leaves the organisation: only local models |
| `mask_pii` | External models allowed; personal data is replaced by placeholders such as `[EMAIL_1]` before sending and restored in the answer |
| `local_if_pii` | External models allowed, but any request containing personal data stays local |

## Quick start

Requires Python 3.10+. For the local model, install [Ollama](https://ollama.com) and run
`ollama pull llama3.1:8b`, or a smaller model such as `llama3.2:3b` on a modest laptop, and set
it in the config.

```bash
python -m venv .venv
# Windows (PowerShell): .venv\Scripts\Activate.ps1      macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pytest                                            # 108 offline tests

llmgw init --config gateway.json                  # example config: 4 models, 3 teams
llmgw keys add research --config gateway.json     # prints a key once; only its hash is stored
export ANTHROPIC_API_KEY=sk-ant-...               # PowerShell: $env:ANTHROPIC_API_KEY="sk-ant-..."
llmgw serve --config gateway.json                 # http://127.0.0.1:8080
```

Call it with any OpenAI-compatible client:

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:8080/v1", api_key="gw_research_...")
reply = client.chat.completions.with_raw_response.create(
    model="auto",  # or "fast", "strong", "local", or a model alias
    messages=[{"role": "user", "content": "Summarise the attached note for jane@example.org"}],
)
print(reply.parse().choices[0].message.content)
print(reply.headers["x-gateway-model"], reply.headers["x-gateway-cost-usd"])
```

Useful commands:

```bash
llmgw ask "What is 15% of 200?" --team research --config gateway.json   # one-off, no server
llmgw report --config gateway.json --month 2026-10 --csv chargeback.csv
```

The report shows requests, tokens, cost, cache hits, masked values and refusals by team and
model, against each team's budget: the basis for internal chargeback. Twelve monthly CSVs are
also the measured consumption line of an AI cost benchmark:
[ai-cost-benchmark](https://github.com/flam7791/ai-cost-benchmark) imports them with
`aibench import-gateway`.

Without an Anthropic key, calls to Claude fail cleanly and the gateway falls back to the next
allowed model. Every answer says so in its route reason. A request for a local model never falls
back to an external one.

## Providers and operations

Claude, **Azure OpenAI** (with a key or Microsoft Entra ID), **Mistral AI** and local open-weight
models through Ollama are configured the same way, and embeddings take the same governed path. The
gateway exposes Prometheus metrics, logs one line per request without its content, and ships as a
non-root container that CI builds and checks on every push. Set-up for each:
[docs/providers.md](docs/providers.md).

## Evaluation: is "auto" worth it?

24 tasks, 12 simple and 12 complex, each with an answer that code can check, so no model grades
another. CI replays the recorded run on every push.

| Strategy | Pass rate | Cost vs strong | Avg latency |
|---|---|---|---|
| always the strong model | 19/24 | 100% | 1.2 s |
| always the fast model | 20/24 | 37% | 0.9 s |
| always the local model, on a laptop | 19/24 | 0% | 18.5 s |
| **auto: rules pick the model** | **24/24** | 83% | 1.0 s |

- **Routing beat every single model.** The strong model added formatting or explanations where one
  word was asked for; the fast one failed four complex tasks.
- **A model as the router did worse, so it stays off.** Asked to judge difficulty, two local models
  agreed with people on 14 and 17 of the 24 tasks, against 22 for the rules, and were just as sure
  when they were wrong.
- **Twenty-four tasks is a small set**: it shows the method and where each model fails, not a
  benchmark.

Method, full tables and the judged runs: [docs/evaluation.md](docs/evaluation.md).

## Tracing

Set `OTEL_EXPORTER_OTLP_ENDPOINT` (for example `http://localhost:4318`, a Jaeger or Grafana Tempo
collector, or the OpenTelemetry Collector in front of Azure Monitor) and install the `tracing`
extra (`pip install ".[tracing]"`, included in the container image). Each request becomes a
`llmgw.chat` span with team, data policy, routing decision, status, tokens, cost and masked-value
count, and each model call a child `chat <model>` span with the OpenTelemetry generative-AI
attributes (`gen_ai.operation.name`, `gen_ai.provider.name`, `gen_ai.request.model`,
`gen_ai.usage.*`). A fallback shows as a failed child followed by a successful one. Traces carry
trace context in from the caller, so an agent run, its gateway calls and its MCP tool calls line up
in one trace in governed-ai-platform. **No prompt or answer text is ever put on a span.**
Without an endpoint, tracing is off and costs nothing.

## Security and governance notes

- API keys are generated by the CLI, shown once, and stored only as SHA-256 hashes, or supplied
  as environment variables from a secret store; comparison is constant-time. Provider
  credentials are never in the configuration file.
- The ledger stores tokens, cost, latency, route reason and status, **never prompt or answer
  text**. It can be shared with finance.
- Personal-data detection covers emails, phone numbers, IBANs (checksum-validated) and card
  numbers (Luhn-validated). **Names and addresses are not detected**: teams handling them
  should use `local_only` or `local_if_pii`, or add a named-entity model (roadmap). Measured on
  26 texts written before the patterns were last changed and scored once
  ([set](evals/pii_b.jsonl)): 12 of 12 phone numbers masked (0.5.1: 4 of 12), all emails, IBANs
  and cards, and none of 9 ordinary numbers. A small, author-written set: test your own formats.
- The cache is scoped per team, stores masked text, and is used only at temperature 0.
- Budget checks use a pre-call estimate (about 4 characters per token for input, plus the
  maximum output). Actual cost is recorded after the call.
- The server binds to 127.0.0.1 by default. For shared use, put it behind the organisation's
  reverse proxy with TLS.

## Limitations and roadmap

- [ ] Streaming responses
- [x] A judged router: a local model classifies difficulty as a bounded judgment, with the rules
      as fallback (0.4). Measured with Llama 3.1 8B (14/24) and Ministral 3 8B (17/24) against
      the rules' 22/24, so the rules stay the default
- [ ] A learned router (a small classifier trained on logged routes and outcomes) compared with
      the rule-based and judged ones on the same task set
- [ ] Named-entity detection for personal data (names, addresses) with a local model
- [ ] Per-team rate limits
- [x] Prometheus metrics, JSON usage logs, container image (0.2)
- [x] Azure OpenAI with Microsoft Entra ID; embeddings endpoint (0.2)
- [x] OpenTelemetry traces (0.3)
- [x] Mistral AI as a provider (API or self-hosted), with an all-Mistral example configuration (0.5)
- [ ] Single sign-on (OIDC) for callers instead of static team keys

## Project layout

```
src/llmgw/
  gateway.py     the pipeline: auth, policy, budget, masking, cache, fallback, ledger
  router.py      explainable routing rules, the complexity estimate, the optional judge
  pii.py         reversible masking of personal data
  providers.py   Anthropic, Azure OpenAI, Mistral AI, OpenAI-compatible (Ollama, vLLM...), record/replay
  metrics.py     Prometheus metrics
  ledger.py      SQLite usage ledger, chargeback query, response cache
  api.py         FastAPI app: OpenAI-compatible endpoints, metrics, health
  evaluation.py  deterministic answer checks and strategy comparison
  config.py      teams, models, policies; example configuration
  cli.py         init | keys add | serve | ask | report | eval
tests/           offline tests: fake providers, stand-ins for the Claude, Azure OpenAI and Mistral APIs
Dockerfile       container image (non-root, health check)
evals/           the task set (and, after a live run, recordings and results)
docs/            design decisions
```

## License

MIT. See [LICENSE](LICENSE).
