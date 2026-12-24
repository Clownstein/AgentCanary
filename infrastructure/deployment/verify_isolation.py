#!/usr/bin/env python3
"""Validate the Docker Compose isolation model without requiring a running daemon."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ISOLATED_SERVICES = {"backend", "frontend", "postgres", "redis"}
EDGE_SERVICE = "nginx"


def service_network_names(value) -> set[str]:
    if value is None:
        return set()
    if isinstance(value, list):
        return {str(item) for item in value}
    if isinstance(value, dict):
        return {str(key) for key in value}
    return set()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate AgentCanary Compose network isolation"
    )
    parser.add_argument("--compose-file", type=Path, default=Path("docker-compose.yml"))
    args = parser.parse_args()

    command = [
        "docker",
        "compose",
        "-f",
        str(args.compose_file),
        "config",
        "--format",
        "json",
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        print(result.stderr or result.stdout, file=sys.stderr)
        return result.returncode
    config = json.loads(result.stdout)
    networks = config.get("networks", {})
    services = config.get("services", {})
    failures: list[str] = []

    internal = networks.get("internal", {})
    if internal.get("internal") is not True:
        failures.append("internal network is not marked internal: true")

    for name in sorted(ISOLATED_SERVICES):
        service = services.get(name)
        if service is None:
            failures.append(f"required service missing: {name}")
            continue
        attached = service_network_names(service.get("networks"))
        if attached != {"internal"}:
            failures.append(
                f"{name} must attach only to internal; found {sorted(attached)}"
            )

    nginx = services.get(EDGE_SERVICE)
    if nginx is None:
        failures.append("nginx service missing")
    else:
        attached = service_network_names(nginx.get("networks"))
        if not {"edge", "internal"}.issubset(attached):
            failures.append(
                f"nginx must bridge edge and internal; found {sorted(attached)}"
            )

    for name, service in services.items():
        if name == EDGE_SERVICE:
            continue
        if service.get("ports"):
            failures.append(f"non-edge service publishes ports: {name}")

    if failures:
        print("isolation validation failed:")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print(
        "isolation validation passed: only nginx bridges the edge network; application and data services are internal-only"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
