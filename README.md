# Prediction Market Execution Showcase

**What happens when an exchange accepts an order but the client never gets the acknowledgment?** Retrying blindly can create a second order. This demo shows how to recover the first order instead.

## Project case study

I built a Python execution engine for prediction markets to track orders and positions as market data and execution updates arrive independently. The main design challenge was distinguishing a quote, an accepted order, and a confirmed fill. A submission timeout means the outcome is **unknown**, not that the order failed.

The private engine uses REST, WebSockets, and SQLite. It records order intent before submission, reconciles uncertain orders and positions at startup before allowing new entries, and keeps order tracking separate from a limited pool of order-book subscriptions. A resting order can release its book slot without dropping execution updates.

## What this repo demonstrates

This is a standalone recreation of the recovery pattern, not production source. A simulated exchange accepts an order and drops the acknowledgment. The client restarts, reads its SQLite journal, and looks up the order using the original client order ID instead of submitting again. The mock exchange does **not** deduplicate submits, so the test verifies that the client itself avoids the duplicate.

```mermaid
flowchart LR
    A[Write intent to SQLite] --> B[Submit once]
    B -->|Acknowledgment lost| C[Restart and read pending intent]
    C --> D[Look up original client order ID]
    D -->|Found| E[Record accepted order]
    D -->|Not visible yet| F[Keep pending; do not resubmit]
```

## AI assistance

This offline demo was created with AI assistance to illustrate the order-recovery design of my private trading bot.

## Run it

Requires Python 3.10+. No packages, credentials, network access, or real orders.

```sh
python3 demo.py
python3 -m unittest -v
```

Expected output:

```text
Submission: PENDING (acknowledgment lost)
After restart: ACCEPTED (sim-1)
Exchange submit calls: 1
```

The tests cover a normal acknowledgment, a restart after an acknowledgment is lost, and a lookup that returns nothing until the exchange makes the order visible. The demo stops at order acceptance: it does not simulate fills, trading strategies, or performance. An unresolved intent stays pending for later reconciliation rather than assuming a missing lookup means the order never arrived.
