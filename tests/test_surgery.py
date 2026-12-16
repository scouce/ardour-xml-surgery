"""Tests for the offline surgery toolkit. Run with: python -m pytest -q"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ardoursession import NUM_MIXBUSES, Session, surgery  # noqa: E402
from session_factory import make_session  # noqa: E402


def new_session() -> Session:
    return Session.from_string(
        make_session(track_names=["01 Kick", "02 Snare", "99 Reference"],
                     groups={"Drums": [1, 2]})
    )


def assign_value(session: Session, route: str, bus: int) -> str:
    return session.controllable(session.find_route(route),
                                parameter=4 * bus - 2).get("value")


def master_value(session: Session, route: str) -> str:
    return session.controllable(session.find_route(route), parameter=0).get("value")


def test_parameter_map_is_contiguous():
    # Assign ids run 2, 6, 10 ... ; Level ids interleave right after them.
    assert [4 * n - 2 for n in (1, 2, 12)] == [2, 6, 46]
    assert [4 * n - 1 for n in (1, 2, 12)] == [3, 7, 47]


def test_assign_to_mixbus_sets_one_bus_only():
    s = new_session()
    changes = surgery.assign_to_mixbus(s, "01 Kick", 3)
    assert changes, "should report the change"
    assert assign_value(s, "01 Kick", 3) == "1"
    for bus in range(1, NUM_MIXBUSES + 1):
        if bus != 3:
            assert assign_value(s, "01 Kick", bus) == "0"
    assert master_value(s, "01 Kick") == "0"


def test_assign_is_idempotent():
    s = new_session()
    surgery.assign_to_mixbus(s, "01 Kick", 3)
    assert surgery.assign_to_mixbus(s, "01 Kick", 3) == []


def test_assign_to_master_clears_buses():
    s = new_session()
    surgery.assign_to_mixbus(s, "99 Reference", 2)
    surgery.assign_to_master(s, "99 Reference")
    assert master_value(s, "99 Reference") == "1"
    for bus in range(1, NUM_MIXBUSES + 1):
        assert assign_value(s, "99 Reference", bus) == "0"


def test_mono_pan_sets_width_zero_and_centre():
    s = new_session()
    assert surgery.mono_pan(s), "should change something"
    for route in s.routes():
        pannable = route.find("Pannable")
        if pannable is None:
            continue
        values = {c.get("name"): c.get("value") for c in pannable.iter("Controllable")}
        assert values["pan-width"] == "0"
        assert values["pan-azimuth"] == "0.5"
    assert surgery.mono_pan(s) == [], "second pass must be a no-op"


def test_rename_mixbus_by_number():
    s = new_session()
    surgery.rename_mixbus(s, 9, "NY")
    assert s.bus_names()[8] == "NY"
    assert surgery.rename_mixbus(s, 9, "NY") == []


def test_track_gain_db_roundtrip():
    s = new_session()
    surgery.set_track_gain_db(s, "02 Snare", -6.0)
    value = float(s.controllable(s.find_route("02 Snare"), name="gaincontrol").get("value"))
    assert abs(surgery.linear_to_db(value) + 6.0) < 0.01


def test_delete_route_scrubs_group_membership():
    s = new_session()
    group_before = s.root.find(".//RouteGroup").get("routes").split()
    changes = surgery.delete_route(s, "02 Snare")
    assert changes
    assert "02 Snare" not in s.track_names()
    group_after = s.root.find(".//RouteGroup").get("routes").split()
    assert len(group_after) == len(group_before) - 1


def test_ensure_audiobus_flag():
    s = new_session()
    for route in s.mixbuses():
        pi = route.find("PresentationInfo")
        pi.set("flags", "Mixbus")  # simulate what Lua's set_color() leaves behind
    assert surgery.ensure_audiobus_flag(s), "should restore the flag"
    for route in s.mixbuses():
        assert "AudioBus" in route.find("PresentationInfo").get("flags")
    assert surgery.ensure_audiobus_flag(s) == []


def test_save_writes_backup(tmp_path):
    path = tmp_path / "Example.ardour"
    path.write_text(make_session(), encoding="utf-8")
    s = Session.load(path)
    surgery.rename_mixbus(s, 1, "DRUMS")
    s.save()
    backups = list(tmp_path.glob("*.bak"))
    assert len(backups) == 1
    assert "DRUMS" in Session.load(path).bus_names()
