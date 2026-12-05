# Cost and latency estimate

> Fill in every `<...>` from `submission/cost_report.md` after running
> `python -m twenty.report --runs 20` (see DEVELOPING.md). Then delete this note.

**Run:** model `<gpt-4o-mini>`, run on `<YYYY-MM-DD>`, `<20>` games. Prices used: `$<input>` per million input tokens and
`$<output>` per million output tokens (from OpenAI's pricing page on `<date>`).

**Latency per question.** One model move took `<average>` s on average, and the 95th percentile was `<p95>` s. For a
player, this means `<for example: the answer appears almost at once, about as fast as a chat reply; one move in twenty
takes noticeably longer, and the "thinking" dots cover that wait>`. A whole 20-move game spends `<game average>` s
waiting for the host.

**Cost per game.** The average was `$<average>` per game (`<calls>` calls, about `<input>` input and `<output>` output
tokens). That makes:

| Games | Cost |
|---|---|
| 1 | `$<average>` |
| 100 | `$<average × 100>` |
| 1,000 | `$<average × 1000>` |

Input tokens are almost all of the cost. Each call re-sends the host prompt with the secret's facts.

**One idea to lower cost or latency.** `<Choose one and say what you expect.>` Examples:

- *Shorter host prompt:* send only the 4 to 5 most useful facts and a one-line rule set. I expect about `<x>`% fewer
  input tokens, so about `<x>`% lower cost, and slightly faster replies.
- *Cheaper or faster model:* switch `OPENAI_MODEL` to a smaller model and rerun the report. I expect `<x>`× lower cost
  per game, but check the answers are still right. (OpenAI's automatic prompt caching only applies to prompts of
  1,024 tokens or more, and the host prompt is far shorter, so caching would not help here.)
- *Answer the obvious questions in code:* a question that exactly matches a fact needs no model call, so it costs
  nothing and returns at once.
