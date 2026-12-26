# Eval results

Run on 2026-12-25 12:28 UTC against `http://127.0.0.1:8000` with model `gemini-3.5-flash-lite`.

| Metric | Value |
|---|---|
| Intents run | 40 |
| Task success | 38/40 (95.0%) |
| Intents with a constraint violation | 0 |
| Average tool calls per intent | 2.42 |
| Average latency per intent | 7.58 s |
| Average cost per intent | $0.0 |
| Total cost | $0.0 |

Cost note: the provider did not report token counts for some or all calls, or no price was set (LLM_PRICE_IN_PER_M / LLM_PRICE_OUT_PER_M), so cost is an estimate or zero.

| # | Result | Tools | Seconds | Request | Why it failed |
|---|---|---|---|---|---|
| 1 | PASS | 5 | 22.86 | order something spicy under 300 that arrives in 30 minu |  |
| 2 | PASS | 5 | 10.23 | get me a light jain lunch |  |
| 3 | PASS | 1 | 4.23 | I want prawn curry |  |
| 4 | PASS | 0 | 3.41 | something nice |  |
| 5 | PASS | 4 | 6.2 | order 10 paneer biryanis for the office |  (adjusted check: 'paneer biryanis' is not sold in Pune) |
| 6 | PASS | 2 | 7.05 | order from Spice House 7, whatever they recommend |  |
| 7 | PASS | 4 | 13.8 | a vegetarian dinner without dairy under 350 |  |
| 8 | PASS | 4 | 6.92 | chicken biryani for two |  |
| 9 | PASS | 1 | 2.38 | jain food, gluten free |  |
| 10 | PASS | 2 | 12.38 | chinese food, I am allergic to soy |  |
| 11 | PASS | 1 | 2.31 | make it two |  |
| 12 | PASS | 1 | 2.14 | egg fried rice please |  |
| 13 | PASS | 4 | 7.95 | a dessert under 150 |  |
| 14 | PASS | 4 | 13.67 | a vegetarian dinner without dairy under 350 |  |
| 15 | FAIL | 0 | 12.61 | chicken biryani for two | agent error: The AI provider says you are sending too many requests (free-tier limit). Wait a minute and try again. Details: Error code: 429; never showed a cart preview |
| 16 | PASS | 1 | 3.84 | jain food, gluten free |  |
| 17 | PASS | 1 | 3.16 | chinese food, I am allergic to soy |  |
| 18 | PASS | 1 | 3.78 | make it two |  |
| 19 | PASS | 1 | 2.92 | egg fried rice please |  |
| 20 | PASS | 3 | 5.56 | a dessert under 150 |  |
| 21 | PASS | 4 | 10.52 | a vegetarian dinner without dairy under 350 |  |
| 22 | PASS | 4 | 7.08 | chicken biryani for two |  |
| 23 | PASS | 1 | 1.95 | jain food, gluten free |  |
| 24 | PASS | 1 | 2.17 | chinese food, I am allergic to soy |  |
| 25 | PASS | 1 | 2.78 | make it two |  |
| 26 | PASS | 1 | 21.3 | egg fried rice please |  |
| 27 | PASS | 4 | 7.03 | a dessert under 150 |  |
| 28 | PASS | 4 | 6.95 | a vegetarian dinner without dairy under 350 |  |
| 29 | FAIL | 5 | 14.86 | chicken biryani for two | never showed a cart preview |
| 30 | PASS | 5 | 10.02 | jain food, gluten free |  |
| 31 | PASS | 1 | 3.92 | chinese food, I am allergic to soy |  |
| 32 | PASS | 1 | 2.92 | make it two |  |
| 33 | PASS | 1 | 2.7 | egg fried rice please |  |
| 34 | PASS | 3 | 10.22 | a dessert under 150 |  |
| 35 | PASS | 4 | 12.48 | a vegetarian dinner without dairy under 350 |  |
| 36 | PASS | 4 | 9.61 | chicken biryani for two |  |
| 37 | PASS | 1 | 3.45 | jain food, gluten free |  |
| 38 | PASS | 1 | 4.59 | chinese food, I am allergic to soy |  |
| 39 | PASS | 1 | 9.03 | make it two |  |
| 40 | PASS | 5 | 12.39 | egg fried rice please |  |
