"""Offline edits on a loaded session.

Every function returns a short, human-readable list of what it changed (or would
change, when `dry=True`), so a CLI can print a diff-like report and the caller can
assert idempotency: running the same operation twice must report no changes.

Nothing here decides *policy*: bus numbers, colours, names and trims are inputs.
"""
from __future__ import annotations

import math

from .session import (
    MASTER_ASSIGN_PARAM,
    NUM_MIXBUSES,
    Session,
    mixbus_assign_param,
)


def _report(changes: list[str], label: str, before, after) -> None:
    if before != after:
        changes.append(f"{label}: {before} -> {after}")


def assign_to_mixbus(session: Session, route_name: str, bus: int) -> list[str]:
    """Route a track into mixbus `bus` (1..12), clearing any other bus assign.

    Console-style routing: a track feeds exactly one mixbus, never the master.
    """
    route = session.find_route(route_name)
    changes: list[str] = []

    master = session.controllable(route, parameter=MASTER_ASSIGN_PARAM)
    _report(changes, f"{route_name} master-assign", master.get("value"), "0")
    master.set("value", "0")

    for n in range(1, NUM_MIXBUSES + 1):
        ctrl = session.controllable(route, parameter=mixbus_assign_param(n))
        wanted = "1" if n == bus else "0"
        _report(changes, f"{route_name} mixbus{n}-assign", ctrl.get("value"), wanted)
        ctrl.set("value", wanted)
    return changes


def assign_to_master(session: Session, route_name: str) -> list[str]:
    """Send a route straight to the master bus (reference tracks, empty returns)."""
    route = session.find_route(route_name)
    changes: list[str] = []

    master = session.controllable(route, parameter=MASTER_ASSIGN_PARAM)
    _report(changes, f"{route_name} master-assign", master.get("value"), "1")
    master.set("value", "1")

    for n in range(1, NUM_MIXBUSES + 1):
        ctrl = session.controllable(route, parameter=mixbus_assign_param(n))
        _report(changes, f"{route_name} mixbus{n}-assign", ctrl.get("value"), "0")
        ctrl.set("value", "0")
    return changes


def set_bus_level(session: Session, route_name: str, bus: int, db: float) -> list[str]:
    """Set the post-fader send level of a track into one mixbus (in dB)."""
    from .session import mixbus_level_param

    route = session.find_route(route_name)
    ctrl = session.controllable(route, parameter=mixbus_level_param(bus))
    linear = 10.0 ** (db / 20.0)
    changes: list[str] = []
    _report(changes, f"{route_name} mixbus{bus}-level", ctrl.get("value"), f"{linear:.6f}")
    ctrl.set("value", f"{linear:.6f}")
    return changes


def set_track_gain_db(session: Session, route_name: str, db: float) -> list[str]:
    """Set a track's fader gain (the `amp` processor's `gaincontrol`)."""
    route = session.find_route(route_name)
    ctrl = None
    for proc in route.findall("Processor"):
        if proc.get("type") == "amp" and proc.get("name") == "Amp":
            for c in proc.iter("Controllable"):
                if c.get("name") == "gaincontrol":
                    ctrl = c
                    break
    if ctrl is None:
        raise KeyError(f"route {route_name!r} has no gaincontrol")
    linear = 10.0 ** (db / 20.0)
    changes: list[str] = []
    _report(changes, f"{route_name} gain", ctrl.get("value"), f"{linear:.6f}")
    ctrl.set("value", f"{linear:.6f}")
    return changes


def mono_pan(session: Session, route_names: list[str] | None = None) -> list[str]:
    """Collapse pan to mono: width 0 at centre (azimuth 0.5).

    Useful when the whole mix is being built in mono on purpose.
    """
    targets = route_names or [r.get("name", "") for r in session.routes()]
    changes: list[str] = []
    for name in targets:
        route = session.find_route(name)
        pannable = route.find("Pannable")
        if pannable is None:
            continue
        for ctrl in pannable.iter("Controllable"):
            key = ctrl.get("name")
            if key == "pan-width":
                _report(changes, f"{name} pan-width", ctrl.get("value"), "0")
                ctrl.set("value", "0")
            elif key == "pan-azimuth":
                _report(changes, f"{name} pan-azimuth", ctrl.get("value"), "0.5")
                ctrl.set("value", "0.5")
    return changes


def rename_mixbus(session: Session, bus: int, new_name: str) -> list[str]:
    """Rename mixbus `bus`. Only the Route `name` attribute is touched.

    Ardour/Mixbus keeps internal port names untouched on a UI rename, so existing
    connections stay valid — we replicate exactly that.
    """
    route = session.find_mixbus(bus)
    before = route.get("name")
    changes: list[str] = []
    _report(changes, f"mixbus {bus} name", before, new_name)
    route.set("name", new_name)
    return changes


def set_route_color(session: Session, route_name: str, rgba: int) -> list[str]:
    """Set `PresentationInfo color` (decimal RGBA, as Ardour stores it)."""
    route = session.find_route(route_name)
    pi = route.find("PresentationInfo")
    if pi is None:
        raise KeyError(f"route {route_name!r} has no PresentationInfo")
    before = pi.get("color")
    changes: list[str] = []
    _report(changes, f"{route_name} color", before, str(rgba))
    pi.set("color", str(rgba))
    return changes


def ensure_audiobus_flag(session: Session) -> list[str]:
    """Restore the `AudioBus` presentation flag on mixbuses.

    Lua's `Route:set_color()` drops that flag, after which Mixbus stops painting
    bus colours correctly. Re-adding it is a two-character fix in the XML.
    """
    changes: list[str] = []
    for route in session.mixbuses():
        pi = route.find("PresentationInfo")
        if pi is None:
            continue
        flags = pi.get("flags", "")
        if "AudioBus" not in flags:
            new = f"{flags},AudioBus" if flags else "AudioBus"
            _report(changes, f"{route.get('name')} flags", flags, new)
            pi.set("flags", new)
    return changes


def delete_route(session: Session, route_name: str) -> list[str]:
    """Remove a track/bus and scrub its id from every `RouteGroup`.

    Deleting tracks is a real edit: the audio files stay on disk (sources are
    shared), only the route and its group membership disappear.
    """
    route = session.find_route(route_name)
    route_id = route.get("id", "")
    changes: list[str] = []

    for group in session.root.iter("RouteGroup"):
        members = (group.get("routes") or "").split()
        if route_id and route_id in members:
            keep = [r for r in members if r != route_id]
            group.set("routes", " ".join(keep) + (" " if keep else ""))
            changes.append(f"group {group.get('name')}: removed id {route_id}")

    for parent in session.root.iter():
        for child in list(parent):
            if child is route:
                parent.remove(child)
                changes.append(f"deleted route {route_name} (id {route_id})")
                return changes
    raise KeyError(f"route {route_name!r} not found in its parent")


def bus_gain_reduction_guess(db: float) -> float:
    """Convenience: linear factor for a dB value (kept for symmetry with scripts)."""
    return 10.0 ** (db / 20.0)


def db_to_linear(db: float) -> float:
    return 10.0 ** (db / 20.0)


def linear_to_db(value: float) -> float:
    return 20.0 * math.log10(value) if value > 0 else float("-inf")
