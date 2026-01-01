from __future__ import annotations

from pathlib import Path


DEFAULT_HOST = "https://lava.palantircloud.com"


def _parse_kv_file(contents: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for line in contents.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if "=" in stripped:
            key, value = stripped.split("=", 1)
            k = key.strip().upper()
            v = value.strip().strip('"').strip("'")
            parsed[k] = v
        else:
            # Back-compat: allow the token to be the first non-empty line.
            parsed.setdefault("TOKEN", stripped)
    return parsed


def _pick_token(parsed: dict[str, str]) -> str:
    for key in ("TOKEN", "JOB_TOKEN", "PALANTIR_TOKEN"):
        value = (parsed.get(key) or "").strip()
        if value:
            return value
    return ""


def _pick_host(parsed: dict[str, str]) -> str:
    for key in ("HOST", "FOUNDRY_HOST", "FOUNDRY_URL"):
        value = (parsed.get(key) or "").strip()
        if value:
            return value
    return DEFAULT_HOST


def load_token(token_file: Path | None = None) -> str:
    if token_file is None:
        repo_root = Path(__file__).resolve().parents[3]
        token_file = repo_root / "tokens.txt"

    try:
        contents = token_file.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise RuntimeError(
            f"Token file not found: {token_file}. "
            "Create it and put your token on the first line (or TOKEN=<value>)."
        ) from exc

    parsed = _parse_kv_file(contents)
    token = _pick_token(parsed)
    if not token:
        raise RuntimeError(
            f"Token file is empty/invalid: {token_file}. "
            "Put your token on the first non-empty line (or TOKEN=<value>)."
        )
    return token


def load_host(token_file: Path | None = None) -> str:
    if token_file is None:
        repo_root = Path(__file__).resolve().parents[3]
        token_file = repo_root / "tokens.txt"

    try:
        contents = token_file.read_text(encoding="utf-8")
    except FileNotFoundError:
        return DEFAULT_HOST

    parsed = _parse_kv_file(contents)
    return _pick_host(parsed)


# Backwards compatible module-level constant.
try:
    TOKEN = load_token()
except Exception:
    TOKEN = ""

try:
    HOST = load_host()
except Exception:
    HOST = DEFAULT_HOST
