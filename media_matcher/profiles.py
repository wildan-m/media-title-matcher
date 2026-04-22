from pathlib import Path

import yaml

_PROFILES_DIR = Path(__file__).parent / "profiles"


def load_profile(category: str) -> dict:
    path = _PROFILES_DIR / f"{category}.yaml"
    if not path.exists():
        raise ValueError(f"no profile for category {category!r} (expected {path})")
    with path.open() as f:
        return yaml.safe_load(f)


def list_profiles() -> list[str]:
    return sorted(p.stem for p in _PROFILES_DIR.glob("*.yaml"))
