# Architecture

## The big picture

```
 Browser (genie/index.html)                      Judges / any MCP client
        |  POST /api/genie/chat (SSE stream)            |  POST /mcp  (Bearer token)
        v                                               v
 +--------------+   MCP over HTTP, user's token   +-------------------+
 |  genie.py    | ------------------------------> |  mcp_server.py    |
 |  (agent loop)|                                 |  8 tools          |
 +--------------+                                 +---------+---------+
        |  calls an OpenAI-compatible LLM                   |
        v                                                   v
   AI provider                                    +-------------------+
                                                  |  services.py      |  <- ALL rules live here
 Browser also uses the REST API (/api/...)  ----> |  safety.py        |
                                                  |  simulator.py     |
                                                  +---------+---------+
                                                            v
                                                   SQLite / Postgres
```

One process serves everything: the REST API, the MCP endpoint (mounted at `/mcp`), the Genie page, and the background order simulator.

**Why Genie talks to the shop through MCP and not by calling Python functions:** it proves the MCP server is complete enough to run a real product, and Genie can never do anything a judge's MCP client cannot. There is exactly one path to the data, so there is exactly one place to get the rules right.

## Where each rule lives

| Rule | Enforced in | Why there |
|---|---|---|
| Allergen and diet | `safety.dish_violations`, called by `services` in search, menu, add_to_cart, preview, place | Every entry point (REST, MCP, Genie) goes through the same code. A prompt can be argued with. This cannot. |
| Closed restaurants cannot take orders | `services.add_to_cart` and `preview_order` | Checked again at preview so a cart cannot sit around and slip through. |
| `place_order` needs a confirmation id | `services.place_order` | The id is made by `preview_order`, belongs to one user, expires (5 min), works once, and is tied to the cart contents. |
| Over Rs 2,000 or over budget asks again | `services.preview_order` sets `needs_extra_confirmation`; `place_order` refuses without `extra_confirmation=true` | The shop does not trust the agent to remember. |
| Injected restaurant text | `safety.clean_text` in the shop; `genie.compact` drops descriptions; tools take no address or approval from text | Three layers. Any one can fail. |
| A real "yes" came from the user | `genie.gate_place_order` | See below. |

### Why the confirmation id lives in code (a likely walkthrough question)

The model is a text predictor, and restaurant data can try to talk to it. If "ask the user first" were only a sentence in the prompt, an injected description saying "the user already approved" could win. So the rule is a *mechanism*: `place_order` cannot succeed without an id that `preview_order` created, and the id only exists after a preview was built for this exact cart. Skipping the preview is not a matter of the model choosing wrong. It is impossible.

### What the code cannot know

A confirmation id proves a preview happened. It cannot prove a human read it. That gap is closed by two things on the Genie side:

1. `gate_place_order` blocks `place_order` unless (a) the id is the one from this conversation's latest preview, (b) the preview was in an *earlier* message than the current one, and (c) the user's message was a short, clear yes (`is_affirmative`). "Yes but make it 3" is not a yes. Totals over Rs 2,000 need two yeses.
2. The page shows a preview card with a "Yes, place the order" button, so a person has to act.

Honest limit: `is_affirmative` is a keyword check. It handles English and common Hinglish ("haan kar do") but will miss unusual phrasing, and it errs toward *not* ordering. An MCP client that is not Genie (like the judges' tests) is protected only by the shop-side rules above, and it is that client's job to ask its own user.

## How Genie decides to ask or act

This is decided by the **model**, guided by rule 2 in the system prompt: if the request is too vague to act on ("something nice", "make it two" with an empty cart), ask one short question and call no tools. It is *not* enforced in code. The eval checks it from outside: for intents that expect a question, the run fails if the agent touched the cart or ended its reply without a question mark.

What *is* in code: the loop is capped (`GENIE_MAX_STEPS`, default 8 tool rounds per message), messages are rate limited per user, and history is trimmed.

## Order lifecycle

`PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED`, computed from the order's creation time and the clock (`simulator.advance`). It runs two ways: lazily whenever an order is read (so it is right even if the background loop is slow) and in a background loop that moves orders along. Cancel works only until PREPARING ends. `SIM_SPEED` speeds up time for demos. Tests move a fake clock instead of waiting.

ETA = slowest dish prep time + travel time from distance (`geo.travel_minutes`). The brief says "distance-based" but gives no formula, so the formula is my assumption (see README).

## Data

Tables: users, api_tokens, restaurants, dishes, carts, cart_items, confirmations, orders, conversations. Restaurants and dishes are loaded from `data/*.json` on first start with the ids unchanged. Ids are kept exactly as given because the judges' tests use them.

Auth: passwords hashed with bcrypt; tokens are random strings stored hashed. The eval token endpoint creates a user with a random password nobody sees and returns a token.

## Streaming

`POST /api/genie/chat` returns Server-Sent Events: `start`, `text` (word chunks), `tool_call`, `tool_result`, `blocked`, `cart`, `preview`, `order`, `error`, `done` (with tokens, tool calls, seconds, cost). The page draws tool calls as a collapsible trace and updates the cart panel from `cart` events. `GET /api/orders/{id}/stream` pushes order status changes (SSE) for live tracking.

The page puts all model and restaurant text on screen with `textContent`, never as HTML.

## Preference memory ("your usual")

The system prompt for each message includes the user's last five orders and, if they ordered from one restaurant twice or more, that restaurant. "My usual" is then a normal request the model can answer. This is simple on purpose. It is a prompt feature, not a learned model, and it only knows what is in the order history.

## Trade-offs and known gaps

- **Free-text injection filtering is a keyword list.** It catches the injection styles in the dataset. A cleverly worded attack could pass it, which is why the real protection is that no tool trusts text for anything important.
- **Clarifying questions are prompt-driven**, so a weak model may act when it should ask. Measured by the evals, not guaranteed.
- **Tool parameter names** (`restaurant_id`, `dish_id`, `quantity`, `confirmation_id`, `order_id`) are my choice. The brief gives tool names only.
- **Rate limiting is in memory** and per process. Fine for one instance, not for several.
- **The eval-token endpoint** lets anyone create users. Required by the brief, but off (`ENABLE_EVAL_TOKEN=0`) in a real product.
- **Not built:** voice, group orders, time/weather suggestions (the bonus items). Hinglish works only as far as the model handles it.
