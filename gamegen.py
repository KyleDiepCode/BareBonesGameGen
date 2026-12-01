#!/usr/bin/env python3
"""Send your prompt -- and only your prompt -- to BayLeaf and save the HTML it returns.

No system prompt, no instructions, no extra parameters (temperature, max_tokens, etc.)
are added. The request body is exactly: {"model": ..., "messages": [{"role": "user", "content": <your prompt>}]}

Usage:
    python3 gamegen.py "your prompt here"
    python3 gamegen.py                 # asks for the prompt interactively
    echo "your prompt" | python3 gamegen.py

Env vars:
    BAYLEAF_API_KEY  your sk-bayleaf-... key (or "campus" on the UCSC network)
    BAYLEAF_MODEL    model id (default: openrouter:deepseek/deepseek-v4.1-flash-1017)
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path


def load_env_file() -> None:
    """Load KEY=VALUE lines from .env next to this script (real env vars take priority)."""
    env_path = Path(__file__).parent / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().removeprefix("export ").strip()
        value = value.strip().strip('"').strip("'")
        if value:
            os.environ.setdefault(key, value)


load_env_file()

API_URL = "https://api.bayleaf.dev/v1/chat/completions"
MODEL = os.environ.get("BAYLEAF_MODEL", "openrouter:deepseek/deepseek-v4.1-flash-1017")
OUT_DIR = Path(__file__).parent / "games"


def get_prompt() -> str:
    if len(sys.argv) > 1:
        return " ".join(sys.argv[1:])
    if not sys.stdin.isatty():
        return sys.stdin.read()
    return input("Prompt: ")


def ask(prompt: str) -> str:
    body = {"model": MODEL, "messages": [{"role": "user", "content": prompt}]}
    headers = {"Content-Type": "application/json", "User-Agent": "gamegen/1.0"}
    key = os.environ.get("BAYLEAF_API_KEY")
    if key:
        headers["Authorization"] = f"Bearer {key}"
    req = urllib.request.Request(API_URL, json.dumps(body).encode(), headers)
    try:
        with urllib.request.urlopen(req, timeout=600) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as e:
        sys.exit(f"BayLeaf error {e.code}: {e.read().decode(errors='replace')}")
    return data["choices"][0]["message"]["content"]


def extract_html(text: str) -> str:
    """Pull the HTML out of the reply. This only reads the output; it never changes the request."""
    blocks = re.findall(r"```(?:html|HTML)?\s*\n(.*?)```", text, re.DOTALL)
    html_blocks = [b for b in blocks if "<" in b]
    if html_blocks:
        return max(html_blocks, key=len)
    return text


def main() -> None:
    prompt = get_prompt().strip()
    if not prompt:
        sys.exit("No prompt given.")
    print(f"Sending to {MODEL}...", file=sys.stderr)
    reply = ask(prompt)

    OUT_DIR.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    html_path = OUT_DIR / f"game-{stamp}.html"
    html_path.write_text(extract_html(reply), encoding="utf-8")
    # Keep the untouched reply and the exact prompt for reference.
    (OUT_DIR / f"game-{stamp}.raw.txt").write_text(
        f"PROMPT:\n{prompt}\n\nMODEL: {MODEL}\n\nREPLY:\n{reply}", encoding="utf-8"
    )
    print(html_path)


if __name__ == "__main__":
    main()
