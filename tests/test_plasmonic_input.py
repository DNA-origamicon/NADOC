"""An absent optional local design skips only its dependent test."""

import hashlib

import pytest

from tests import plasmonic_input

pytestmark = pytest.mark.headless


def test_missing_local_input_skips_without_creating_it(tmp_path):
    path = tmp_path / 'missing.nadoc'
    with pytest.raises(pytest.skip.Exception, match='optional local Plasmonic benchmark input is absent'):
        plasmonic_input.read_plasmonic_input(path)
    assert not path.exists()


def test_present_but_changed_input_fails(tmp_path):
    path = tmp_path / 'changed-input'
    path.write_bytes(b'unexpected local input')
    with pytest.raises(AssertionError, match='differs from the qualified source'):
        plasmonic_input.read_plasmonic_input(path)


def test_expected_bytes_are_returned_unchanged(tmp_path, monkeypatch):
    raw = b'opaque reader contract bytes'
    path = tmp_path / 'reader-input'
    path.write_bytes(raw)
    monkeypatch.setattr(plasmonic_input, 'PLASMONIC_SHA256', hashlib.sha256(raw).hexdigest())
    assert plasmonic_input.read_plasmonic_input(path) == raw


def test_existing_unreadable_input_is_not_skipped(tmp_path):
    with pytest.raises(IsADirectoryError):
        plasmonic_input.read_plasmonic_input(tmp_path)
