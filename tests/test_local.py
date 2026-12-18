import importlib.util
import json
import threading
from http.client import HTTPConnection
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "companion", Path(__file__).parents[1] / "frontend/public/routeforge_local.py"
)
local = importlib.util.module_from_spec(spec)
spec.loader.exec_module(local)


def test_pairing(tmp_path, monkeypatch):
    with local.LocalServer(tmp_path, 0) as srv:
        key = srv.key
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()

        def send(op, auth, origin=local.ORIGIN):
            c = HTTPConnection("127.0.0.1", srv.server_port, timeout=4)
            c.request(
                "POST",
                "/local",
                json.dumps(
                    {"op": op, "shell": "cmd" if local.WINDOWS else "sh", "command": "echo hello"}
                ),
                {
                    "Authorization": "Bearer " + auth,
                    "Origin": origin,
                    "Content-Type": "application/json",
                },
            )
            r = c.getresponse()
            return r.status, json.loads(r.read())

        try:
            assert send("pair", key, "https://unrelated.invalid")[0] == 403
            assert send("run", key)[0] == 401
            status, reply = send("pair", key)
            assert status == 200
            grant = reply["token"]
            assert send("pair", key)[0] == 401
            assert send("run", grant, "null")[0] == 403
            monkeypatch.setattr("builtins.input", lambda _: "")
            assert send("run", grant)[0] == 400
            assert send("disconnect", grant)[0] == 200
            assert send("run", grant)[0] == 401
            srv.expires = 0
            assert send("pair", srv.key)[0] == 401
        finally:
            srv.shutdown()
            thread.join()


def test_consent(tmp_path, monkeypatch):
    name = "cmd" if local.WINDOWS else "sh"
    calls = []
    monkeypatch.setattr(
        local,
        "execute",
        lambda *args: calls.append(args) or {"exit": 0, "output": "private", "truncated": False},
    )
    monkeypatch.setattr("builtins.input", lambda _: "")
    with pytest.raises(ValueError, match="declined"):
        local.review(name, "echo example", tmp_path)
    assert not calls
    monkeypatch.setattr(
        "builtins.input", lambda prompt: prompt.split()[1] if prompt.startswith("Type ") else "no"
    )
    with pytest.raises(ValueError, match="stayed"):
        local.review(name, "echo example", tmp_path)
    assert len(calls) == 1
    with pytest.raises(ValueError):
        local.command_args(name, "echo \u202e")
    with pytest.raises(ValueError):
        local.command_args("unsupported", "echo hello")


@pytest.mark.parametrize("shell", ["powershell", "cmd"] if local.WINDOWS else ["sh"])
def test_shell(tmp_path, shell):
    result = local.execute(local.command_args(shell, "echo routeforge-test"), tmp_path)
    assert result["exit"] == 0 and "routeforge-test" in result["output"]
