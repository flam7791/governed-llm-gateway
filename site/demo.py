"""What the page about this tool lets a visitor change, and how the answer is worked out."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from llmgw.config import GatewayConfig, TeamPolicy
from llmgw.pii import Masker, contains_pii
from llmgw.router import RoutingError, decide

REPO = "governed-llm-gateway"
FILES = [
    "src/llmgw/__init__.py",
    "src/llmgw/config.py",
    "src/llmgw/pii.py",
    "src/llmgw/router.py",
    "examples/northwind",
]
ABOUT = (
    "Write a prompt with personal data in it and see which model gets it, what is masked first, "
    "and what it costs."
)
CONTROLS_TITLE = "Send a prompt"
CASE = Path(__file__).resolve().parents[1] / "examples/northwind"
CONFIG = GatewayConfig.load(CASE / "gateway.json")
with open(CASE / "chargeback.csv", newline="", encoding="utf-8") as fh:
    BILL = list(csv.DictReader(fh))
EUR_PER_USD = 0.92
MODEL = {
    "local": "a model on the group's own servers",
    "claude-fast": "a small external model",
    "claude-strong": "a large external model",
}
TEAM = {
    "customer-care": "Customer email drafting",
    "claims": "Claims file summariser",
    "service-desk": "Service-desk assistant",
    "payments": "Payments investigation agent",
    "executive-office": "Briefing assistant",
}
POLICIES = [
    ("mask_pii", "Mask personal data, then send it out"),
    ("local_if_pii", "Keep it inside if it has personal data"),
    ("local_only", "Never send anything out"),
]
STATE = {
    "prompt": "Reply to this customer in two sentences. She asks why her card was charged twice. "
    "Call her on +34 612 345 678 or write to ana.ruiz@example.com. "
    "Refund to ES91 2100 0418 4502 0005 1332.",
    "policy": "mask_pii",
    "model": "auto",
}
CONTROLS = [
    {
        "name": "prompt",
        "type": "text",
        "label": "Prompt",
        "hint": "Try other phone numbers, an email address, an IBAN or a card number. Names are "
        "not detected: the tool says so and this page does not hide it.",
    },
    {
        "name": "policy",
        "type": "select",
        "label": "The team's data policy",
        "options": [{"value": v, "text": t} for v, t in POLICIES],
    },
    {
        "name": "model",
        "type": "select",
        "label": "Model asked for",
        "options": [
            {"value": "auto", "text": "Let the gateway choose"},
            {"value": "fast", "text": "Fast"},
            {"value": "strong", "text": "Strong"},
            {"value": "local", "text": "Local"},
        ],
    },
]


def _november() -> dict:
    rows = []
    for r in BILL:
        cost = float(r["cost_usd"]) * EUR_PER_USD
        name = {"text": TEAM[r["team"]], "sub": MODEL[r["model"]]}
        masked = int(r["pii_values_masked"])
        rows.append({"cells": [name, f"{int(r['requests']):,}", f"{masked:,}", f"€{cost:,.2f}"]})
    columns = [
        {"text": "Use and model"},
        {"text": "Calls", "num": True},
        {"text": "Values masked", "num": True},
        {"text": "Cost", "num": True},
    ]
    return {
        "type": "table",
        "title": "Northwind's bill for November",
        "columns": columns,
        "rows": rows,
    }


def _summary() -> str:
    calls = sum(int(r["requests"]) for r in BILL)
    cost = sum(float(r["cost_usd"]) for r in BILL) * EUR_PER_USD
    masked = sum(int(r["pii_values_masked"]) for r in BILL)
    return (
        f"{calls:,} model calls cost €{cost:,.0f} in November: at this scale the models are the "
        f"cheap part. {masked:,} phone numbers and IBANs were masked before any left the group."
    )


def view(state: dict) -> dict:
    prompt = state["prompt"].strip() or "(empty)"
    messages = [{"role": "user", "content": prompt}]
    found = contains_pii(messages)
    team = TeamPolicy("visitor", "", 100.0, ("*",), data_policy=state["policy"])
    try:
        route = decide(state["model"], messages, team, CONFIG, found)
    except RoutingError as exc:
        verdict = {"type": "verdict", "tone": "bad", "title": "Refused", "text": str(exc)}
        return {"answer": _summary(), "blocks": [verdict, _november()]}
    spec = CONFIG.models[route.alias]
    masker = Masker()
    sent = masker.mask(prompt) if spec.external and state["policy"] == "mask_pii" else prompt
    if not spec.external:
        tone, title = "good", "Stays inside the group"
    elif masker.total or not found:
        tone, title = "good", f"Goes out, {masker.total or 'no'} personal data values masked"
        title = title.replace("1 personal data values", "1 personal data value")
    else:
        tone, title = "bad", "Goes out with personal data in it"
    cost = 1000 * spec.cost(len(sent) // 4 + 8, 200) * EUR_PER_USD
    price = f"About €{cost:,.2f} for a thousand prompts like this." if cost else "No cost per call."
    text = f"To {MODEL[route.alias]}. Why: {route.reason}. {price}"
    sides = [
        {"title": "What was written", "text": prompt},
        {"title": "What the model receives", "text": sent},
    ]
    blocks = [
        {"type": "verdict", "tone": tone, "title": title, "text": text},
        {"type": "compare", "sides": sides},
        _november(),
    ]
    return {"answer": _summary(), "blocks": json.loads(json.dumps(blocks))}
