"""Talk to any chat model that offers the common "/chat/completions" interface.

This is optional. With no model configured the app runs in rules mode. Settings
come from environment variables, so no key is ever written into the code.
"""

import json
import os
import urllib.request


def settings():
    url = os.getenv("PARTNERLENS_LLM_URL", "").rstrip("/")
    model = os.getenv("PARTNERLENS_LLM_MODEL", "")
    return (url, model, os.getenv("PARTNERLENS_LLM_KEY", "")) if url and model else None


def from_environment():
    """Return a function (system, user) -> reply text, or None if not set up."""
    found = settings()
    if not found:
        return None
    url, model, key = found

    def chat(system, user):
        body = json.dumps({"model": model, "temperature": 0, "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user}]}).encode()
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        request = urllib.request.Request(url + "/chat/completions", body, headers)
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.load(response)["choices"][0]["message"]["content"]

    chat.model_name = model
    return chat
