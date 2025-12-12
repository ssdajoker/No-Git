import pytest

from nogit.state import SEMVER_RE, State, StateValidationError


def test_missing_fields():
    with pytest.raises(StateValidationError):
        State.from_dict({})


def test_invalid_semver():
    data = {
        "project": "x",
        "lineage": "y",
        "version": "1.0",
        "phase": 1,
        "status": "ok",
        "backend": {"type": "git"},
        "gates": {"tests_command": "echo"},
    }
    with pytest.raises(StateValidationError):
        State.from_dict(data)


def test_invalid_phase():
    data = {
        "project": "x",
        "lineage": "y",
        "version": "1.0.0",
        "phase": -1,
        "status": "ok",
        "backend": {"type": "git"},
        "gates": {"tests_command": "echo"},
    }
    with pytest.raises(StateValidationError):
        State.from_dict(data)


def test_valid_state():
    data = {
        "project": "x",
        "lineage": "y",
        "version": "1.2.3",
        "phase": 2,
        "status": "ok",
        "backend": {"type": "git", "trunk": "main"},
        "gates": {"tests_command": "echo"},
        "derivation": {"tag_prefix": "v", "ignore_types": ["chore"]},
    }
    state = State.from_dict(data)
    assert state.version == "1.2.3"
    assert state.derivation.tag_prefix == "v"
    assert state.derivation.ignore_types == ("chore",)
    assert SEMVER_RE.match(state.version)
