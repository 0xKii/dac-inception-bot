#!/usr/bin/env python3
"""
DAC Inception Testnet - Multi-Wallet Bot
Chain: DAC Testnet (Chain ID 21894)
RPC: https://rpctest.dachain.tech
Processes 100 wallets with proxy rotation.
"""

import requests
import json
import time
import sys
import os
import random
import logging
from datetime import datetime
from web3 import Web3

# ============ CONFIG ============
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / ".env")

RPC_URL = "https://rpctest.dachain.tech"
BASE_URL = "https://inception.dachain.io"
EXPLORER = "https://exptest.dachain.tech"
CHAIN_ID = 21894
REFERRAL_CODE = os.environ.get("REFERRAL_CODE", "")

QE_EXCHANGE = "0x3691A78bE270dB1f3b1a86177A8f23F89A8Cef24"

WALLETS_FILE = os.environ.get("WALLETS_FILE", str(Path(__file__).parent / "wallets.json"))
PROXIES_FILE = os.environ.get("PROXIES_FILE", str(Path(__file__).parent / "proxies.txt"))
PROGRESS_FILE = "/root/dachain-bot/progress_multi.json"
LOG_FILE = "/root/dachain-bot/bot_multi.log"

DELAY_MIN = 10
DELAY_MAX = 20

# ============ LOGGING ============
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("dac_multi")

# ============ WEB3 (direct, no proxy) ============
w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 30}))


def load_wallets():
    with open(WALLETS_FILE, "r") as f:
        return json.load(f)


def load_proxies():
    with open(PROXIES_FILE, "r") as f:
        return [line.strip() for line in f if line.strip()]


def load_progress():
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, "r") as f:
            return json.load(f)
    return {}


def save_progress(progress):
    with open(PROGRESS_FILE, "w") as f:
        json.dump(progress, f, indent=2)


def get_proxy_for_wallet(wallet_index, proxies):
    """Rotate proxies: wallet_index % num_proxies"""
    if not proxies:
        return None
    return proxies[wallet_index % len(proxies)]


def create_session(proxy_url):
    """Create a requests session with proxy configured"""
    s = requests.Session()
    if proxy_url:
        s.proxies = {
            "http": proxy_url,
            "https": proxy_url,
        }
    s.headers.update({
        "Accept": "application/json, text/plain, */*",
        "Origin": BASE_URL,
        "Referer": f"{BASE_URL}/",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    })
    # Set referral cookie
    s.cookies.set("ref_code", REFERRAL_CODE, domain="inception.dachain.io", path="/")
    return s


def get_csrf(session):
    """Get CSRF token"""
    try:
        session.get(f"{BASE_URL}/csrf/", timeout=30)
        csrf = session.cookies.get("csrftoken", "")
        if csrf:
            session.headers["X-CSRFToken"] = csrf
        return csrf
    except Exception as e:
        log.error(f"  CSRF failed: {e}")
        return ""


def api_post(session, path, data=None):
    """POST to API"""
    url = f"{BASE_URL}{path}"
    try:
        r = session.post(url, json=data, headers={"Content-Type": "application/json"}, timeout=30)
        return r
    except Exception as e:
        log.error(f"  POST {path} failed: {e}")
        return None


def api_get(session, path):
    """GET from API"""
    url = f"{BASE_URL}{path}"
    try:
        r = session.get(url, timeout=30)
        return r
    except Exception as e:
        log.error(f"  GET {path} failed: {e}")
        return None


def login(session, address):
    """Auth with wallet"""
    r = api_post(session, "/api/auth/wallet/", {"wallet_address": address})
    if r and r.status_code == 200:
        log.info(f"  Login OK")
        return True
    else:
        status = r.status_code if r else "NO_RESPONSE"
        text = r.text[:200] if r else ""
        log.error(f"  Login FAILED: {status} {text}")
        return False


def claim_badge(session):
    """Claim early badge (one-time)"""
    r = api_post(session, "/api/inception/claim-badge/")
    if r:
        log.info(f"  Badge: {r.status_code} {r.text[:100]}")
        return r.status_code == 200
    return False


def claim_faucet(session):
    """Claim DACC from faucet"""
    r = api_post(session, "/api/inception/faucet/")
    if r and r.status_code == 200:
        data = r.json()
        dispense_id = data.get("dispense_id")
        log.info(f"  Faucet claimed, dispense_id: {dispense_id}")
        # Wait for confirmation (max 30s)
        if dispense_id:
            for i in range(5):
                time.sleep(5)
                sr = api_get(session, f"/api/inception/faucet/status/{dispense_id}/")
                if sr and sr.status_code == 200:
                    status = sr.json()
                    if status.get("status") == "success":
                        log.info(f"  Faucet: DACC received!")
                        return True
                    elif status.get("status") == "failed":
                        log.warning(f"  Faucet failed: {status.get('error')}")
                        return False
            log.info(f"  Faucet: pending (will arrive later)")
        return True
    else:
        status = r.status_code if r else "NO_RESPONSE"
        text = r.text[:200] if r else ""
        log.warning(f"  Faucet: {status} {text}")
        return False


def visit_explorer(session):
    """Visit explorer task"""
    r = api_post(session, "/api/inception/visit/explorer/")
    if r:
        log.info(f"  Explorer: {r.status_code} {r.text[:80]}")
        return r.status_code == 200
    return False


def open_crates(session, max_crates=5):
    """Open crates for QE"""
    opened = 0
    for i in range(max_crates):
        r = api_post(session, "/api/inception/crate/open/")
        if r and r.status_code == 200:
            data = r.json()
            reward = data.get("reward", {})
            log.info(f"  Crate {i+1}: {reward}")
            opened += 1
            time.sleep(1)
        else:
            status = r.status_code if r else "NO_RESPONSE"
            text = r.text[:100] if r else ""
            log.info(f"  Crate {i+1}: stopped ({status} {text})")
            break
    return opened


def sync_chain(session):
    """Sync on-chain data"""
    r = api_post(session, "/api/inception/sync/")
    if r:
        log.info(f"  Sync: {r.status_code} {r.text[:80]}")
        return r.status_code == 200
    return False


def get_profile(session):
    """Get profile stats"""
    r = api_get(session, "/api/inception/profile/")
    if r and r.status_code == 200:
        data = r.json()
        log.info(f"  Profile: QE={data.get('qe_balance', 0)} Level={data.get('level', 0)} Streak={data.get('streak_days', 0)}")
        return data
    return None


def get_balance(address):
    """Check DACC balance (direct RPC, no proxy)"""
    try:
        bal = w3.eth.get_balance(Web3.to_checksum_address(address))
        return float(w3.from_wei(bal, 'ether'))
    except Exception as e:
        log.error(f"  Balance check failed: {e}")
        return 0.0


def get_nonce(address):
    """Get nonce for address"""
    return w3.eth.get_transaction_count(Web3.to_checksum_address(address), 'pending')


def check_rpc():
    """Quick RPC health check"""
    try:
        w3.eth.block_number
        return True
    except:
        return False


def wait_tx(tx_hash, label="TX"):
    """Wait for TX confirmation with very short timeout - don't block"""
    try:
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=15)
        log.info(f"  {label} confirmed, block: {receipt['blockNumber']}")
        return receipt
    except Exception:
        log.info(f"  {label} sent OK, not waiting for receipt (RPC slow)")
        return None


def burn_for_qe(session, private_key, address, amount_dacc):
    """Burn DACC for QE on-chain"""
    log.info(f"  Burning {amount_dacc} DACC for QE...")
    contract = w3.eth.contract(
        address=Web3.to_checksum_address(QE_EXCHANGE),
        abi=[{"inputs": [], "name": "burnForQE", "outputs": [], "stateMutability": "payable", "type": "function"}]
    )
    try:
        nonce = get_nonce(address)
        gas_price = w3.eth.gas_price
        tx = contract.functions.burnForQE().build_transaction({
            'from': Web3.to_checksum_address(address),
            'value': w3.to_wei(amount_dacc, 'ether'),
            'gas': 150000,
            'gasPrice': int(gas_price * 1.2),
            'nonce': nonce,
            'chainId': CHAIN_ID,
        })
        # Normalize private key
        pk = private_key if private_key.startswith("0x") else f"0x{private_key}"
        signed = w3.eth.account.sign_transaction(tx, pk)
        tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
        log.info(f"  Burn TX: {tx_hash.hex()}")
        receipt = wait_tx(tx_hash, "Burn")
        if receipt:
            r = api_post(session, "/api/inception/exchange/confirm-burn/", {"tx_hash": tx_hash.hex()})
            if r:
                log.info(f"  Burn confirm: {r.status_code} {r.text[:150]}")
        return True
    except Exception as e:
        log.error(f"  Burn failed: {e}")
        return False


def stake_dacc(session, private_key, address, amount_dacc):
    """Stake DACC on-chain"""
    log.info(f"  Staking {amount_dacc} DACC...")
    contract = w3.eth.contract(
        address=Web3.to_checksum_address(QE_EXCHANGE),
        abi=[{"inputs": [], "name": "stake", "outputs": [], "stateMutability": "payable", "type": "function"}]
    )
    try:
        nonce = get_nonce(address)
        gas_price = w3.eth.gas_price
        tx = contract.functions.stake().build_transaction({
            'from': Web3.to_checksum_address(address),
            'value': w3.to_wei(amount_dacc, 'ether'),
            'gas': 150000,
            'gasPrice': int(gas_price * 1.2),
            'nonce': nonce,
            'chainId': CHAIN_ID,
        })
        pk = private_key if private_key.startswith("0x") else f"0x{private_key}"
        signed = w3.eth.account.sign_transaction(tx, pk)
        tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
        log.info(f"  Stake TX: {tx_hash.hex()}")
        receipt = wait_tx(tx_hash, "Stake")
        if receipt:
            r = api_post(session, "/api/inception/exchange/confirm-stake/", {"tx_hash": tx_hash.hex()})
            if r:
                log.info(f"  Stake confirm: {r.status_code} {r.text[:150]}")
        return True
    except Exception as e:
        log.error(f"  Stake failed: {e}")
        return False


def send_to_self(private_key, address, amount=0.001):
    """Send DACC to self for TX activity"""
    log.info(f"  Sending {amount} DACC to self...")
    try:
        nonce = get_nonce(address)
        gas_price = w3.eth.gas_price
        tx = {
            'from': Web3.to_checksum_address(address),
            'to': Web3.to_checksum_address(address),
            'value': w3.to_wei(amount, 'ether'),
            'gas': 21000,
            'gasPrice': int(gas_price * 1.2),
            'nonce': nonce,
            'chainId': CHAIN_ID,
        }
        pk = private_key if private_key.startswith("0x") else f"0x{private_key}"
        signed = w3.eth.account.sign_transaction(tx, pk)
        tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
        log.info(f"  Self-send TX: {tx_hash.hex()}")
        wait_tx(tx_hash, "Self-send")
        return True
    except Exception as e:
        log.error(f"  Self-send failed: {e}")
        return False


def process_wallet(wallet, proxy_url, progress):
    """Process a single wallet through all tasks"""
    wallet_id = wallet["id"]
    address = wallet["address"]
    private_key = wallet["private_key"]
    today = datetime.utcnow().strftime("%Y-%m-%d")

    wallet_key = f"wallet_{wallet_id}"
    if wallet_key not in progress:
        progress[wallet_key] = {}

    wallet_progress = progress[wallet_key]
    last_run = wallet_progress.get("last_run", "")

    log.info(f"{'='*60}")
    log.info(f"[Wallet #{wallet_id}] {address}")
    log.info(f"  Proxy: {proxy_url.split('@')[1] if proxy_url and '@' in proxy_url else 'none'}")
    log.info(f"  Last run: {last_run or 'never'}")

    # Create session with proxy
    session = create_session(proxy_url)

    # 1. Get CSRF
    csrf = get_csrf(session)
    if not csrf:
        log.error(f"  [!] No CSRF token, skipping wallet")
        wallet_progress["last_error"] = "no_csrf"
        return False

    # 2. Login
    if not login(session, address):
        wallet_progress["last_error"] = "login_failed"
        return False

    # 3. Claim badge (one-time)
    if not wallet_progress.get("badge_claimed"):
        claim_badge(session)
        wallet_progress["badge_claimed"] = True
        time.sleep(1)

    # 4. Claim faucet (24h cooldown)
    if last_run != today:
        claim_faucet(session)
        time.sleep(2)

    # 5. Visit explorer
    visit_explorer(session)
    time.sleep(1)

    # 6. Open crates (max 5/day)
    if last_run != today:
        open_crates(session, max_crates=5)
        time.sleep(1)

    # 7. Sync chain
    sync_chain(session)
    time.sleep(1)

    # 8. On-chain actions (only if balance > 0.5 AND RPC is healthy)
    if not check_rpc():
        log.warning("  RPC down, skipping on-chain actions")
    else:
        balance = get_balance(address)
        log.info(f"  Balance: {balance:.4f} DACC")

        if balance > 0.5:
            # Burn
            burn_amount = min(0.3, balance * 0.2)
            burn_for_qe(session, private_key, address, burn_amount)
            time.sleep(8)

            # Stake
            balance = get_balance(address)
            if balance > 0.3:
                stake_amount = min(0.3, balance * 0.2)
                stake_dacc(session, private_key, address, stake_amount)
                time.sleep(8)

            # Send to self
            balance = get_balance(address)
            if balance > 0.01:
                send_to_self(private_key, address, 0.001)
                time.sleep(5)

        # Recover burns
        r = api_post(session, "/api/inception/exchange/recover-burns/")
        if r:
            log.info(f"  Recover burns: {r.status_code} {r.text[:80]}")

        # Final sync
        sync_chain(session)

    # 9. Get profile
    get_profile(session)

    # Update progress
    wallet_progress["last_run"] = today
    wallet_progress["last_error"] = None
    wallet_progress["runs"] = wallet_progress.get("runs", 0) + 1
    log.info(f"  [✓] Wallet #{wallet_id} completed")
    return True


def main():
    log.info("=" * 60)
    log.info("  DAC Inception Testnet - Multi-Wallet Bot")
    log.info(f"  Started at: {datetime.utcnow().isoformat()}")
    log.info("=" * 60)

    # Load data
    wallets = load_wallets()
    proxies = load_proxies()
    progress = load_progress()

    log.info(f"  Wallets: {len(wallets)}")
    log.info(f"  Proxies: {len(proxies)}")
    log.info("")

    success_count = 0
    fail_count = 0

    for i, wallet in enumerate(wallets):
        try:
            proxy_url = get_proxy_for_wallet(i, proxies)
            result = process_wallet(wallet, proxy_url, progress)
            if result:
                success_count += 1
            else:
                fail_count += 1
        except Exception as e:
            log.error(f"  [!] Wallet #{wallet['id']} exception: {e}")
            fail_count += 1

        # Save progress after each wallet
        save_progress(progress)

        # Delay between wallets (except last)
        if i < len(wallets) - 1:
            delay = random.uniform(DELAY_MIN, DELAY_MAX)
            log.info(f"  Waiting {delay:.1f}s before next wallet...")
            time.sleep(delay)

    log.info("")
    log.info("=" * 60)
    log.info(f"  DONE - Success: {success_count} | Failed: {fail_count}")
    log.info(f"  Finished at: {datetime.utcnow().isoformat()}")
    log.info("=" * 60)


if __name__ == "__main__":
    main()
