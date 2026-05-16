#!/usr/bin/env python3
"""
DAC Inception Testnet - Auto Bot (Single Wallet)
Chain: DAC Testnet (Chain ID 21894)
RPC: https://rpctest.dachain.tech
"""

import os
import requests
import json
import time
import sys
from pathlib import Path
from web3 import Web3
from dotenv import load_dotenv

# Load .env
load_dotenv(Path(__file__).parent / ".env")

# Config
RPC_URL = "https://rpctest.dachain.tech"
BASE_URL = "https://inception.dachain.io"
EXPLORER = "https://exptest.dachain.tech"
CHAIN_ID = 21894

# Contracts
QE_EXCHANGE = "0x3691A78bE270dB1f3b1a86177A8f23F89A8Cef24"
RANK_BADGE = "0xB36ab4c2Bd6aCfC36e9D6c53F39F4301901Bd647"

# Wallet from env
PRIVATE_KEY = os.environ.get("PRIVATE_KEY", "")
REFERRAL_CODE = os.environ.get("REFERRAL_CODE", "")

w3 = Web3(Web3.HTTPProvider(RPC_URL))
account = w3.eth.account.from_key(PRIVATE_KEY)
WALLET = account.address
print(f"[+] Wallet: {WALLET}")
print(f"[+] Chain ID: {CHAIN_ID}")

# Session
s = requests.Session()
s.headers.update({
    "Accept": "application/json, text/plain, */*",
    "Origin": BASE_URL,
    "Referer": f"{BASE_URL}/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/125.0.0.0 Safari/537.36",
})

def get_csrf():
    """Get CSRF token from cookie"""
    r = s.get(f"{BASE_URL}/csrf/")
    csrf = s.cookies.get("csrftoken", "")
    if csrf:
        s.headers["X-CSRFToken"] = csrf
    print(f"[+] CSRF: {csrf[:20]}..." if csrf else "[!] No CSRF token")
    return csrf

def api_post(path, data=None):
    """POST to API with CSRF"""
    url = f"{BASE_URL}{path}"
    r = s.post(url, json=data, headers={"Content-Type": "application/json"})
    return r

def api_get(path):
    """GET from API"""
    url = f"{BASE_URL}{path}"
    r = s.get(url)
    return r

def login():
    """Auth with wallet"""
    print(f"\n[*] Logging in with wallet: {WALLET}")
    r = api_post("/api/auth/wallet/", {"wallet_address": WALLET})
    print(f"[+] Auth: {r.status_code} {r.text[:200]}")
    return r.status_code == 200

def get_profile():
    """Get user profile"""
    r = api_get("/api/inception/profile/")
    if r.status_code == 200:
        data = r.json()
        print(f"\n[+] Profile:")
        print(f"    Username: {data.get('username', 'N/A')}")
        print(f"    QE Balance: {data.get('qe_balance', 0)}")
        print(f"    Level: {data.get('level', 0)}")
        print(f"    Streak: {data.get('streak_days', 0)}")
        print(f"    Badges: {len(data.get('badges', []))}")
        return data
    else:
        print(f"[!] Profile failed: {r.status_code} {r.text[:200]}")
        return None

def claim_faucet():
    """Claim testnet DACC from faucet"""
    print(f"\n[*] Claiming faucet...")
    r = api_post("/api/inception/faucet/")
    if r.status_code == 200:
        data = r.json()
        dispense_id = data.get("dispense_id")
        print(f"[+] Faucet claimed! dispense_id: {dispense_id}")
        # Wait for confirmation
        if dispense_id:
            for i in range(10):
                time.sleep(3)
                sr = api_get(f"/api/inception/faucet/status/{dispense_id}/")
                if sr.status_code == 200:
                    status = sr.json()
                    if status.get("status") == "success":
                        print(f"[+] DACC received!")
                        return True
                    elif status.get("status") == "failed":
                        print(f"[!] Faucet failed: {status.get('error')}")
                        return False
            print(f"[*] Faucet pending (will arrive later)")
        return True
    else:
        print(f"[!] Faucet: {r.status_code} {r.text[:200]}")
        return False

def sync_chain():
    """Sync on-chain data"""
    print(f"\n[*] Syncing chain...")
    r = api_post("/api/inception/sync/")
    print(f"[+] Sync: {r.status_code} {r.text[:100]}")
    return r.status_code == 200

def claim_badge():
    """Claim early badge"""
    print(f"\n[*] Claiming badge...")
    r = api_post("/api/inception/claim-badge/")
    print(f"[+] Badge: {r.status_code} {r.text[:200]}")
    return r.status_code == 200

def visit_explorer():
    """Complete visit explorer task"""
    print(f"\n[*] Visiting explorer...")
    r = api_post("/api/inception/visit/explorer/")
    print(f"[+] Explorer: {r.status_code} {r.text[:100]}")
    return r.status_code == 200

def complete_task(task_name, extra=None):
    """Complete a generic task"""
    data = {"task": task_name}
    if extra:
        data.update(extra)
    r = api_post("/api/inception/task/", data)
    print(f"  Task '{task_name}': {r.status_code} {r.text[:100]}")
    return r.status_code == 200

def open_crate():
    """Open a crate for rewards"""
    print(f"\n[*] Opening crate...")
    r = api_post("/api/inception/crate/open/")
    if r.status_code == 200:
        data = r.json()
        reward = data.get("reward", {})
        print(f"[+] Crate reward: {reward}")
        return True
    else:
        print(f"[!] Crate: {r.status_code} {r.text[:200]}")
        return False

def get_nonce():
    """Get nonce accounting for pending txs"""
    return w3.eth.get_transaction_count(WALLET, 'pending')

def wait_tx(tx_hash, label="TX"):
    """Wait for TX with retries"""
    for attempt in range(3):
        try:
            receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=90)
            print(f"[+] {label} confirmed! Block: {receipt['blockNumber']}")
            return receipt
        except Exception as e:
            if attempt < 2:
                print(f"  [*] Retry waiting ({attempt+1})...")
                time.sleep(5)
            else:
                print(f"  [!] {label} receipt timeout, TX may still be pending")
                return None

def burn_for_qe(amount_dacc):
    """Burn DACC for QE on-chain"""
    print(f"\n[*] Burning {amount_dacc} DACC for QE...")
    
    contract = w3.eth.contract(
        address=Web3.to_checksum_address(QE_EXCHANGE),
        abi=[{"inputs":[],"name":"burnForQE","outputs":[],"stateMutability":"payable","type":"function"}]
    )
    
    try:
        nonce = get_nonce()
        gas_price = w3.eth.gas_price
        tx = contract.functions.burnForQE().build_transaction({
            'from': WALLET,
            'value': w3.to_wei(amount_dacc, 'ether'),
            'gas': 150000,
            'gasPrice': int(gas_price * 1.2),
            'nonce': nonce,
            'chainId': CHAIN_ID,
        })
        
        signed = w3.eth.account.sign_transaction(tx, PRIVATE_KEY)
        tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
        print(f"[+] Burn TX: {tx_hash.hex()}")
        
        receipt = wait_tx(tx_hash, "Burn")
        if receipt:
            r = api_post("/api/inception/exchange/confirm-burn/", {"tx_hash": tx_hash.hex()})
            print(f"[+] Backend confirm: {r.status_code} {r.text[:200]}")
        return True
    except Exception as e:
        print(f"[!] Burn failed: {e}")
        return False

def stake_dacc(amount_dacc):
    """Stake DACC on-chain"""
    print(f"\n[*] Staking {amount_dacc} DACC...")
    
    contract = w3.eth.contract(
        address=Web3.to_checksum_address(QE_EXCHANGE),
        abi=[{"inputs":[],"name":"stake","outputs":[],"stateMutability":"payable","type":"function"}]
    )
    
    try:
        nonce = get_nonce()
        gas_price = w3.eth.gas_price
        tx = contract.functions.stake().build_transaction({
            'from': WALLET,
            'value': w3.to_wei(amount_dacc, 'ether'),
            'gas': 150000,
            'gasPrice': int(gas_price * 1.2),
            'nonce': nonce,
            'chainId': CHAIN_ID,
        })
        
        signed = w3.eth.account.sign_transaction(tx, PRIVATE_KEY)
        tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
        print(f"[+] Stake TX: {tx_hash.hex()}")
        
        receipt = wait_tx(tx_hash, "Stake")
        if receipt:
            r = api_post("/api/inception/exchange/confirm-stake/", {"tx_hash": tx_hash.hex()})
            print(f"[+] Backend confirm: {r.status_code} {r.text[:200]}")
        return True
    except Exception as e:
        print(f"[!] Stake failed: {e}")
        return False

def send_dacc(to_address, amount):
    """Send DACC to another address (for tx activity)"""
    print(f"\n[*] Sending {amount} DACC to {to_address[:12]}...")
    try:
        nonce = get_nonce()
        gas_price = w3.eth.gas_price
        tx = {
            'from': WALLET,
            'to': Web3.to_checksum_address(to_address),
            'value': w3.to_wei(amount, 'ether'),
            'gas': 21000,
            'gasPrice': int(gas_price * 1.2),
            'nonce': nonce,
            'chainId': CHAIN_ID,
        }
        signed = w3.eth.account.sign_transaction(tx, PRIVATE_KEY)
        tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
        receipt = wait_tx(tx_hash, "Send")
        print(f"[+] Sent! TX: {tx_hash.hex()}")
        return True
    except Exception as e:
        print(f"[!] Send failed: {e}")
        return False

def get_balance():
    """Check DACC balance"""
    bal = w3.eth.get_balance(WALLET)
    dacc = w3.from_wei(bal, 'ether')
    print(f"[+] Balance: {dacc} DACC")
    return float(dacc)

def run():
    print("=" * 60)
    print("  DAC Inception Testnet - Auto Bot")
    print("=" * 60)
    
    # 1. Get CSRF token
    get_csrf()
    
    # 2. Login
    if not login():
        print("[!] Login failed, exiting")
        sys.exit(1)
    
    # 3. Check balance
    bal = get_balance()
    
    # 4. Get profile
    profile = get_profile()
    
    # 5. Claim badge
    claim_badge()
    
    # 6. Claim faucet
    claim_faucet()
    time.sleep(2)
    
    # 7. Sync chain
    sync_chain()
    
    # 8. Visit explorer
    visit_explorer()
    
    # 9. Open crates
    for i in range(5):
        if not open_crate():
            break
        time.sleep(1)
    
    # 10. Check balance again and do on-chain if we have DACC
    bal = get_balance()
    if bal > 2:
        # Burn some for QE
        burn_for_qe(1.0)
        time.sleep(10)  # Wait for backend to index
        
        # Stake some
        stake_dacc(1.0)
        time.sleep(10)
        
        # Send to self (generates tx activity)
        send_dacc(WALLET, 0.001)
        time.sleep(5)
    
    # 11. Try recover burns (backend may need time to see TXs)
    print("\n[*] Triggering burn recovery...")
    r = api_post("/api/inception/exchange/recover-burns/")
    print(f"[+] Recover: {r.status_code} {r.text[:100]}")
    
    # 12. Sync again
    sync_chain()
    
    # 13. Final profile
    get_profile()
    
    print("\n[*] All tasks completed!")

if __name__ == "__main__":
    run()
