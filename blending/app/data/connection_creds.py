from __future__ import annotations

from pathlib import Path


HOST = "https://lava.palantircloud.com"


def _parse_token_file(contents: str) -> str:
    for line in contents.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "=" in stripped:
            key, value = stripped.split("=", 1)
            if key.strip().upper() in {"TOKEN", "JOB_TOKEN", "PALANTIR_TOKEN"}:
                stripped = value.strip().strip('"').strip("'")
        return stripped
    return ""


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

    token = _parse_token_file(contents)
    if not token:
        raise RuntimeError(
            f"Token file is empty/invalid: {token_file}. "
            "Put your token on the first non-empty line (or TOKEN=<value>)."
        )
    return token


# Backwards compatible module-level constant.
try:
    TOKEN = load_token()
except Exception:
    TOKEN = ""
