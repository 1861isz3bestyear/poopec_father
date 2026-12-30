import argparse
import fcntl
import hashlib
import importlib
import json
import logging
import os
import pkgutil
import subprocess
from pathlib import Path
from father import clock, oscillators, strategies, smoke
from father.store import ROOT
from poopec_prequel.client import BybitDemoClient
from poopec_prequel.env import load_env
from poopec_prequel.paper_config import PaperBotConfig
from poopec_prequel.tunnel_executor import TunnelDemoBot
from poopec_prequel.tunnel_journal import TunnelJournal

def modules(package):
    return sorted(item.name for item in pkgutil.iter_modules(package.__path__) if not item.name.startswith("_"))

def account(name):
    env = load_env(Path(f"{name}.env"))
    if set(env) - {"BYBIT_API_KEY", "BYBIT_API_SECRET", "BYBIT_ENVIRONMENT"}:
        raise ValueError(f"Unrecognized setting in {name}.env")
    mode = env.get("BYBIT_ENVIRONMENT", "demo")
    urls = {"demo":"https://api-demo.bybit.com","mainnet":"https://api.bybit.com"}
    if not env.get("BYBIT_API_KEY") or not env.get("BYBIT_API_SECRET"):
        raise ValueError(f"Missing credentials in {name}.env")
    if mode not in urls:
        raise ValueError(f"Invalid BYBIT_ENVIRONMENT in {name}.env")
    return BybitDemoClient(env["BYBIT_API_KEY"],env["BYBIT_API_SECRET"],base_url=urls[mode])

def trade(name):
    client = account(name)
    uid = smoke.check(client)
    ROOT.mkdir(exist_ok=True,parents=True,mode=0o700)
    identity = hashlib.sha256((client.base_url + uid).encode()).hexdigest()
    with (ROOT / f"{identity}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        config_file = Path(f"{name}.json")
        config = PaperBotConfig.load(config_file if config_file.exists() else Path("config.json"))
        fingerprint = hashlib.sha256((identity+name+config.to_json()).encode()).hexdigest()
        journal = TunnelJournal(path=ROOT / f"{name}.sqlite", fingerprint=fingerprint)
        plugin = importlib.import_module(f"father.strategies.{name}")
        logging.basicConfig(level=logging.INFO,format="%(message)s")
        TunnelDemoBot(config=config,client=client,journal=journal,strategy=plugin).run(2)

def main():
    parser = argparse.ArgumentParser()
    args = parser.add_subparsers(dest="cmd",required=True)
    names = modules(strategies)
    workers = modules(oscillators)
    args.add_parser("modules")
    args.add_parser("smoke").add_argument("name", choices=names, nargs="?")
    time_cmd = args.add_parser("clock")
    time_cmd.add_argument("--enable-ntp",action="store_true")
    args.add_parser("collect").add_argument("name",choices=workers)
    args.add_parser("trade").add_argument("name",choices=names)
    reports = args.add_parser("accounts")
    reports.add_argument("name",choices=names,nargs="?")
    result = parser.parse_args()
    if result.cmd == "modules":
        print(json.dumps({"strategies":names,"oscillators":workers}))
    elif result.cmd == "smoke":
        configured = [result.name] if result.name else [n for n in names if Path(f"{n}.env").exists()]
        identities = {}
        failed = False
        for name in configured:
            try:
                client = account(name)
                identity = (client.base_url, smoke.check(client))
                if identity in identities:
                    raise ValueError(f"Shares a Bybit account with {identities[identity]}")
                identities[identity] = name
                print(f"{name}: VPS smoke checks passed", flush=True)
            except (OSError, RuntimeError, ValueError) as exc:
                print(f"{name}: {exc}", flush=True)
                failed = True
        if failed:
            raise SystemExit(1)
    elif result.cmd == "clock":
        if result.enable_ntp:
            subprocess.run(["timedatectl","set-ntp","true"],check=True)
        print(json.dumps(clock.measure()))
    elif result.cmd == "trade":
        trade(result.name)
    elif result.cmd == "collect":
        importlib.import_module(f"father.oscillators.{result.name}").run()
    else:
        from father.reporting import report
        failed = False
        for name in [result.name] if result.name else names:
            try:
                print(json.dumps(report(name,account(name)),allow_nan=False))
            except Exception as exc:
                print(json.dumps({"account":name,"error":str(exc)}))
                failed = True
        if failed:
            raise SystemExit(1)
