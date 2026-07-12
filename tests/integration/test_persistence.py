import pytest

from narrateddeck.errors import ErrorCode, NarratedDeckError
from narrateddeck.infrastructure.persistence.repository import ProjectRepository
from narrateddeck.infrastructure.powerpoint.reader import scan_deck

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def repo():
    return ProjectRepository()


def test_project_lifecycle(repo, tmp_path):
    from tests.fixtures.build_fixtures import build_all
    decks = build_all(tmp_path)
    deck = scan_deck(decks["multi_notes"])
    row = repo.create_from_deck(deck)
    assert len(row.slides) == 5
    assert repo.check_source_unchanged(row.project_id)

    repo.update_slide(row.project_id, 2, edited_script="Edited!", status="ready")
    resumed = repo.get(row.project_id)
    slide2 = next(s for s in resumed.slides if s.slide_number == 2)
    assert slide2.edited_script == "Edited!"

    repo.record_error(row.project_id, {"slide_number": 3, "code": "NDS-4003",
                                       "message": "boom", "diagnostic_id": "abc"})
    resumed = repo.get(row.project_id)
    slide3 = next(s for s in resumed.slides if s.slide_number == 3)
    assert slide3.status == "failed" and slide3.last_error["code"] == "NDS-4003"

    repo.record_export(row.project_id, "presenter", "/out/x.pptx", {"ok": True})
    assert len(repo.get(row.project_id).exports) == 1

    repo.delete(row.project_id)
    with pytest.raises(NarratedDeckError):
        repo.get(row.project_id)


def test_source_change_detection(repo, tmp_path):
    from tests.fixtures.build_fixtures import build_all
    decks = build_all(tmp_path)
    deck = scan_deck(decks["one_slide_notes"])
    row = repo.create_from_deck(deck)
    decks["one_slide_notes"].write_bytes(decks["multi_notes"].read_bytes())  # source changes
    assert not repo.check_source_unchanged(row.project_id)
    with pytest.raises(NarratedDeckError) as e:
        repo.require_reconciled(row.project_id)
    assert e.value.code == ErrorCode.PROJECT_SOURCE_CHANGED
