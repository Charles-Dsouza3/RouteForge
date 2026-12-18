"""RouteForge Local. Python 3.11+, no dependencies. Run from the intended project folder."""

import base64
import hmac
import json
import os
import secrets
import subprocess
import sys
import threading
import time
import unicodedata
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ORIGIN = "https://routeforge-pied.vercel.app"
PORT = 47183
MAX_OUTPUT = 48000
WINDOWS = os.name == "nt"


def safe_text(text):
    return "".join(c if c in "\n\t" or c.isprintable() else ascii(c)[1:-1] for c in text)


def command_args(shell, command):
    if not isinstance(command, str) or not command.strip() or len(command) > 6000:
        raise ValueError("Enter a command up to 6,000 characters.")
    if any(
        not c.isprintable() and c not in "\n\t" or unicodedata.category(c) == "Cf" for c in command
    ):
        raise ValueError("Remove control or invisible characters.")
    if WINDOWS:
        system = Path(os.environ["SystemRoot"]) / "System32"
        if shell == "powershell":
            encoded = base64.b64encode(command.encode("utf-16-le")).decode()
            return [
                str(system / "WindowsPowerShell/v1.0/powershell.exe"),
                "-NoLogo",
                "-NoProfile",
                "-NonInteractive",
                "-EncodedCommand",
                encoded,
            ]
        if shell == "cmd":
            if "\n" in command or '"' in command:
                raise ValueError("Use PowerShell for multiline commands or double quotes.")
            return [str(system / "cmd.exe"), "/d", "/s", "/c", command]
    elif shell == "sh":
        return ["/bin/sh", "-c", command]
    raise ValueError("Unsupported shell.")


def execute(args, cwd):
    # Capture a bounded preview. Never pass terminal input through to the child.
    output = bytearray()
    child = subprocess.Popen(
        args,
        cwd=cwd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=not WINDOWS,
    )

    def collect():
        with child.stdout as pipe:
            while chunk := pipe.read1(4096):
                output.extend(chunk[: max(0, MAX_OUTPUT + 1 - len(output))])

    reader = threading.Thread(target=collect, daemon=True)
    reader.start()
    try:
        child.wait(timeout=60)
    except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
        if WINDOWS:
            subprocess.run(
                [
                    str(Path(os.environ["SystemRoot"]) / "System32/taskkill.exe"),
                    "/T",
                    "/F",
                    "/PID",
                    str(child.pid),
                ],
                capture_output=True,
                check=False,
            )
        else:
            import signal

            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if child.poll() is None:
            child.kill()
        child.wait()
        if isinstance(exc, KeyboardInterrupt):
            raise
        raise ValueError("Time limit reached. Check local processes before retrying.") from None
    reader.join(1)
    return {
        "exit": child.returncode,
        "output": safe_text(output[:MAX_OUTPUT].decode("utf-8", "replace")),
        "truncated": len(output) > MAX_OUTPUT or reader.is_alive(),
    }


def review(shell, command, cwd):
    args = command_args(shell, command)
    print("\nRouteForge request |", shell, "|", safe_text(str(cwd)))
    print("Commands can change files and use your full account permissions.")
    print("\n".join("  > " + line for line in command.split("\n")))
    challenge = secrets.token_hex(2)
    start = time.monotonic()
    if (
        input("Type " + challenge + " to run once, or Enter to deny: ").strip() != challenge
        or time.monotonic() - start > 90
    ):
        raise ValueError("Request declined or expired.")
    result = execute(args, cwd)
    print("Exit:", result["exit"], "\n", result["output"])
    if result["truncated"]:
        print("[Preview truncated]")
    if input("Send this preview to the RouteForge tab? Type yes to share: ").strip() != "yes":
        raise ValueError("Command ran. Output stayed on this computer.")
    return result


class LocalServer(HTTPServer):
    def __init__(self, cwd, port=PORT):
        self.cwd = cwd
        self.key = secrets.token_urlsafe(24)
        self.session = None
        self.expires = time.monotonic() + 900
        super().__init__(("127.0.0.1", port), Handler)

    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(5)
        return sock, address


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def valid_origin(self):
        return (
            self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"
            and self.headers.get("Origin") == ORIGIN
            and self.path == "/local"
        )

    def reply(self, status, data):
        raw = json.dumps(data).encode()
        self.send_response(status)
        if self.valid_origin():
            self.send_header("Access-Control-Allow-Origin", ORIGIN)
            self.send_header("Access-Control-Allow-Methods", "POST")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self):
        self.reply(200 if self.valid_origin() else 403, {})

    def do_POST(self):
        s = self.server
        if not self.valid_origin() or self.headers.get("Content-Type") != "application/json":
            return self.reply(403, {})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 32000:
                raise ValueError
            body = json.loads(self.rfile.read(n))
            if not isinstance(body, dict):
                return self.reply(400, {"error": "Invalid request."})
        except (ValueError, RecursionError):
            return self.reply(400, {"error": "Invalid request."})
        op = body.get("op")
        expected = s.key if op == "pair" else s.session
        auth = self.headers.get("Authorization", "").encode()
        if (
            not expected
            or time.monotonic() >= s.expires
            or not hmac.compare_digest(auth, ("Bearer " + expected).encode())
        ):
            return self.reply(
                401, {"error": "Invalid or expired key. Restart the companion to pair again."}
            )
        if op == "pair":
            s.key = None
            s.session = secrets.token_urlsafe(32)
            s.expires = time.monotonic() + 3600
            print("Tab paired for one hour. Ctrl+C stops the companion.")
            return self.reply(
                200,
                {
                    "token": s.session,
                    "folder": s.cwd.name,
                    "shells": ["powershell", "cmd"] if WINDOWS else ["sh"],
                },
            )
        if op == "disconnect":
            s.session = None
            s.key = secrets.token_urlsafe(24)
            s.expires = time.monotonic() + 900
            print("Disconnected. New pairing key:", s.key)
            return self.reply(200, {})
        if op != "run":
            return self.reply(400, {"error": "Unknown operation."})
        try:
            result = review(body.get("shell"), body.get("command"), s.cwd)
        except ValueError as e:
            return self.reply(400, {"error": str(e)})
        except (OSError, EOFError):
            return self.reply(500, {"error": "Check the local terminal and shell installation."})
        return self.reply(200, result)


if __name__ == "__main__":
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        sys.exit("Start this in an interactive terminal.")
    if WINDOWS:
        import ctypes

        if ctypes.windll.shell32.IsUserAnAdmin():
            sys.exit("Use a normal terminal without administrator privileges.")
    elif os.geteuid() == 0:
        sys.exit("Use a non-root terminal.")
    with LocalServer(Path.cwd()) as server:
        print("RouteForge Local |", safe_text(str(server.cwd)))
        print("Paste only into Connections > This computer at", ORIGIN)
        print("One-use pairing key (15 minutes):", server.key)
        print(
            "Review commands here. The working folder is not a sandbox. Ctrl+C stops the companion."
        )
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")
