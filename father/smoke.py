"""Read-only VPS checks for one strategy's configured Bybit account."""

from poopec_prequel.client import BybitDemoClient


def check(client: BybitDemoClient) -> str:
    stage = "authenticated key and derivatives permissions"
    try:
        key = client._request("GET", "/v5/user/query-api")
        uid = str(key["userID"])
        permissions = key["permissions"]["ContractTrade"]
        if (not uid.isdecimal() or int(uid) <= 0 or str(key["readOnly"]) != "0"
                or not {"Order", "Position"}.issubset(permissions)):
            raise ValueError
        stage = "unified USDT wallet"
        wallet = client._request("GET", "/v5/account/wallet-balance",
                                 {"accountType": "UNIFIED", "coin": "USDT"})
        if wallet["list"][0]["accountType"] != "UNIFIED":
            raise ValueError
        stage = "BTCUSDT instrument and price"
        info = client.instruments("BTCUSDT")
        price = client.last_price("BTCUSDT")
        if info["symbol"] != "BTCUSDT" or info["status"] != "Trading" or not price.is_finite() or price <= 0:
            raise ValueError
        stage = "position and open-order reads"
        client.position("BTCUSDT")
        client.has_open_orders("BTCUSDT")
    except Exception:
        # Exchange error bodies can include request details.
        raise RuntimeError(f"VPS smoke check failed at {stage}") from None
    return uid
