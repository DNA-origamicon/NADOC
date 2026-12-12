"""Source admission reuse ends before native construction and never escapes."""
from types import SimpleNamespace

import pytest

from backend.api.part_np_fitting_source_scope import (
    consume_source_validation, source_validation_scope, validated_source,
)

pytestmark = pytest.mark.headless


def test_only_exact_source_and_particle_share_read_phase_validation():
    source, other = object(), object()
    calls = []

    def validate(design, particle):
        calls.append((design, particle))
        return object()

    with source_validation_scope(source, 'gold'):
        result = validated_source(source, 'gold', validate)
        assert validated_source(source, 'gold', validate) is result
        assert validated_source(other, 'gold', validate) is not result
        assert validated_source(source, 'different', validate) is not result
        assert validated_source(source, 'gold', validate) is result
    assert len(calls) == 3
    assert validated_source(source, 'gold', validate) is not result
    assert validated_source(source, 'gold', validate) is not result
    assert len(calls) == 5


def test_construction_consumes_read_phase_and_subsequent_changes_are_revalidated():
    source = SimpleNamespace(value=1)
    calls = []

    def validate(design, particle):
        calls.append(design.value)
        return design.value

    with source_validation_scope(source, 'gold'):
        assert validated_source(source, 'gold', validate) == 1
        consume_source_validation(source)
        source.value = 2
        assert validated_source(source, 'gold', validate) == 2
        source.value = 3
        assert validated_source(source, 'gold', validate) == 3
    assert calls == [1, 2, 3]


def test_failed_validation_is_not_retained_and_scope_clears_on_error():
    source, calls = object(), []

    def validate(design, particle):
        calls.append(design)
        if len(calls) == 1:
            raise ValueError('Invalid ownership')
        return object()

    with pytest.raises(RuntimeError):
        with source_validation_scope(source, 'gold'):
            with pytest.raises(ValueError):
                validated_source(source, 'gold', validate)
            result = validated_source(source, 'gold', validate)
            assert validated_source(source, 'gold', validate) is result
            raise RuntimeError('Command failed')
    assert validated_source(source, 'gold', validate) is not result
    assert len(calls) == 3
