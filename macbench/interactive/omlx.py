"""Connect to the local model listing and prepare a single interactive client."""
import hashlib
import http.client
import json
import os
from pathlib import Path
import tempfile


class ConfigurationError(Exception):
    pass


def verify(model):
    path = Path.home() / ".omlx" / "settings.json"
    try:
        settings = json.loads(path.read_bytes())
        host = settings["server"]["host"]
        port = settings["server"]["port"]
        key = settings["auth"]["api_key"]
        fallback = settings["model"]["model_fallback"]
    except (KeyError, TypeError, ValueError, OSError):
        raise ConfigurationError("Check ~/.omlx/settings.json and your oMLX configuration.") from None
    if host not in ("127.0.0.1", "localhost") or type(port) is not int or not 0 < port < 65536:
        raise ConfigurationError("Configure oMLX on 127.0.0.1 with a valid port.")
    if fallback is not False:
        raise ConfigurationError("Turn off model fallback in oMLX to use the selected model.")
    if not isinstance(key, str) or not key.isascii() or not key.isprintable() or not key.strip():
        raise ConfigurationError("Configure a valid local oMLX API key.")
    # Direct connection only. No proxy, redirect or inference endpoint.
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=8)
    try:
        conn.request("GET", "/v1/models", headers={"Authorization": "Bearer " + key})
        response = conn.getresponse()
        if response.status != 200:
            raise ConfigurationError(f"oMLX model listing returned HTTP {response.status}. Check the local server and key.")
        data = json.loads(response.read(4 * 1024 * 1024))["data"]
        if not isinstance(data, list):
            raise ValueError()
        if not any(isinstance(row, dict) and row.get("id") == model for row in data):
            raise ConfigurationError("Model missing from oMLX. Check the exact ID in the model list.")
    except (OSError, http.client.HTTPException, ValueError, TypeError, KeyError):
        raise ConfigurationError(f"Cannot verify oMLX on 127.0.0.1:{port}. Check the server and model listing.") from None
    finally:
        conn.close()
    return f"http://127.0.0.1:{port}", key


def write_config(path, config):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        try:
            json.dump(config, tmp)
            tmp.close()
            os.replace(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def prepare(client, executable, model, url, key):
    # Routing and credentials are scoped to this child, never shell arguments.
    skip = ("ANTHROPIC_", "OPENAI_", "CLAUDE_CODE_", "CODEX_", "OPENCODE_", "OMLX_")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(skip)}
    env.update(NO_PROXY="localhost,127.0.0.1", no_proxy="localhost,127.0.0.1")
    if client == "claude":
        env.update(ANTHROPIC_BASE_URL=url, ANTHROPIC_API_KEY=key, ANTHROPIC_MODEL=model,
                   CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS="1")
        for tier in ("HAIKU", "SONNET", "OPUS"):
            env[f"ANTHROPIC_DEFAULT_{tier}_MODEL"] = model
        return [executable, "--bare", "--strict-mcp-config", "--setting-sources", "",
                "--permission-mode", "manual", "--model", model,
                "--tools", "Read,Write,Edit,Glob,Grep,Bash"], env

    state = Path.home() / ".macbench" / "clients" / client / hashlib.sha256(model.encode()).hexdigest()[:16]
    state.mkdir(parents=True, mode=0o700, exist_ok=True)
    env["OMLX_API_KEY"] = key
    if client == "codex":
        env["CODEX_HOME"] = str(state)
        options = {"model_provider": "omlx", "model_providers.omlx.name": "oMLX",
                   "model_providers.omlx.base_url": url + "/v1",
                   "model_providers.omlx.env_key": "OMLX_API_KEY",
                   "model_providers.omlx.wire_api": "responses", "web_search": "disabled"}
        cmd = [executable, "--disable", "apps", "--sandbox", "workspace-write",
               "--ask-for-approval", "on-request"]
        for name, value in options.items():
            cmd.extend(["-c", name + "=" + json.dumps(value)])
        return [*cmd, "-m", model], env

    if client != "opencode":
        raise ConfigurationError("Unknown coding client.")
    for kind in ("CONFIG", "DATA", "CACHE", "STATE"):
        env["XDG_" + kind + "_HOME"] = str(state / kind.lower())
    env.update(OPENCODE_DISABLE_AUTOUPDATE="1", OPENCODE_DISABLE_MODELS_FETCH="1",
               OPENCODE_DISABLE_PROJECT_CONFIG="1")
    provider = {"name": "oMLX", "package": "@opencode/ai/providers/openai-compatible",
                "env": ["OMLX_API_KEY"], "settings": {"baseURL": url + "/v1"},
                "models": {model: {"name": model}}}
    write_config(state / "config/opencode/opencode.json",
                 {"model": "omlx/" + model, "providers": {"omlx": provider}})
    return [executable, "--standalone"], env
