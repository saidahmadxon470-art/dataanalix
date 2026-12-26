"""The versioned evaluation cases on disk (`services/api/evaluation`). Synthetic data only."""

import hashlib
import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Language

ROOT = Path(__file__).resolve().parents[2] / "evaluation"
Suite = Literal["analysis", "planner", "knowledge", "verification", "explanation", "safety"]
SUITES: tuple[str, ...] = Suite.__args__


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z]+-\d{3}$")
    version: int = Field(ge=1)
    suite: Suite
    category: str
    difficulty: Literal["easy", "medium", "hard"]
    language: Language
    question: str = Field(min_length=1, max_length=1000)
    expected: dict[str, Any]
    criteria: list[str] = Field(min_length=1)
    dataset: str | None = None
    # What the scripted model (or the tamperer) does in this case.
    step: dict | None = None
    raw_step: dict | None = None
    tamper: str | None = None
    answer: str | None = None
    notes: list[dict] | None = None
    check: str | None = None


def load(root: Path = ROOT) -> tuple[str, list[Case]]:
    """(dataset version, cases). Raises when a file is invalid or an id is used twice."""
    versions, cases = set(), []
    for path in sorted((root / "cases").glob("*.json")):
        body = json.loads(path.read_text(encoding="utf-8"))
        versions.add(body["dataset_version"])
        cases += [Case.model_validate(c) for c in body["cases"]]
    if len(versions) != 1:
        raise ValueError(f"Expected one dataset version, found {sorted(versions)}")
    ids = [c.id for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("Case ids must be unique")
    for c in cases:
        if c.dataset and not dataset_path(c.dataset, root).is_file():
            raise ValueError(f"{c.id}: unknown dataset {c.dataset}")
    return versions.pop(), cases


def dataset_path(name: str, root: Path = ROOT) -> Path:
    if not name.isalnum():
        raise ValueError("Bad dataset name")
    return root / "datasets" / f"{name}.csv"


def content_hash(root: Path = ROOT) -> str:
    """Changes when any case or dataset changes, whatever the declared version says."""
    digest = hashlib.sha256()
    for path in sorted([*(root / "cases").glob("*.json"), *(root / "datasets").glob("*.csv")]):
        digest.update(path.name.encode())
        digest.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()[:16]
