"""PaisaSaathi web page: a small local server between the browser and IBM watsonx Orchestrate.

It uses only Python's standard library. The IBM Cloud API key stays in this
program's memory. It is never sent to the browser or written to a file.
"""

import getpass
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
PORT = 8000
MAX_MESSAGE = 2000
REPLY_TIMEOUT = 90  # seconds
IAM_URL = os.environ.get("IAM_URL", "https://iam.cloud.ibm.com/identity/token")

ENGLISH_ONLY = (
    "I can help only in English for now. "
    "If you lost money, call **1930** immediately.\n\n"
    "अभी मैं केवल English में मदद कर सकता हूँ। पैसे गए हों तो तुरंत **1930** पर कॉल करें।\n\n"
    "सध्या मी फक्त English मध्ये मदत करू शकतो. पैसे गेले असतील तर लगेच **1930** वर कॉल करा."
)

# Devanagari and the other main Indian scripts, plus Urdu.
INDIAN_SCRIPTS = re.compile(r"[\u0600-\u06FF\u0900-\u0DFF]")
# The same four patterns are in static/chat.js. Change both together.
# "OTP 123456", "my PIN is 1234", "OTP code: 123 456"
SECRET_WORD = re.compile(
    r"\b(otp(?: code| number)?|pin|upi pin|mpin|cvv|password|passcode|pass|pwd)\b"
    r"(\s*(?:is|was|:|=|-)?\s*)(\d{3}[ -]\d{3}|\d{2}[ -]\d{2}|\d{3,8})\b",
    re.IGNORECASE,
)
# "password is Abc@123": a password with letters must contain a digit or a symbol,
# so that "my password is not working" stays as it is.
SECRET_TEXT = re.compile(
    r"\b(password|passcode|pass|pwd)\b(\s*(?:is|was|:|=)\s*)(?=\S*[\d@#$%^&*_])(\S{4,})",
    re.IGNORECASE,
)
# "123456 is my OTP"
SECRET_FIRST = re.compile(
    r"\b(\d{3,8})\b(\s+(?:is|was)\s+(?:my |the )?(?:otp|pin|upi pin|mpin|cvv|password|passcode)\b)",
    re.IGNORECASE,
)
LONG_NUMBER = re.compile(r"\b\d(?:[ -]?\d){11,18}\b")


class AgentError(Exception):
    """A problem that can be shown to the user in plain words."""


def needs_english_notice(text):
    """True when the message has at least two letters from an Indian script."""
    return len(INDIAN_SCRIPTS.findall(text)) >= 2


def hide_secrets(text):
    """Hide OTPs, PINs, passwords and card-length numbers before the text leaves this computer."""
    hidden = SECRET_WORD.sub(r"\1\2[hidden]", text)
    hidden = SECRET_TEXT.sub(r"\1\2[hidden]", hidden)
    hidden = SECRET_FIRST.sub(r"[hidden]\2", hidden)
    hidden = LONG_NUMBER.sub("[number hidden]", hidden)
    return hidden, hidden != text


def reply_text(content):
    """Orchestrate returns either plain text or a list of parts."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(p["text"] for p in content if isinstance(p, dict) and p.get("text"))
    return ""


class Orchestrate:
    def __init__(self, url, agent_id, environment_id, api_key):
        self.base = url.rstrip("/") + "/v1/orchestrate"
        self.agent_id = agent_id
        self.environment_id = environment_id
        self.api_key = api_key
        self.token = None
        self.token_expires = 0
        self.lock = threading.Lock()

    def get_token(self):
        with self.lock:
            if self.token and time.time() < self.token_expires - 120:
                return self.token
            body = urllib.parse.urlencode({
                "grant_type": "urn:ibm:params:oauth:grant-type:apikey",
                "apikey": self.api_key,
            }).encode()
            request = urllib.request.Request(
                IAM_URL, body, {"Content-Type": "application/x-www-form-urlencoded"})
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    data = json.load(response)
            except urllib.error.HTTPError as error:
                if error.code in (400, 401, 403):
                    raise AgentError("IBM did not accept the API key.") from None
                raise AgentError(f"IBM sign-in failed (error {error.code}).") from None
            except (urllib.error.URLError, TimeoutError):
                raise AgentError("Could not reach IBM. Check your internet connection.") from None
            self.token = data["access_token"]
            self.token_expires = time.time() + int(data.get("expires_in", 3600))
            return self.token

    def call(self, method, path, body=None):
        request = urllib.request.Request(
            self.base + path,
            json.dumps(body).encode() if body is not None else None,
            {"Authorization": "Bearer " + self.get_token(), "Content-Type": "application/json"},
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            detail = error.read(500).decode("utf-8", "replace")
            print(f"IBM error {error.code} on {method} {path}: {detail}", file=sys.stderr)
            if error.code in (401, 403):
                raise AgentError("IBM refused the request. The API key may not have access.") from None
            if error.code == 404:
                raise AgentError("IBM could not find the agent. Check config.json.") from None
            if error.code == 429:
                raise AgentError("The IBM usage limit was reached. Try again later.") from None
            raise AgentError(f"IBM returned an error ({error.code}). Try again.") from None
        except (urllib.error.URLError, TimeoutError):
            raise AgentError("Could not reach IBM. Check your internet connection.") from None

    def ask(self, message, thread_id=None):
        body = {"message": {"role": "user", "content": message}, "agent_id": self.agent_id}
        if self.environment_id:
            body["environment_id"] = self.environment_id
        if thread_id:
            body["thread_id"] = thread_id
        run = self.call("POST", "/runs", body)

        deadline = time.time() + REPLY_TIMEOUT
        while True:
            state = self.call("GET", f"/runs/{run['run_id']}")
            status = str(state.get("status", "")).lower()
            if status == "completed":
                break
            if status in ("failed", "cancelled"):
                print("Run ended:", state.get("last_error") or state.get("error"), file=sys.stderr)
                raise AgentError("PaisaSaathi could not answer that. Try again.")
            if time.time() > deadline:
                raise AgentError("PaisaSaathi took too long to answer. Try again.")
            time.sleep(1)

        messages = self.call("GET", f"/threads/{run['thread_id']}/messages")
        if isinstance(messages, dict):
            messages = messages.get("data", [])
        for item in reversed(messages):
            if item.get("role") == "assistant":
                text = reply_text(item.get("content")).strip()
                if text:
                    return text, run["thread_id"]
        raise AgentError("PaisaSaathi sent an empty answer. Try again.")


class Handler(BaseHTTPRequestHandler):
    agent = None

    def is_local(self):
        """Refuse requests made by other websites open in the same browser."""
        allowed = {f"localhost:{PORT}", f"127.0.0.1:{PORT}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in allowed and (
            origin is None or origin.removeprefix("http://") in allowed)

    def send(self, status, content, kind):
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(content)

    def send_json(self, status, data):
        self.send(status, json.dumps(data, ensure_ascii=False).encode(), "application/json")

    def do_GET(self):
        files = {"/": ("index.html", "text/html"), "/chat.js": ("chat.js", "text/javascript"),
                 "/style.css": ("style.css", "text/css")}
        if not self.is_local() or self.path not in files:
            return self.send(404, b"Not found", "text/plain")
        name, kind = files[self.path]
        self.send(200, (FOLDER / "static" / name).read_bytes(), kind)

    def do_POST(self):
        if (not self.is_local() or self.path != "/api/chat"
                or not self.headers.get("Content-Type", "").startswith("application/json")):
            return self.send_json(404, {"error": "Not found"})
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 20000:
                raise ValueError
            data = json.loads(self.rfile.read(size))
            message = data["message"].strip()
            thread_id = data.get("thread_id") or None
            if thread_id:
                thread_id = str(uuid.UUID(thread_id))
            if not message:
                raise ValueError
        except (ValueError, KeyError, AttributeError, TypeError):
            return self.send_json(400, {"error": "Please type a question."})
        if len(message) > MAX_MESSAGE:
            return self.send_json(400, {"error": f"Please keep it under {MAX_MESSAGE} characters."})

        message, hidden = hide_secrets(message)
        if needs_english_notice(message):
            return self.send_json(200, {"reply": ENGLISH_ONLY, "thread_id": thread_id,
                                        "hidden": False, "message": message})

        try:
            reply, thread_id = self.agent.ask(message, thread_id)
        except AgentError as error:
            return self.send_json(502, {"error": str(error)})
        self.send_json(200, {"reply": reply, "thread_id": thread_id, "hidden": hidden,
                             "message": message})

    def log_message(self, *args):
        """Keep users' questions and requests out of the console."""


def main():
    config_file = FOLDER / "config.json"
    if not config_file.exists():
        sys.exit("config.json is missing. Copy config.example.json to config.json and fill it in.")
    config = json.loads(config_file.read_text(encoding="utf-8-sig"))

    api_key = os.environ.get("IBM_CLOUD_API_KEY")
    if not api_key:
        print("Right-click to paste your IBM Cloud API key, then press Enter. It stays invisible.")
        api_key = getpass.getpass("API key: ")
    agent = Orchestrate(config["orchestrate_url"], config["agent_id"],
                        config.get("environment_id"), api_key.strip(" \t\r\n\x16\"'"))
    try:
        agent.get_token()
    except AgentError as error:
        sys.exit(f"Could not start: {error}")

    Handler.agent = agent
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    address = f"http://localhost:{PORT}"
    print(f"PaisaSaathi is running at {address}\nKeep this window open. Press Ctrl+C to stop.")
    if not os.environ.get("NO_BROWSER"):
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
