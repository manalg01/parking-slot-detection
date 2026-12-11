from vision.smoothing import Debouncer


def frame(occ):
    return [{"id": "S01", "occupied": occ}]


def test_first_frame_reports_initial_state():
    d = Debouncer(n=3)
    assert d.update(frame(True)) == ["S01"]
    assert d.state["S01"] is True


def test_change_needs_n_consecutive_frames():
    d = Debouncer(n=3)
    d.update(frame(False))
    assert d.update(frame(True)) == []
    assert d.update(frame(True)) == []
    assert d.update(frame(True)) == ["S01"]
    assert d.state["S01"] is True


def test_brief_flicker_is_ignored():
    """A person walking through: 2 frames 'occupied' then back to empty."""
    d = Debouncer(n=3)
    d.update(frame(False))
    for occ in (True, True, False, True, True, False):
        assert d.update(frame(occ)) == []
    assert d.state["S01"] is False
