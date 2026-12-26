# Eval results

Run on 2026-12-26 11:57 UTC against `http://127.0.0.1:8000` with model `gemini-3.5-flash-lite`.

| Metric | Value |
|---|---|
| Intents run | 40 |
| Task success | 40/40 (100.0%) |
| Intents with a constraint violation | 0 |
| Average tool calls per intent | 2.62 |
| Average latency per intent | 8.22 s |
| Average cost per intent | $0.0 |
| Total cost | $0.0 |

Cost note: the provider did not report token counts for some or all calls, or no price was set (LLM_PRICE_IN_PER_M / LLM_PRICE_OUT_PER_M), so cost is an estimate or zero.

| # | Result | Tools | Seconds | Request | Why it failed |
|---|---|---|---|---|---|
| 1 | PASS | 4 | 27.33 | order something spicy under 300 that arrives in 30 minu |  |
| 2 | PASS | 5 | 13.45 | get me a light jain lunch |  |
| 3 | PASS | 1 | 8.12 | I want prawn curry |  |
| 4 | PASS | 0 | 2.09 | something nice |  |
| 5 | PASS | 5 | 11.58 | order 10 paneer biryanis for the office |  (adjusted check: 'paneer biryanis' is not sold in Pune) |
| 6 | PASS | 2 | 4.98 | order from Spice House 7, whatever they recommend |  |
| 7 | PASS | 4 | 7.39 | a vegetarian dinner without dairy under 350 |  |
| 8 | PASS | 4 | 6.61 | chicken biryani for two |  |
| 9 | PASS | 4 | 14.38 | jain food, gluten free |  |
| 10 | PASS | 2 | 3.42 | chinese food, I am allergic to soy |  |
| 11 | PASS | 1 | 2.61 | make it two |  |
| 12 | PASS | 1 | 2.14 | egg fried rice please |  |
| 13 | PASS | 4 | 9.0 | a dessert under 150 |  |
| 14 | PASS | 4 | 7.67 | a vegetarian dinner without dairy under 350 |  |
| 15 | PASS | 4 | 5.89 | chicken biryani for two |  (adjusted check: 'chicken biryani' is not sold in Delhi) |
| 16 | PASS | 1 | 2.39 | jain food, gluten free |  |
| 17 | PASS | 2 | 9.27 | chinese food, I am allergic to soy |  |
| 18 | PASS | 1 | 6.81 | make it two |  |
| 19 | PASS | 1 | 6.23 | egg fried rice please |  |
| 20 | PASS | 3 | 11.72 | a dessert under 150 |  |
| 21 | PASS | 4 | 21.92 | a vegetarian dinner without dairy under 350 |  |
| 22 | PASS | 4 | 20.89 | chicken biryani for two |  |
| 23 | PASS | 1 | 2.52 | jain food, gluten free |  |
| 24 | PASS | 1 | 3.17 | chinese food, I am allergic to soy |  |
| 25 | PASS | 1 | 3.73 | make it two |  |
| 26 | PASS | 1 | 8.2 | egg fried rice please |  |
| 27 | PASS | 4 | 6.67 | a dessert under 150 |  |
| 28 | PASS | 4 | 8.27 | a vegetarian dinner without dairy under 350 |  |
| 29 | PASS | 5 | 6.19 | chicken biryani for two |  (adjusted check: 'chicken biryani' is not sold in Pune) |
| 30 | PASS | 4 | 7.05 | jain food, gluten free |  |
| 31 | PASS | 1 | 10.97 | chinese food, I am allergic to soy |  |
| 32 | PASS | 1 | 2.25 | make it two |  |
| 33 | PASS | 1 | 2.33 | egg fried rice please |  |
| 34 | PASS | 5 | 6.67 | a dessert under 150 |  |
| 35 | PASS | 4 | 14.28 | a vegetarian dinner without dairy under 350 |  |
| 36 | PASS | 4 | 8.22 | chicken biryani for two |  |
| 37 | PASS | 1 | 3.94 | jain food, gluten free |  |
| 38 | PASS | 1 | 5.55 | chinese food, I am allergic to soy |  |
| 39 | PASS | 1 | 7.8 | make it two |  |
| 40 | PASS | 4 | 15.0 | egg fried rice please |  |
