"""Builds synthetic `.ardour` sessions for tests and examples.

Only the parts the toolkit touches are modelled: routes with PresentationInfo,
a Pannable block, and the hidden `mbsend` processor with its parameter map.
"""
from __future__ import annotations

from xml.sax.saxutils import escape

NUM_BUSES = 12


def _controllable(name: str, parameter: int, value: str, flags: str = "Toggle") -> str:
    return (f'<Controllable name="{escape(name)}" id="0" flags="{flags}" '
            f'value="{value}" parameter="{parameter}"/>')


def _pannable() -> str:
    return ('<Pannable>'
            '<Controllable name="pan-azimuth" id="0" flags="" value="0.5"/>'
            '<Controllable name="pan-width" id="0" flags="" value="1"/>'
            '<Controllable name="pan-elevation" id="0" flags="" value="0"/>'
            '</Pannable>')


def _mbsend() -> str:
    parts = [
        _controllable("Master Assign", 0, "0"),
        _controllable("Master Pan", 1, "0.5", ""),
    ]
    for n in range(1, NUM_BUSES + 1):
        parts.append(_controllable(f"Mixbus {n}: Assign", 4 * n - 2, "0"))
        parts.append(_controllable(f"Mixbus {n}: Level", 4 * n - 1, "1", "GainLike"))
    return (f'<Processor id="0" name="Mixbus Send" active="1" type="mbsend">'
            + "".join(parts) + "</Processor>")


def _amp(gain: str = "1") -> str:
    return ('<Processor id="0" name="Amp" active="1" type="amp">'
            f'<Controllable name="gaincontrol" id="0" flags="GainLike" value="{gain}"/>'
            '</Processor>')


def track(route_id: int, name: str, order: int, group: str = "") -> str:
    group_attr = f' route-group="{escape(group)}"' if group else ""
    return (f'<Route version="7003" id="{route_id}" name="{escape(name)}"{group_attr} '
            'default-type="audio" active="1">'
            f'<PresentationInfo order="{order}" flags="AudioTrack,OrderSet" color="1113370111"/>'
            + _pannable() + _amp() + _mbsend() +
            "</Route>")


def mixbus(route_id: int, number: int, order: int, name: str,
           with_send: bool = True) -> str:
    """A mixbus route. `with_send=False` keeps example files small."""
    return (f'<Route version="7003" id="{route_id}" name="{escape(name)}" '
            'default-type="audio" active="1">'
            f'<PresentationInfo order="{order}" flags="AudioBus,Mixbus" color="2482043647"/>'
            + _pannable() + (_mbsend() if with_send else "") +
            "</Route>")


def master(route_id: int, order: int) -> str:
    return (f'<Route version="7003" id="{route_id}" name="Master" active="1">'
            f'<PresentationInfo order="{order}" flags="MasterOut" color="0"/>'
            '<Processor id="0" name="Amp" active="1" type="amp">'
            '<Controllable name="gaincontrol" id="0" flags="GainLike" value="1"/>'
            "</Processor></Route>")


def make_session(track_names: list[str] | None = None, bus_names: list[str] | None = None,
                 groups: dict[str, list[int]] | None = None, name: str = "example",
                 bus_with_send: bool = True) -> str:
    """Return a complete, parseable session XML string."""
    track_names = track_names or ["01 Kick", "02 Snare"]
    bus_names = bus_names or [f"Mixbus {n}" for n in range(1, NUM_BUSES + 1)]
    groups = groups or {}

    routes, order = [], 0
    for idx, tname in enumerate(track_names, start=1):
        group = next((g for g, ids in groups.items() if idx in ids), "")
        routes.append(track(1000 + idx, tname, order, group))
        order += 1
    for number, bname in enumerate(bus_names, start=1):
        routes.append(mixbus(2000 + number, number, order, bname, bus_with_send))
        order += 1
    routes.append(master(3000, order))

    group_xml = "".join(
        f'<RouteGroup id="{9000 + i}" name="{escape(g)}" '
        f'routes="{" ".join(str(1000 + t) for t in ids)} " rgba="1113370111"/>'
        for i, (g, ids) in enumerate(groups.items(), start=1)
    )

    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<Session version="7003" uuid="00000000-0000-4000-8000-000000000000" '
        f'name="{escape(name)}" sample-rate="48000" id-counter="9999">'
        f'<Routes>{"".join(routes)}</Routes>'
        f'<RouteGroups>{group_xml}</RouteGroups>'
        "</Session>"
    )
