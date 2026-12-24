#!/usr/bin/env python3
"""Static checks for AgentCanary reverse-proxy configuration.

This complements containerized `nginx -t`; it catches routing regressions that
would accidentally send machine-facing authorization or challenge endpoints to
the frontend application.
"""

import sys
from pathlib import Path

REQUIRED_SNIPPETS = {
    "backend upstream": "upstream agentcanary_backend",
    "frontend upstream": "upstream agentcanary_frontend",
    "API proxy": "location /api/",
    "homepage telemetry proxy": "location = /",
    "well-known proxy": "location /.well-known/",
    "internal denial": "location /internal/",
    "frontend bundle concealment": "location ^~ /_next/",
    "dynamic security proxy": "security(/.*)?",
    "documentation proxy": "docs(/.*)?",
    "resource proxy": "resources(/.*)?",
    "account boundary proxy": "account(/.*)?",
    "partner desk proxy": "partner-desk(/.*)?",
    "legacy research proxy": "research(/.*)?",
    "body limit": "client_max_body_size 8k",
    "content type protection": "X-Content-Type-Options nosniff",
    "frame protection": "X-Frame-Options DENY",
    "referrer minimization": "Referrer-Policy no-referrer",
}


def validate(path: Path) -> list[str]:
    text = path.read_text()
    return [f"{path}: missing {label}" for label, snippet in REQUIRED_SNIPPETS.items() if snippet not in text]


def main() -> int:
    paths = [
        Path("infrastructure/nginx/default.conf"),
        Path("infrastructure/deployment/nginx-hardened.conf"),
        Path("infrastructure/deployment/nginx-tls.conf.template"),
    ]
    failures: list[str] = []
    for path in paths:
        if not path.exists():
            failures.append(f"{path}: file missing")
        else:
            failures.extend(validate(path))
    if failures:
        print("reverse-proxy validation failed:")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print("reverse-proxy static validation passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
