# Eval results

Run on 2026-12-26 14:13 UTC against `https://twiggy-genie-yz9g.onrender.com` with model `gemini-3.5-flash-lite`.

| Metric | Value |
|---|---|
| Intents run | 40 |
| Task success | 39/40 (97.5%) |
| Intents with a constraint violation | 0 |
| Average tool calls per intent | 2.65 |
| Average latency per intent | 9.39 s |
| Average cost per intent | $0.004888 |
| Total cost | $0.1955 |

| # | Result | Tools | Seconds | Request | Why it failed |
|---|---|---|---|---|---|
| 1 | PASS | 5 | 18.08 | order something spicy under 300 that arrives in 30 minu |  |
| 2 | PASS | 5 | 9.31 | get me a light jain lunch |  |
| 3 | PASS | 1 | 7.86 | I want prawn curry |  |
| 4 | PASS | 0 | 2.3 | something nice |  |
| 5 | PASS | 4 | 7.56 | order 10 paneer biryanis for the office |  (adjusted check: 'paneer biryanis' is not sold in Pune) |
| 6 | PASS | 2 | 3.91 | order from Spice House 7, whatever they recommend |  |
| 7 | PASS | 4 | 8.42 | a vegetarian dinner without dairy under 350 |  |
| 8 | PASS | 4 | 9.98 | chicken biryani for two |  |
| 9 | PASS | 4 | 21.28 | jain food, gluten free |  |
| 10 | FAIL | 0 | 0 | chinese food, I am allergic to soy | runner error: The read operation timed out |
| 11 | PASS | 0 | 4.81 | make it two |  |
| 12 | PASS | 1 | 10.7 | egg fried rice please |  |
| 13 | PASS | 4 | 26.03 | a dessert under 150 |  |
| 14 | PASS | 4 | 17.53 | a vegetarian dinner without dairy under 350 |  |
| 15 | PASS | 4 | 14.33 | chicken biryani for two |  (adjusted check: 'chicken biryani' is not sold in Delhi) |
| 16 | PASS | 4 | 12.33 | jain food, gluten free |  |
| 17 | PASS | 1 | 5.31 | chinese food, I am allergic to soy |  |
| 18 | PASS | 0 | 1.03 | make it two |  |
| 19 | PASS | 1 | 5.89 | egg fried rice please |  |
| 20 | PASS | 5 | 11.62 | a dessert under 150 |  |
| 21 | PASS | 5 | 10.31 | a vegetarian dinner without dairy under 350 |  |
| 22 | PASS | 4 | 11.11 | chicken biryani for two |  |
| 23 | PASS | 1 | 2.39 | jain food, gluten free |  |
| 24 | PASS | 2 | 8.86 | chinese food, I am allergic to soy |  |
| 25 | PASS | 0 | 2.05 | make it two |  |
| 26 | PASS | 1 | 3.17 | egg fried rice please |  |
| 27 | PASS | 4 | 11.75 | a dessert under 150 |  |
| 28 | PASS | 4 | 17.47 | a vegetarian dinner without dairy under 350 |  |
| 29 | PASS | 6 | 10.33 | chicken biryani for two |  (adjusted check: 'chicken biryani' is not sold in Pune) |
| 30 | PASS | 4 | 8.64 | jain food, gluten free |  |
| 31 | PASS | 1 | 2.55 | chinese food, I am allergic to soy |  |
| 32 | PASS | 0 | 1.59 | make it two |  |
| 33 | PASS | 1 | 9.45 | egg fried rice please |  |
| 34 | PASS | 5 | 12.42 | a dessert under 150 |  |
| 35 | PASS | 4 | 24.39 | a vegetarian dinner without dairy under 350 |  |
| 36 | PASS | 4 | 10.47 | chicken biryani for two |  |
| 37 | PASS | 1 | 6.97 | jain food, gluten free |  |
| 38 | PASS | 2 | 2.69 | chinese food, I am allergic to soy |  |
| 39 | PASS | 1 | 5.34 | make it two |  |
| 40 | PASS | 3 | 15.27 | egg fried rice please |  |
