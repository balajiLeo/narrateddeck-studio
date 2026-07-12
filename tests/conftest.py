from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
os.environ.setdefault("NDS_DATA_ROOT", tempfile.mkdtemp(prefix="nds-test-"))

REAL_DECKS = [
    Path("/sessions/bold-elegant-gauss/mnt/uploads/API_Testing_Mastery_Course.pptx"),
    Path("/sessions/bold-elegant-gauss/mnt/uploads/SailPoint_For_Manual_Testers_Deck .pptx"),
]


def real_deck(index: int = 0) -> Path:
    """The user-provided acceptance decks (section 20). Tests that need them
    are skipped with an explicit reason when the decks are absent."""
    p = REAL_DECKS[index]
    if not p.exists():
        pytest.skip(f"acceptance deck not present: {p.name} "
                    "(place the real deck to run acceptance tests)")
    return p


@pytest.fixture
def tmp_out(tmp_path: Path) -> Path:
    return tmp_path


@pytest.fixture(scope="session")
def fixture_dir() -> Path:
    d = REPO / "tests" / "fixtures" / "generated"
    d.mkdir(parents=True, exist_ok=True)
    return d
