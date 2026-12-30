from decimal import Decimal
from unittest.mock import Mock
import pytest
from father import cli, smoke
from poopec_prequel.client import BybitDemoClient


def client():
    api = Mock(spec=BybitDemoClient)
    api._request.side_effect = [
        {"userID": 42, "readOnly": 0, "permissions": {"ContractTrade": ["Order", "Position"]}},
        {"list": [{"accountType": "UNIFIED"}]},
    ]
    api.instruments.return_value = {"symbol": "BTCUSDT", "status": "Trading"}
    api.last_price.return_value = Decimal(1000)
    return api


def test_smoke_uses_reads_only():
    api = client()
    assert smoke.check(api) == "42"
    assert all(call.args[0] == "GET" for call in api._request.call_args_list)
    api.tunnel_market_order.assert_not_called()
    api.tunnel_leverage.assert_not_called()


def test_runtime_blocks_before_executor(monkeypatch):
    api = client()
    api.has_open_orders.side_effect = RuntimeError("sensitive exchange detail")
    monkeypatch.setattr(cli, "account", lambda name: api)
    executor = Mock()
    monkeypatch.setattr(cli, "TunnelDemoBot", executor)
    with pytest.raises(RuntimeError, match="position and open-order reads") as error:
        cli.trade("prequel")
    assert "sensitive" not in str(error.value)
    executor.assert_not_called()


def test_fleet_checks_every_configured_file(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    for name in ("prequel", "poopec_2", "poopec_3"):
        (tmp_path / f"{name}.env").touch()
    def configured(name):
        if name == "poopec_2":
            raise ValueError("Missing credentials")
        api = client()
        api.base_url = "demo"
        return api
    monkeypatch.setattr(cli, "account", configured)
    monkeypatch.setattr("sys.argv", ["botfather", "smoke"])
    with pytest.raises(SystemExit):
        cli.main()
    output = capsys.readouterr().out
    assert "Missing credentials" in output and "Shares a Bybit account" in output
    assert all(name in output for name in ("prequel", "poopec_2", "poopec_3"))
