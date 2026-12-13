"""Write the API's OpenAPI schema to packages/shared-types (the source for TypeScript types)."""

import json
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_DIR))

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402

TARGET = API_DIR.parents[1] / "packages" / "shared-types" / "openapi.json"


def render() -> str:
    app = create_app(
        Settings(
            _env_file=None,
            app_env="development",
            ai_provider="none",
            database_url=None,
            supabase_url=None,
        )
    )
    return json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(render(), encoding="utf-8", newline="\n")
    print(f"Wrote {TARGET}")
