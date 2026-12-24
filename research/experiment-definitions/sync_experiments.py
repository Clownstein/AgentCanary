#!/usr/bin/env python3
"""Synchronize controlled experiment definitions into an AgentCanary database.

The script is intentionally operator-invoked. Definitions remain drafts unless
`--activate` is supplied, because research experiments require deliberate review.
"""

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATABASE_URL = "sqlite:///backend/agentcanary.db"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sync AgentCanary experiment definitions")
    parser.add_argument("--definitions", type=Path, default=Path(__file__).with_name("experiments.json"))
    parser.add_argument("--database-url", default=os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL))
    parser.add_argument(
        "--activate",
        nargs="*",
        choices=["all", *[f"EXP-{i:03d}" for i in range(1, 11)]],
        default=[],
        help="mark selected synced experiments as running",
    )
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    payload = json.loads(args.definitions.read_text())
    definitions = payload.get("experiments", [])
    if not definitions:
        raise SystemExit("no experiment definitions found")

    # DATABASE_URL must be set before importing backend database modules because
    # SQLAlchemy binds the engine at module import time.
    os.environ["DATABASE_URL"] = args.database_url
    sys.path.insert(0, str(ROOT / "backend"))
    from app.database import Base, SessionLocal, engine
    from app.models import Experiment

    activate = set(args.activate or [])
    if "all" in activate:
        activate = {item["name"] for item in definitions}

    if args.dry_run:
        print(
            json.dumps(
                {"experiments": len(definitions), "activate": sorted(activate)},
                indent=2,
            )
        )
        return 0

    Base.metadata.create_all(bind=engine)
    created = updated = 0
    db = SessionLocal()
    try:
        for definition in definitions:
            name = definition["name"]
            row = db.query(Experiment).filter(Experiment.name == name).one_or_none()
            desired_status = "running" if name in activate else definition.get("status", "draft")
            if row is None:
                row = Experiment(
                    name=name,
                    description=definition.get("description", ""),
                    configuration=definition.get("configuration", {}),
                    status=desired_status,
                )
                db.add(row)
                created += 1
            else:
                row.description = definition.get("description", row.description)
                row.configuration = definition.get("configuration", row.configuration)
                if name in activate:
                    row.status = "running"
                updated += 1
        db.commit()
    finally:
        db.close()
    print(
        json.dumps(
            {
                "created": created,
                "updated_or_existing": updated,
                "activated": sorted(activate),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
