"""Unit tests for pyvesync.utils.helpers.Timer."""

import pytest

from pyvesync.utils import helpers
from pyvesync.utils.helpers import Timer

# Far enough after module import that a timer stamped at import time has expired.
LATER = 2_000_000_000.0


@pytest.fixture
def clock(monkeypatch):
    """Patch time.time() as seen by the helpers module and return a setter."""
    now = {'t': LATER}
    monkeypatch.setattr(helpers.time, 'time', lambda: now['t'])
    return now


def test_new_timer_starts_at_creation_time(clock):
    """A timer created long after import has its full duration remaining."""
    timer = Timer(600, 'off')
    assert timer.time_remaining == 600
    assert timer.status == 'active'
    assert timer.running
    assert not timer.done


def test_new_timer_with_remaining_starts_at_creation_time(clock):
    """The `remaining` value counts down from creation, not from import."""
    timer = Timer(3600, 'off', remaining=120)
    assert timer.time_remaining == 120
    assert not timer.done


def test_timer_counts_down_from_creation(clock):
    """Elapsed time is measured from when the timer was created."""
    timer = Timer(600, 'off')
    clock['t'] += 100
    assert timer.time_remaining == 500
    clock['t'] += 500
    assert timer.time_remaining == 0
    assert timer.done


def test_timers_created_at_different_times_are_independent(clock):
    """Each timer gets its own creation timestamp."""
    first = Timer(600, 'off')
    clock['t'] += 300
    second = Timer(600, 'off')
    assert first.time_remaining == 300
    assert second.time_remaining == 600


def test_explicit_update_time_is_kept(clock):
    """Passing `_update_time` still sets the starting timestamp."""
    timer = Timer(600, 'off', _update_time=int(LATER) - 200)
    assert timer.time_remaining == 400
