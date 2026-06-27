# Trato Operator (LNbits extension)

**Admin UI + wiring** for running a **Mostro protocol operator** on the same LNbits
host: publish your fee (Nostr kind 38385), monitor the instance dashboard, and
(optionally) run the official **`mostrod`** daemon.

This is **not** the Trato trading app — install **Trato** (`trato`) for users to
browse the book and trade. Install **Trato Operator** when **you** want this server
to earn Mostro trade fees and coordinate escrow.

## What you need

| Requirement | Why |
|-------------|-----|
| **LNbits** ≥ 1.0 | Host for both extensions |
| **Trato** extension | Users trade; operator extension only configures the node |
| **mostrod** binary | Official Mostro operator daemon (not rewritten by Trato) |
| **LND or CLN** with **hold invoices** | Mostro escrow: lock seller sats, settle or cancel on release |
| **Nostr relays** | Order events + operator info (38385) |
| **Operator Nostr key** | Published in Settings; separate from user trade keys |

### Funding sources — what works

| LNbits funding source | Run **mostrod** escrow | Trato Operator UI |
|----------------------|------------------------|-------------------|
| **LND** | **Yes** (recommended) | Yes — dashboard shows live active trades |
| **Core Lightning** | **Yes** (if hold invoices enabled) | Yes |
| **phoenixd** | **No** — no hold invoices | Yes — UI works, but escrow cannot run |
| **FakeWallet** | No (dev stub only) | Yes — for local dev / demo instance stats |

**phoenixd on a Raspberry Pi is fine for LNbits + Trato (client)** — automatic
inbound liquidity, low ops. It is **not** a substitute for the operator’s Lightning
node. To **be** the Mostro operator you need **LND/CLN** (same machine or remote).

### phoenixd vs operator (common confusion)

```
phoenixd     →  simple wallet: send/receive, LSP opens channels
mostrod+LND  →  P2P escrow: hold invoices, settle, cancel, disputes
```

You can run **both roles on one host** only if LNbits uses **LND** (or CLN) for the
operator wallet path — not phoenixd alone.

## Instance dashboard

Shows relay offer counts, **live** active trades (non-demo, all wallets on this
instance), practice trade totals, messenger/order-book daemon status, and platforms
on relays (including demo gap-fill visibility for operators).

Practice (demo) trades are stored in SQLite but are **not** Lightning escrow load.

![Trato Operator dashboard](docs/screenshots/operator.png)

Install **Trato** (client) on the same host so users can trade; this extension is
the operator/admin side only. Client UI screenshots: [`https://github.com/arbadacarbaYK/trato/blob/main/README.md`](https://github.com/arbadacarbaYK/trato/blob/main/README.md#screenshots).

## Disputes (coordinator)

When a trader opens a dispute, it appears under **Open disputes** if:

- the trade is **demo** (practice — full take/message/resolve in the UI), or
- the trade uses **your** operator pubkey (same instance mostrod).

Foreign-operator disputes are **not** listed — those solvers earn on their node.

| Action | Demo | Live (your mostrod) |
|--------|------|---------------------|
| See open disputes | Yes | Yes |
| Take + chat | Yes | Yes (timeline mirror) |
| Release / refund escrow | Yes (simulated) | **mostrod** (UI blocks sats moves) |

Trato’s demo path also auto-simulates a practice solver message after the user taps
**Dispute** in the trade dialog so the timeline is not dead.

## Raspberry Pi

| Goal | Suggested stack |
|------|-----------------|
| Family/friends **practise** Trato | Pi + LNbits + phoenixd + Trato (Demo on). **Skip** operator or leave mostrod off. |
| **Run a community Mostro operator** | Pi or VPS + **LND** (neutrino/light) + mostrod + both extensions. Heavier: disk, RAM, channel management. |
| Operator on VPS, Trato on Pi | Possible — point Trato at your operator pubkey in Settings. |

Confirm hold-invoice support after install: Trato **Settings** or
`GET /trato/api/v1/health` → `escrow.hold_invoices_supported`.

## Enable checklist

1. Install [MostroP2P/mostro](https://github.com/MostroP2P/mostro) / `mostrod`.
2. Configure LNbits funding source with **hold invoices** (LND-type).
3. Enable **Trato Operator** in LNbits → set operator pubkey, fee, relays.
4. Enable **mostrod** in Operator Settings when binary is ready.
5. Enable **Trato** for users; they trade in **Demo** until live paths are on.

## Uninstall / stuck trades

See [`https://github.com/arbadacarbaYK/trato/blob/main/docs/ADMIN_UNINSTALL.md`](https://github.com/arbadacarbaYK/trato/blob/main/docs/ADMIN_UNINSTALL.md) — live hold-invoice
funds are on the **operator + Lightning node**, not inside the extension zip.

## More detail

- [`docs/OPERATOR_AND_WALLETS.md`](docs/OPERATOR_AND_WALLETS.md) — phoenixd,
  NWC, fees, architecture
- [`https://github.com/arbadacarbaYK/trato/blob/main/README.md`](https://github.com/arbadacarbaYK/trato/blob/main/README.md) — client extension & funding matrix
- Developers: [`https://github.com/arbadacarbaYK/trato`](https://github.com/arbadacarbaYK/trato)
