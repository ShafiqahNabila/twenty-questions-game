# Cost and latency estimate

> **Status (6 December 2026): calculated estimate, not yet measured.** The report script
> (`python -m twenty.report --runs 20`) could not run because the OpenAI organization behind the key has a credit balance
> of $0. Every call was refused with `429 insufficient_quota: You have no credits remaining`. The key and the model
> (`gpt-6-luna`) were both accepted. The figures below are therefore **calculated from the real prompt sizes**, not
> measured. `submission/cost_report.md` and `cost_report.csv` will be added from a 20-game run as soon as credit is
> available, and this page will be updated with the measured numbers.

## Model and prices

- **Model:** `gpt-6-luna`. The project this key belongs to is not allowed to use `gpt-4o-mini` (`403 model_not_found`);
  it can use `gpt-4.1-mini`, `gpt-5.6-luna` and `gpt-6-luna`. `gpt-6-luna` is the cheapest of these.
- **Prices used:** $0.10 per million input tokens and $0.50 per million output tokens (OpenAI API pricing for
  `gpt-6-luna`, checked 6 December 2026).

## How the cost was calculated

A game in the report is a fixed script of 18 questions, 1 hint and 1 final guess. That is **19 model calls**, because
the guess is checked by code and calls no model.

| Part | Size (from the prompts in `twenty/graph.py`) |
|---|---|
| One question: host prompt with the secret's facts, the JSON rule and the question | about 674 characters, about **180 input tokens** |
| The hint: hint prompt and JSON rule | about **130 input tokens** |
| One answer `{"answer": "yes"}` | about **10 output tokens** |
| The hint answer (one sentence) | about **30 output tokens** |
| **Per game** | about **3,350 input tokens** and **210 output tokens** |

Tokens were estimated at about 4 characters per token, plus a small allowance for the chat format.

## Average cost per game

3,350 × $0.10 / 1,000,000 + 210 × $0.50 / 1,000,000 ≈ **$0.00044 per game**.

| Games | Estimated cost |
|---|---|
| 1 | about $0.0004 |
| 100 | about $0.04 |
| 1,000 | about $0.44 |

For comparison, the same game would cost about $0.0017 with `gpt-4.1-mini` ($0.40 / $1.60) and about $0.0006 with
`gpt-4o-mini` ($0.15 / $0.60).

**Caveats.**
- If the model spends hidden "reasoning" tokens before it answers, those are billed as output, and the real cost could
  be a few times higher. It would still be well under one cent per game.
- Retries after an unreadable reply would add up to one extra call per retry.

## Latency per question

This is not measured yet. Each move is one short request with a reply of only a few tokens. For a small model, that
should usually take well under 2 seconds. While the player waits, the page shows a "thinking" bubble, so the game should
feel like a chat reply. The average and 95th-percentile figures will come from the report.

## One idea to lower cost or latency

**Answer the obvious questions in code.** Many questions contain a word that is in the secret's facts. The practice host
in `twenty/practice.py` already detects this. Answering those without calling the model would remove some of the 19
calls, so they would cost nothing and come back at once. The risk is a wrong "yes" on tricky wording, so it would only
be used for exact matches.

**Shorter host prompt.** Sending only the 4 or 5 most useful facts instead of all 9 would cut input tokens per question
by roughly a third.

(OpenAI's automatic prompt caching only applies to prompts of 1,024 tokens or more. Our prompts are about 180 tokens, so
caching would not help here.)
