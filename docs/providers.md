# Providers, embeddings and operations

How to run the gateway on Azure OpenAI or Mistral AI, index documents through it, watch it and ship it as a container.

## Azure OpenAI, embeddings and operations

**Azure OpenAI in Microsoft Foundry** is a provider like the others, through its
[v1 API](https://learn.microsoft.com/en-us/azure/foundry/openai/api-version-lifecycle). The
model is the deployment name. Authenticate with a key (`AZURE_OPENAI_API_KEY`, or the variable
named in `api_key_env`) or with **Microsoft Entra ID** (`"auth": "entra_id"`): in Azure, the
gateway's managed identity gets a token, so there is no model key to store or rotate.
[`gateway.azure.example.json`](../gateway.azure.example.json) routes the fast and strong tiers to
Azure OpenAI, keeps Claude as a fallback and a local model for sensitive teams. Its prices are
illustrative: set your own.

**Embeddings** (`POST /v1/embeddings`) take the same governed path: team access, data policy,
masking for external models, budget and ledger. They never fall back to another model, because
vectors from different models cannot be compared. The default configuration uses a local
embedding model (`ollama pull nomic-embed-text`), so documents can be indexed without leaving
the organisation.

**Monitoring.** `GET /metrics` exposes Prometheus metrics: requests by team, model and outcome;
tokens; spend; cache hits; masked values; model latency; and each team's budget used and
remaining. Set `LLMGW_METRICS_TOKEN` to require a token for scraping. Every request, refusal and
failure is also written to stdout as one JSON line without content, for the platform's log
collector. Alerts worth setting: a team above 80% of its budget, a rising share of
`provider_error` (a model is down), latency above target.

**Containers.** The [Dockerfile](../Dockerfile) runs as a non-root user with a health check. The
configuration is mounted read-only, the ledger lives on a volume (`LLMGW_DB_PATH`), and team keys
can be given as environment variables (`"key_env"` in the team's configuration) injected from a
secret store:

```bash
docker build -t governed-llm-gateway .
docker run --rm -p 127.0.0.1:8080:8080 -v "$PWD/gateway.json:/config/gateway.json:ro" \
  -v llmgw-data:/data -e LLMGW_KEY_RESEARCH=... -e ANTHROPIC_API_KEY=... governed-llm-gateway
```

CI builds the image and checks health, access control and metrics on every push. For the whole
stack (gateway, MCP server, agents, monitoring) see
[governed-ai-platform](https://github.com/flam7791/governed-ai-platform).

## Mistral AI, from a laptop to La Plateforme

**Mistral AI** is a provider like the others (`"provider": "mistral"`). The key comes from
`MISTRAL_API_KEY`, or the variable named in the model's `api_key_env`; requests go to Mistral's
public API (`https://api.mistral.ai/v1`) unless `base_url` points to a self-hosted Mistral
deployment that serves the same API. Configuration refuses the public API declared as internal
(`"external": false` without a `base_url`): data sent there leaves the organisation, so the data
policy must treat it as external.

[`gateway.mistral.example.json`](../gateway.mistral.example.json) runs on Mistral models end to end:
**Ministral 3 8B** (open weights, Apache 2.0) through Ollama on the organisation's own hardware for
the local tier, **Mistral Small** for the fast tier and **Mistral Large** for the strong tier
through the API, with local embeddings. The prices in the file are October 2026 list prices
(USD per million tokens: Small 0.1 in and 0.3 out, Large 0.5 in and 1.5 out); set your own.

```bash
ollama pull ministral-3:8b                       # needs Ollama 0.13.1 or later
cp gateway.mistral.example.json gateway.json
export MISTRAL_API_KEY=...                       # PowerShell: $env:MISTRAL_API_KEY="..."
export LLMGW_KEY_RESEARCH=...                    # team keys come from the environment (key_env)
llmgw serve --config gateway.json
```

Nothing else changes: `legal` stays on the local model whatever it asks for, `communications`
stays local when a request contains personal data, and `research` has personal data masked before
a request reaches Mistral's API, as the tests check. Without a key, the Mistral models are
unavailable and routing falls back to the next allowed model, saying so in the route reason.
Measured so far: Ministral 3 8B as the local judge of request difficulty, on a laptop CPU
([judged routing](evaluation.md#judged-routing): 17 of 24 routed as a person would, against the rules'
22). The API tiers are not measured yet.
