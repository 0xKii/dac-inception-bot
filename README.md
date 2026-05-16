# DAC Inception Testnet Bot

Automated task completion bot for [DAC Inception Testnet](https://inception.dachain.io/dashboard).

## Features

- **Single Wallet (`bot.py`)**: Auto-complete all daily tasks for one wallet
- **Multi Wallet (`bot_multi.py`)**: Run 100+ wallets with proxy rotation
- Auto-login via wallet address (no signature required)
- Claim faucet (24h cooldown)
- Open quantum crates (5/day, earn QE)
- Visit explorer task
- On-chain: burn DACC for QE, stake DACC, self-transfer
- Sync chain data
- Claim early badge (one-time)
- Referral code support
- Progress tracking with resume capability
- Proxy rotation (1 proxy per wallet)

## Chain Info

| Field | Value |
|-------|-------|
| Network | DAC Testnet |
| Chain ID | 21894 |
| RPC | https://rpctest.dachain.tech |
| WebSocket | wss://wstest.dachain.tech |
| Explorer | https://exptest.dachain.tech |
| Currency | DACC (18 decimals) |

## Contracts

| Contract | Address |
|----------|---------|
| QE Exchange | `0x3691A78bE270dB1f3b1a86177A8f23F89A8Cef24` |
| Rank Badge | `0xB36ab4c2Bd6aCfC36e9D6c53F39F4301901Bd647` |

## Setup

```bash
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

### Single Wallet

Set `PRIVATE_KEY` in `.env`:

```
PRIVATE_KEY=0xYOUR_PRIVATE_KEY_HERE
REFERRAL_CODE=YOUR_REFERRAL_CODE
```

### Multi Wallet

1. Create `wallets.json` with your wallets:
```json
[
  {"id": 1, "address": "0x...", "private_key": "0x..."},
  {"id": 2, "address": "0x...", "private_key": "0x..."}
]
```

2. Create `proxies.txt` with one proxy per line:
```
http://user:pass@host:port
http://user:pass@host:port
```

3. Set paths in `.env`:
```
WALLETS_FILE=./wallets.json
PROXIES_FILE=./proxies.txt
REFERRAL_CODE=YOUR_REFERRAL_CODE
```

## Usage

### Single Wallet
```bash
python3 bot.py
```

### Multi Wallet
```bash
python3 bot_multi.py
```

For background execution:
```bash
screen -dmS dac python3 -u bot_multi.py
# Check logs
tail -f bot_multi.log
# Attach to screen
screen -r dac
```

## Daily Tasks (Auto)

| Task | Reward | Cooldown |
|------|--------|----------|
| Claim Faucet | DACC tokens | 24h |
| Open Crates | 100-500 QE or DACC | 5/day |
| Visit Explorer | QE | Daily |
| Burn DACC | QE (1000 QE per 1 DACC) | None |
| Stake DACC | QE | None |
| Self-transfer | TX activity | None |
| Sync Chain | Updates profile | None |

## Wallet Generation

To generate fresh wallets:
```python
from eth_account import Account
import json

wallets = []
for i in range(100):
    acct = Account.create()
    wallets.append({
        "id": i + 1,
        "address": acct.address,
        "private_key": acct.key.hex()
    })

with open("wallets.json", "w") as f:
    json.dump(wallets, f, indent=2)
```

## Notes

- New wallets get an Early Badge (+250 QE) on first login
- Faucet has 24h cooldown per wallet
- Crates are limited to 5 opens per 24h
- On-chain actions require DACC balance (claim faucet first, wait for delivery)
- RPC can be slow; bot handles timeouts gracefully
- Backend may delay confirming burn/stake TXs (auto-recovery available)

## Disclaimer

This bot is for testnet use only. Use at your own risk.
