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


def test_invalid_timezone():
    data = {
        "project": "x",
        "lineage": "y",
        "version": "1.0.0",
        "phase": 1,
        "status": "ok",
        "backend": {"type": "git"},
        "gates": {"tests_command": "echo"},
        "derivation": {"timezone": "PST"},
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
        "backend": {"type": "git", "trunk": "main", "tag_prefix": "v"},
        "gates": {"tests_command": "echo"},
        "derivation": {
            "timezone": "UTC",
            "ignore_types": ["chore"],
            "section_order": ["Added", "Changed", "Fixed", "Removed"],
        },
    }
    state = State.from_dict(data)
    assert state.version == "1.2.3"
    assert state.derivation.ignore_types == ("chore",)
    assert SEMVER_RE.match(state.version)
