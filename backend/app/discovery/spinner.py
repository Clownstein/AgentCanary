import random
import re

_SPINNER = re.compile(r"\[\[([^|\]]+)(?:\|([^]]*))?\]\]")


def spin(value: str, seed: str | int | None = None) -> str:
    """Replace [[a|b|c]] phrases with one stable variant for the supplied seed."""
    rng = random.Random(seed)
    return _SPINNER.sub(lambda match: rng.choice(match.group(1).split("|")), value)
