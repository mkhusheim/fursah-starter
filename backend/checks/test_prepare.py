"""Check for data/prepare.py: the raw file becomes your store.

Run:  python -m pytest checks/test_prepare.py

The check runs your prepare() on the full raw file into a temporary folder.
Nothing is written to your data/prepared/ folder. The tests that count the
announcements load the result with your OpportunityRepository, so they also
need repository.py; the rerun and folder tests need only prepare().
"""
import shutil
import tempfile
from pathlib import Path

from app.data.prepare import prepare
from app.repository import OpportunityRepository

from helpers import RAW_CSV, prepared_data_dir, raw_rows


def loaded():
    repository = OpportunityRepository(prepared_data_dir())
    assert repository.is_ready(), "the repository must load the store that prepare() wrote"
    return repository


def test_every_source_id_is_in_an_opportunity_or_set_aside_with_a_reason():
    repository = loaded()
    in_opportunities = [sid for o in repository.all() for sid in o.source_ids]
    skipped = repository.skipped()
    assert len(in_opportunities) == len(set(in_opportunities)), "a source id is in two opportunities"
    assert not set(in_opportunities) & set(skipped), "a source id is both in an opportunity and set aside"
    missing = sorted(set(raw_rows()) - set(in_opportunities) - set(skipped))
    assert not missing, f"{len(missing)} announcements disappeared, for example {missing[:5]}"
    assert set(in_opportunities) | set(skipped) <= set(raw_rows()), "the store holds ids that are not in the raw file"
    assert all(isinstance(reason, str) and reason.strip() for reason in skipped.values()), "every set-aside needs a reason"


def test_all_1000_announcements_are_accounted_for():
    repository = loaded()
    assert len(raw_rows()) == 1000
    accounted = {sid for o in repository.all() for sid in o.source_ids} | set(repository.skipped())
    assert len(accounted) == 1000


def test_the_original_text_is_kept_unchanged():
    changed = []
    for opportunity in loaded().all():
        for announcement in opportunity.announcements:
            if announcement.content != raw_rows()[announcement.source_id]["content"]:
                changed.append(announcement.source_id)
    assert not changed, f"the text of these announcements was changed: {changed[:5]}"


def test_each_opportunity_has_an_id_and_lists_the_announcements_it_holds():
    opportunities = loaded().all()
    assert opportunities
    assert len({o.opportunity_id for o in opportunities}) == len(opportunities)
    for opportunity in opportunities:
        assert opportunity.source_ids
        assert sorted(opportunity.source_ids) == sorted(a.source_id for a in opportunity.announcements)


def snapshot(data_dir: Path) -> list:
    """What your repository loads from data_dir/prepared, independent of file format."""
    repository = OpportunityRepository(data_dir)
    assert repository.is_ready(), "the repository must load the store that prepare() wrote"
    return sorted(
        (o.opportunity_id, sorted((a.source_id, a.content) for a in o.announcements))
        for o in repository.all()
    ) + sorted(repository.skipped().items())


def test_running_prepare_twice_gives_the_same_store():
    root = Path(tempfile.mkdtemp(prefix="fursah-prepare-"))
    try:
        for name in ("first", "second"):
            prepare(RAW_CSV, root / name / "prepared")
        first = snapshot(root / "first")
        assert first, "prepare() wrote nothing the repository can load"
        assert first == snapshot(root / "second")
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_running_prepare_again_into_the_same_folder_changes_nothing():
    root = Path(tempfile.mkdtemp(prefix="fursah-prepare-"))
    try:
        prepare(RAW_CSV, root / "prepared")
        once = snapshot(root)
        prepare(RAW_CSV, root / "prepared")
        assert snapshot(root) == once, "a second run into the same folder must give the same store (no records added twice)"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_prepare_creates_the_output_folder_when_it_is_missing():
    root = Path(tempfile.mkdtemp(prefix="fursah-prepare-"))
    try:
        target = root / "does" / "not" / "exist"
        prepare(RAW_CSV, target)
        assert target.is_dir() and any(target.iterdir())
    finally:
        shutil.rmtree(root, ignore_errors=True)
