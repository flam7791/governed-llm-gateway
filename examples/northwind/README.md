# Northwind, chapter 1 of 6: what do the models cost, and what leaves the building?

Northwind Group (fictional bank and insurer) runs eight AI use cases. Six tools look at the same eight, each using
what the others produced, as of 2026-11-30. Synthetic data.

- **Takes:** every November task from the usage log.
- **Finds:** 3,245 model calls cost EUR 17 in November, and 2,724 phone numbers and IBANs were masked before they left.
- **Gives:** requests and cost per use case, to chapters 2 and 3.

Try it in the browser: [What do the models cost, and what leaves the building?](https://flam7791.github.io/governed-llm-gateway/)

| Chapter | Question | Repository |
|---|---|---|
| 1 | What do the models cost, and what leaves the building? | this one |
| 2 | Do people use it? | [ai-adoption-tracker](https://github.com/flam7791/ai-adoption-tracker) |
| 3 | Is it worth it? | [ai-value-realisation](https://github.com/flam7791/ai-value-realisation) |
| 4 | Is it allowed? | [ai-act-readiness](https://github.com/flam7791/ai-act-readiness) |
| 5 | Is it under control? | [bank-agent-control-tower](https://github.com/flam7791/bank-agent-control-tower) |
| 6 | Do our own rules work? | [policy-controls-lifecycle](https://github.com/flam7791/policy-controls-lifecycle) |

The board reads all six on [one page](https://flam7791.github.io/governed-ai-platform/). These files are
written by [run_case.py](https://github.com/flam7791/governed-ai-platform/blob/main/northwind/run_case.py), and
its CI fails if two tools contradict each other. Do not edit them by hand.
