# crypto → OpenAccountants: crypto-tax demo

Demonstrates crypto-event classification from a sample transaction history using OpenAccountants sample rules, with an optional live MCP connection.

Default runs use bundled sample responses. Their rates and verdicts are illustrative fixtures, and mock runs label outputs as a bundled sample fixture rather than live accountant sign-off. For live use, check the fetched skill's review status, reviewer, version and review date against the [review method](https://www.openaccountants.com/review-method). A jurisdiction lead's name alone does not establish review. Have a qualified professional review outputs before filing or acting on them.

```
transaction history (exchange CSV / Rotki export / onchain)
  └─ { buy, sell, swap, spend, reward }
        └─ OpenAccountants MCP  →  load the crypto-tax skill
              └─ Verdict:  ⚠️ crypto-to-crypto swap = taxable disposal (no cash needed)   ← the catch
                           ⚠️ spending crypto = taxable disposal
                           ⚠️ staking reward = ordinary income at receipt
                           ✅ long-held sale = long-term gain   ·   ℹ️ buy = not taxable
                 · gain + holding term computed
                 · the skill version's published review record, if present
```

![crypto → OpenAccountants demo](demo.svg)

> Regenerate the visual: `python make_svg.py` (static SVG, no deps) · animated GIF: `brew install vhs && vhs demo.tape`

## Why this one

Crypto tax is where the most-confident wrong assumptions live. The single biggest: *"I didn't cash out, so I don't owe tax."* But in the US a **crypto-to-crypto swap is a disposal at fair value** — taxable the moment you trade ETH for SOL. Same for **spending** crypto, and **staking rewards** are ordinary income on receipt. OpenAccountants is the layer that knows which moves are events and which aren't.

- **The data source = the moves** (exchange, wallet, onchain).
- **OpenAccountants = the tax treatment**, using the loaded rules; check the skill version's review record.

## What it shows

A sample history run through the OpenAccountants MCP:

| Event | Verdict |
|---|---|
| Buy ETH with cash | ℹ️ Not taxable — sets cost basis |
| **Swap ETH → SOL** | ⚠️ **Taxable disposal — short-term gain (no cash received)** |
| **Spend ETH on a purchase** | ⚠️ **Taxable disposal** |
| Staking reward | ⚠️ Ordinary income at fair value |
| Sell long-held BTC | ✅ Long-term gain |

**The money shot:** the ETH→SOL **swap**. No dollars changed hands, so it *feels* tax-free — but it's a disposal of the ETH at fair value, with a real gain. Catching that (and the "spending crypto is a disposal" one) is exactly the value OpenAccountants adds on top of any wallet or exchange.

## Run it

```bash
git clone https://github.com/openaccountants/crypto-tax-demo
cd crypto-tax-demo
python pipeline.py                      # bundled sample history (mock mode, no keys)
python pipeline.py samples/transactions.json
```

### Go live

```bash
export OA_MCP_TOKEN=...     # OpenAccountants account token (uses live skill content; check review status)
python pipeline.py
```

## Files

| File | Role |
|------|------|
| `pipeline.py` | Orchestrator + CLI: history → OA → verdict report |
| `crypto_client.py` | Normalizes events from an exchange/Rotki/onchain export |
| `oa_client.py` | OpenAccountants MCP JSON-RPC client (live or mock) |
| `crypto_check.py` | Classifies each event → verdict |
| `samples/transactions.json` | A small transaction history |

## Honest notes

- `crypto_check.py` does **classification + gain + term, not an exact tax figure** (which needs total income, filing status, NIIT, wash-sale and specific-ID nuances). Production leans on the full OA skill + an agent step; professional review must be established for the specific skill version and your facts.
- Rules (swap/spend as disposals, rewards as income, >1yr long-term cutoff) are 2025 US treatment; mock mode carries no accountant sign-off. Inspect the actual `get_skill` response and its approval metadata in live mode.

Holding periods use calendar dates. A 28 February 2024 acquisition sold on 28 February 2025 is short-term despite spanning 366 days; selling on 1 March 2025 is long-term. The demo handles ordinary purchases, not inherited property or other special holding-period rules. Source: [IRS Publication 550, Holding Period](https://www.irs.gov/publications/p550#en_US_2025_publink100010540).

Run the offline checks with `python -m unittest discover -s tests -v`.
