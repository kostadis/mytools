import importlib.util
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "summary_input_dir", Path(__file__).resolve().parents[1] / "summary_input_dir.py",
)
guard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guard)


def test_only_flat_declared_summaries_feed_the_native_cli(tmp_path):
    directory = tmp_path / "docs/summaries"
    nested = directory / "delta/ch002/source/002-chapter.md"
    nested.parent.mkdir(parents=True)
    nested.touch()
    declared = directory / "002-chapter.md"
    declared.touch()
    unrelated = directory / "local-notes.txt"
    unrelated.touch()
    assert guard.summary_directory({declared, nested}) == directory


def test_extra_flat_markdown_refuses_even_without_a_chapter_prefix(tmp_path):
    declared = tmp_path / "002-chapter.md"
    declared.touch()
    extra = tmp_path / "local-notes.md"
    extra.touch()
    with pytest.raises(ValueError, match="undeclared: local-notes.md"):
        guard.summary_directory({declared})


def test_missing_declared_file_refuses(tmp_path):
    declared = tmp_path / "002-chapter.md"
    declared.touch()
    absent = tmp_path / "003-chapter.md"
    with pytest.raises(ValueError, match="missing: 003-chapter.md"):
        guard.summary_directory({declared, absent})


def test_nested_workflow_artifacts_cannot_supply_the_flat_directory(tmp_path):
    nested = tmp_path / "docs/summaries/delta/ch002/source/002-chapter.md"
    nested.parent.mkdir(parents=True)
    nested.touch()
    with pytest.raises(ValueError, match="no numbered Markdown chapter summaries"):
        guard.summary_directory({nested})
