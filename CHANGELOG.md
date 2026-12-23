# Changelog

All notable changes. Versions follow [semantic versioning](https://semver.org): a new minor
version adds features without breaking existing configurations.

## 0.6.0

- **Added:** a [demo page](https://flam7791.github.io/governed-llm-gateway/) that runs this repository's own code in the browser. CI tries every option of every control.
- **Added:** `examples/northwind`, this tool's chapter in a [story shared by six tools](https://github.com/flam7791/governed-ai-platform/tree/main/northwind), each using what the others produced.
- **Changed inside, same results:** the longest functions are split into named steps. The existing tests are unchanged and pass. CI now checks style, types and a complexity limit.
- README: the same short opening as every other project here: the problem, a picture, the result.

## 0.5.3

- **Fixed:** `/healthz` and the API description report the released version. Versions 0.5.0 to 0.5.2
  said 0.4.1. A test now compares it with the project file.
- No other change.

## 0.5.2

- **Fixed (personal data):** phone formats that reached external models unmasked: international
  numbers with a bracketed part (`+33 (0)1 ...`, `+44 (20) ...`, `+1 (212) ...`), numbers starting
  0033, Italian and Spanish mobiles without a country code, `030/1234567` and `212-555-0100`.
  IBANs in lower case and email addresses with an apostrophe are masked whole.
- **Fixed:** masking 100 KB of text such as `a.a.a.a` took about ten seconds; the email pattern is
  now bounded.
- Two labelled masking sets, 26 texts each, run in CI (`evals/run_pii.py`). On the held-out one,
  0.5.1 masked 4 of 12 phone numbers and 0.5.2 masks 12, with no ordinary number masked.
- `aief check --strict` in CI. A team on `local_if_pii` may see more requests stay local.

## 0.5.1

- Judged-routing run with Mistral's Ministral 3 8B as the judge (laptop CPU, the same recorded
  Claude answers), replayed in CI: 22/24 tasks passed and 17/24 routed as a person would,
  against 21/24 and 14/24 with Llama 3.1 8B and 24/24 and 22/24 for the rules. It called 19 of
  24 tasks simple with confidence 0.95 to 1.0, seven complex ones among them. The rules stay the
  default; results in the README.
- No change to the gateway's code.

## 0.5.0

- Mistral AI as a provider (`"provider": "mistral"`): Mistral's public API by default, or a
  self-hosted Mistral deployment at `base_url`. The key comes from `MISTRAL_API_KEY` or the
  model's `api_key_env`; without it the models are unavailable and routing falls back cleanly.
- Configuration refuses Mistral's public API declared as internal (`"external": false` without a
  `base_url`), so the data policy always treats it as leaving the organisation.
- `gateway.mistral.example.json`: Ministral 3 8B through Ollama for the local tier, Mistral Small
  and Mistral Large through the API for the fast and strong tiers, local embeddings; October 2026
  list prices. No live run on Mistral models is recorded yet.
- Tests for the provider, the configuration rules and the data policies with Mistral models
  (108 offline tests).

## 0.4.1

- First judged-routing run, Llama 3.1 8B as the judge, recorded and replayed in CI: 21/24 tasks
  passed and 14/24 routed as a person would, against 24/24 and 22/24 for the rules. The judge
  called 22 of 24 tasks simple with confidence 0.9 to 1.0. The rules stay the default; results
  in the README.
- The README opens with the framework pattern this repository implements and a link to the
  other repositories.
- `CITATION.cff`, so GitHub offers "Cite this repository".

## 0.4.0

- Router mode `judged` (off by default): a local model classifies `auto` requests as `simple` or
  `complex` with a confidence. An invalid answer, a low confidence or a failure leaves it to the
  rules, and the route reason says so. An external judge is refused by configuration; local-only
  teams are not judged; the data policy applies after the judgment; the judge's cost is part of
  the request's cost.
- `llmgw eval --router judged --judge-model ALIAS [--min-confidence X]` compares it with the
  rules on the same tasks; the report adds the auto strategy's agreement with the human labels.
  No judged run is recorded yet.
- `AGENTS.md` for coding agents; `CLAUDE.md` imports it.

## 0.3.0

- OpenTelemetry tracing (optional `tracing` extra, in the container image): a `llmgw.chat` span
  per request with team, data policy, routing, status, tokens and cost, and a `chat <model>`
  child span per model call with the generative-AI semantic conventions. Incoming W3C trace
  context is continued. No prompt or answer text on spans; off without an OTLP endpoint.

## 0.2.0

- Azure OpenAI provider (v1 API), with an API key or Microsoft Entra ID (managed identity).
- `POST /v1/embeddings`, through the same governed path; embeddings never fall back.
- Prometheus metrics at `/metrics` (optional scrape token), one JSON log line per request.
- Container image: non-root, health check, ledger on a volume, secrets from the environment.
- Team keys can come from environment variables (`key_env`).
- A request for a local model no longer falls back to an external one.
- Malformed provider replies and token failures become clean fallbacks instead of errors.

## 0.1.0

- Routing (explicit, tier, auto), data policies, reversible masking, budgets with block or
  degrade, cache, fallback, ledger and chargeback report, routing evaluation with record/replay.
