from datetime import UTC, datetime, timedelta
from decimal import Decimal
import pytest
from father.strategies import prequel, poopec_2
from father.reporting import performance, DAY
from poopec_2.signals import spot_signals, STEP
from poopec_2.option_levels import option_levels_confirm

@pytest.mark.parametrize("price,target,wall,allowed", [
    (10000, 10400, 10500, True), (10000,10401,10500,False),
    (10000, 9600, 9500, True), (10000,9599,9500,False),
    (10000, 10500, 10300, False)])
def test_unchanged_target_border(price,target,wall,allowed):
    assert option_levels_confirm(Decimal(price), [Decimal(wall)],Decimal(target)) is allowed

def test_missing_options_block(monkeypatch):
    monkeypatch.setattr(poopec_2.Options,"current",lambda self: ())
    assert not poopec_2.confirm(10000,11000)

@pytest.mark.parametrize("age,value,side", [(1,61,1),(1,39,-1),(1,40,0),(1,60,0),(11,70,0)])
def test_book_only(monkeypatch,age,value,side):
    now = datetime.now(UTC)
    def latest(name):
        assert name == "book"
        return now.timestamp()-age,value
    monkeypatch.setattr(prequel,"latest",latest)
    assert prequel.direction(now)==side

def test_five_elapsed_hours(monkeypatch):
    sample = datetime(2026,1,1,12,tzinfo=UTC)
    end = int(sample.timestamp()*1000)
    start = int((sample-timedelta(hours=5,minutes=5)).timestamp()*1000)
    rows = [[t,95,96,94,95] for t in range(start-STEP,end,STEP)]
    rows[0][2] = 220
    rows[1][2] = 100
    rows[-1][2] = 100
    monkeypatch.setattr("poopec_2.signals.spot_rows",lambda *args:rows)
    assert spot_signals(None,sample,14)[0] is True
    rows.pop(1)
    assert spot_signals(None,sample,14)[0] is None

def test_account_flows_and_partial_closes():
    result = performance([(0,100,10),(DAY,150,10),(2*DAY,140,20)],
                         [(1,"TRANSFER_IN",50,10,None,"0"),(2,"TRADE",-1,None,"Buy","2"),
                          (3,"TRADE",2,None,"Sell","1"),(4,"TRADE",1,None,"Sell","1")])
    assert result["closed_positions"] == result["wins"] == 1
    assert result["pnl"] == -10
    assert result["btc_hold_value"] == 300
    assert result["max_drawdown_pct"] == pytest.approx(100/15)

def test_book_archive_receives_snapshot_and_every_delta(monkeypatch):
    from contextlib import nullcontext
    import json
    from unittest.mock import Mock
    from father.oscillators import book
    topic = "orderbook.50.BTCUSDT"
    messages = [
        {"type":"snapshot","topic":topic,"ts":1000,"data":{"b":[["10","2"]],"a":[["11","1"]]}},
        {"type":"delta","topic":topic,"ts":1010,"data":{"b":[["10","0"],["9","1"]],"a":[]}},
        {"type":"snapshot","topic":topic,"ts":1020,"data":{"b":[["5","1"]],"a":[["6","2"]]}}]
    socket = Mock()
    socket.recv.side_effect = [json.dumps(msg) for msg in messages] + [EOFError()]
    monkeypatch.setattr(book,"connect",lambda url:nullcontext(socket))
    stored = []
    monkeypatch.setattr(book,"publish",lambda *args:stored.append(args))
    with pytest.raises(EOFError):
        book.run()
    assert [row[1] for row in stored] == [1,1.01,1.02]
    assert [row[2] for row in stored] == pytest.approx([2000/31,45,500/17])
