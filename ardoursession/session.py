"""Reader/writer for Ardour and Mixbus session XML (`.ardour`, format version 7003).

The goal of this module is narrow and deliberate: understand *just enough* of the
session format to read and edit it safely offline, while the DAW is closed.

Facts encoded here were verified against real Mixbus 11.3 sessions (session format
`version="7003"`). See `docs/session-format.md` for the annotated structure.
"""
from __future__ import annotations

import shutil
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

# --- Hidden "mixbus send" parameter map -------------------------------------
# Every track carries a `mbsend` processor whose <Controllable> children are
# addressed by the `parameter` attribute. Verified layout for N = 1..12:
#   Master Assign            -> 0
#   Master Pan               -> 1
#   Mixbus N: Assign         -> 4N - 2
#   Mixbus N: Level          -> 4N - 1   (linear gain, 1.0 = unity)
#   Mixbus N: Pan Enable     -> 4N
#   Mixbus N: Pan            -> 4N + 1
#   Mixbus N: Pre Fader      -> 50 + (N - 1)
MASTER_ASSIGN_PARAM = 0
NUM_MIXBUSES = 12


def mixbus_assign_param(n: int) -> int:
    """Parameter id of `Mixbus N: Assign` (1-based bus number)."""
    _check_bus(n)
    return 4 * n - 2


def mixbus_level_param(n: int) -> int:
    _check_bus(n)
    return 4 * n - 1


def mixbus_prefader_param(n: int) -> int:
    _check_bus(n)
    return 50 + (n - 1)


def _check_bus(n: int) -> None:
    if not 1 <= n <= NUM_MIXBUSES:
        raise ValueError(f"mixbus number must be 1..{NUM_MIXBUSES}, got {n}")


@dataclass(frozen=True)
class RouteInfo:
    """Flattened view of a `<Route>` element."""

    name: str
    route_id: str
    order: int
    flags: str

    @property
    def is_mixbus(self) -> bool:
        return "Mixbus" in self.flags

    @property
    def is_master(self) -> bool:
        return "MasterOut" in self.flags

    @property
    def is_audio_track(self) -> bool:
        return "AudioTrack" in self.flags

    @property
    def is_audio_bus(self) -> bool:
        return "AudioBus" in self.flags

    def __str__(self) -> str:  # pragma: no cover - cosmetic
        kind = "bus" if self.is_mixbus else ("master" if self.is_master else "track")
        return f"{self.order:>3}  {kind:<6} {self.name}  [{self.flags}]"


class Session:
    """An `.ardour` session loaded in memory."""

    def __init__(self, tree: ET.ElementTree, path: Path | None = None):
        self.tree = tree
        self.path = Path(path) if path else None

    # -- construction --------------------------------------------------------
    @classmethod
    def load(cls, path: str | Path) -> "Session":
        p = Path(path)
        if not p.is_file():
            raise FileNotFoundError(p)
        return cls(ET.parse(p), p)

    @classmethod
    def from_string(cls, xml: str) -> "Session":
        return cls(ET.ElementTree(ET.fromstring(xml)))

    def to_string(self) -> str:
        return ET.tostring(self.root, encoding="unicode")

    @property
    def root(self) -> ET.Element:
        return self.tree.getroot()

    # -- session metadata ----------------------------------------------------
    @property
    def name(self) -> str:
        return self.root.get("name", "")

    @property
    def sample_rate(self) -> int:
        return int(self.root.get("sample-rate", "48000"))

    @property
    def format_version(self) -> str:
        return self.root.get("version", "")

    # -- routes --------------------------------------------------------------
    def routes(self) -> list[ET.Element]:
        """All `<Route>` elements, in document order (tracks first, then buses)."""
        return list(self.root.iter("Route"))

    def route_infos(self) -> list[RouteInfo]:
        infos = []
        for route in self.routes():
            pi = route.find("PresentationInfo")
            infos.append(
                RouteInfo(
                    name=route.get("name", ""),
                    route_id=route.get("id", ""),
                    order=int(pi.get("order", "-1")) if pi is not None else -1,
                    flags=pi.get("flags", "") if pi is not None else "",
                )
            )
        return infos

    def mixbuses(self) -> list[ET.Element]:
        """The 12 mixbus routes, ordered by their `PresentationInfo order`."""
        buses = [r for r in self.routes() if self._flags(r).find("Mixbus") >= 0]
        return sorted(buses, key=lambda r: int(r.find("PresentationInfo").get("order", "0")))

    def find_route(self, name: str) -> ET.Element:
        for route in self.routes():
            if route.get("name") == name:
                return route
        raise KeyError(f"route not found: {name!r}")

    def find_mixbus(self, number: int) -> ET.Element:
        _check_bus(number)
        buses = self.mixbuses()
        if len(buses) < number:
            raise KeyError(f"session has only {len(buses)} mixbuses")
        return buses[number - 1]

    def track_names(self) -> list[str]:
        return [i.name for i in self.route_infos() if not i.is_mixbus and not i.is_master]

    def bus_names(self) -> list[str]:
        return [r.get("name", "") for r in self.mixbuses()]

    # -- low level helpers ---------------------------------------------------
    @staticmethod
    def _flags(route: ET.Element) -> str:
        pi = route.find("PresentationInfo")
        return pi.get("flags", "") if pi is not None else ""

    @staticmethod
    def mbsend(route: ET.Element) -> ET.Element:
        for proc in route.findall("Processor"):
            if proc.get("type") == "mbsend":
                return proc
        raise KeyError(f"route {route.get('name')!r} has no mbsend processor")

    @staticmethod
    def controllable(route: ET.Element, *, parameter: int | None = None,
                     name: str | None = None) -> ET.Element:
        """Find a `<Controllable>` by hidden-send `parameter` or by `name`.

        Parameters live in the route's `mbsend` processor; named controls such as
        `gaincontrol` or `pan-width` live in the `amp` processor or in `<Pannable>`.
        """
        scopes: list[ET.Element] = []
        if parameter is not None:
            scopes.append(Session.mbsend(route))
        if name is not None:
            scopes.append(route)
        for scope in scopes:
            for ctrl in scope.iter("Controllable"):
                if parameter is not None and ctrl.get("parameter") == str(parameter):
                    return ctrl
                if name is not None and ctrl.get("name") == name:
                    return ctrl
        raise KeyError(
            f"controllable not found in {route.get('name')!r} "
            f"(parameter={parameter}, name={name})"
        )

    # -- persistence ---------------------------------------------------------
    def save(self, path: str | Path | None = None, *, backup: bool = True) -> Path:
        """Write the session. Returns the written path.

        With `backup=True` the previous file is copied next to it as
        `<name>.pre-<HHMMSS>.bak` before being overwritten.
        """
        target = Path(path) if path else self.path
        if target is None:
            raise ValueError("no target path: pass one or load from a file")
        if backup and target.is_file():
            stamp = time.strftime("%H%M%S")
            shutil.copy2(target, target.with_suffix(target.suffix + f".pre-{stamp}.bak"))
        self.tree.write(target, encoding="UTF-8", xml_declaration=True)
        return target
