"""
execution/bybit_executor.py: Dedicated Bybit Exchange Execution Module.
Connects securely to Bybit (Testnet / Mainnet) via CCXT.
CRITICAL MANDATE: Agents never touch or leak keys. Every order MUST have prior approval from risk/engine.py.
"""
import os
import sys
import json
import ccxt
from typing import Dict, Any, Optional

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

CONFIG_ENV = os.path.join(PROJECT_ROOT, "config.env")


def load_bybit_credentials() -> Dict[str, str]:
    """
    Safely parses config.env without printing secrets to logs or chat.
    """
    creds = {"apiKey": "", "secret": "", "testnet": "true"}
    if os.path.exists(CONFIG_ENV):
        with open(CONFIG_ENV, "r") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip("'\"")
                    if k in ["BYBIT_API_KEY", "API_KEY"]:
                        creds["apiKey"] = v
                    elif k in ["BYBIT_API_SECRET", "API_SECRET"]:
                        creds["secret"] = v
                    elif k in ["BYBIT_TESTNET", "TESTNET"]:
                        creds["testnet"] = v.lower()
    return creds


def get_bybit_client() -> Optional[ccxt.bybit]:
    creds = load_bybit_credentials()
    if not creds["apiKey"] or not creds["secret"]:
        return None

    is_testnet = creds["testnet"] in ["true", "1", "yes"]
    ex = ccxt.bybit({
        "apiKey": creds["apiKey"],
        "secret": creds["secret"],
        "enableRateLimit": True,
        "options": {
            "defaultType": "linear"  # USDT Perpetual Contracts
        }
    })
    if is_testnet:
        ex.set_sandbox_mode(True)
    return ex


def check_bybit_account_health() -> Dict[str, Any]:
    """
    Validates API key connectivity and returns portfolio balances without exposing keys.
    """
    ex = get_bybit_client()
    if not ex:
        return {"status": "NO_KEYS", "message": f"API keys not configured in {CONFIG_ENV}"}

    try:
        balance = ex.fetch_balance()
        usdt_total = balance.get("USDT", {}).get("total", 0.0)
        usdt_free = balance.get("USDT", {}).get("free", 0.0)
        is_sandbox = ex.is_sandbox_mode_enabled if hasattr(ex, "is_sandbox_mode_enabled") else False
        return {
            "status": "CONNECTED",
            "mode": "TESTNET" if is_sandbox else "MAINNET",
            "total_usdt": round(usdt_total, 2),
            "free_usdt": round(usdt_free, 2)
        }
    except Exception as e:
        return {"status": "ERROR", "message": str(e)}


def execute_approved_proposal(
    symbol: str,
    side: str,
    qty: float,
    stop_price: float,
    take_profit: float
) -> Dict[str, Any]:
    """
    Sends an already risk-approved order to Bybit with automated Stop Loss and Take Profit attached.
    """
    ex = get_bybit_client()
    if not ex:
        return {"status": "ERROR", "message": "Exchange client not initialized"}

    try:
        order_side = side.lower()
        params = {
            "stopLoss": str(stop_price),
            "takeProfit": str(take_profit),
            "timeInForce": "GTC"
        }
        order = ex.create_order(
            symbol=symbol,
            type="market",
            side=order_side,
            amount=qty,
            params=params
        )
        return {
            "status": "FILLED",
            "order_id": order.get("id"),
            "price": order.get("price"),
            "amount": order.get("amount")
        }
    except Exception as e:
        return {"status": "REJECTED", "message": str(e)}
