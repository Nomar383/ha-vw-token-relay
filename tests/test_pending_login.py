"""A pending login screen must block app restarts until auto-login runs."""
import ast
import threading
import types
from datetime import datetime, timedelta
from pathlib import Path

SRC = Path(__file__).parents[1] / "vw-token-relay/rootfs/opt/vw_token_relay.py"


def _relay(login_age_s, expiry_offset_min):
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "_handle_pending_login")
    ns = {"datetime": datetime,
          "log": types.SimpleNamespace(info=lambda *a: None, warning=lambda *a: None,
                                       error=lambda *a: None),
          "time": types.SimpleNamespace(sleep=lambda s: None)}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), str(SRC), "exec"), ns)
    calls = []
    relay = types.SimpleNamespace(
        _login_flow_active=datetime.now() - timedelta(seconds=login_age_s),
        _maintenance=threading.Event(), _lock=threading.Lock(), tokens={},
        global_expiry=datetime.now() + timedelta(minutes=expiry_offset_min),
        _auto_login=lambda: calls.append("login"))
    return ns["_handle_pending_login"], relay, calls


def test_recent_login_screen_blocks_restart():
    handle, relay, calls = _relay(60, -3000)
    assert handle(relay) is True
    assert calls == []


def test_stale_login_screen_runs_auto_login():
    handle, relay, calls = _relay(400, -3000)
    assert handle(relay) is True
    assert calls == ["login"]
    assert relay._login_flow_active is None


def test_valid_token_clears_the_flag():
    handle, relay, calls = _relay(400, 25)
    assert handle(relay) is False
    assert calls == []
    assert relay._login_flow_active is None
