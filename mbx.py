#!/usr/bin/env python3
"""mbx — command line surgery for Ardour / Mixbus `.ardour` sessions.

Design rules:
  * The DAW must be closed: it rewrites the session file on exit.
  * Every command is idempotent and reports what changed.
  * `--dry` prints the plan and touches nothing.
  * `save()` always leaves a `.pre-<time>.bak` next to the session.

Examples
--------
    python mbx.py list Session.ardour
    python mbx.py assign Session.ardour "01 Kick" --bus 1
    python mbx.py master Session.ardour "99 Reference"
    python mbx.py mono Session.ardour
    python mbx.py rename-bus Session.ardour 9 NY
    python mbx.py delete Session.ardour "29 Empty Return"
    python mbx.py fix-flags Session.ardour
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ardoursession import Session  # noqa: E402
from ardoursession import surgery  # noqa: E402


def _emit(changes: list[str], dry: bool) -> int:
    if not changes:
        print("  (sin cambios: ya estaba así)")
        return 0
    for line in changes:
        print(("  [dry] " if dry else "  ") + line)
    return len(changes)


def _save(session: Session, args, dry: bool) -> None:
    if dry:
        return
    written = session.save(backup=not args.no_backup)
    print(f"escrito: {written}")


def cmd_list(args) -> int:
    s = Session.load(args.session)
    print(f"sesión {s.name!r}  ·  formato {s.format_version}  ·  {s.sample_rate} Hz")
    print(f"\n{len(s.route_infos())} rutas:")
    for info in s.route_infos():
        print("  " + str(info))
    print("\nbuses:", " · ".join(s.bus_names()))
    return 0


def cmd_assign(args) -> int:
    s = Session.load(args.session)
    changes = surgery.assign_to_mixbus(s, args.route, args.bus)
    rc = _emit(changes, args.dry)
    _save(s, args, args.dry)
    return rc


def cmd_master(args) -> int:
    s = Session.load(args.session)
    changes = surgery.assign_to_master(s, args.route)
    rc = _emit(changes, args.dry)
    _save(s, args, args.dry)
    return rc


def cmd_level(args) -> int:
    s = Session.load(args.session)
    changes = surgery.set_bus_level(s, args.route, args.bus, args.db)
    rc = _emit(changes, args.dry)
    _save(s, args, args.dry)
    return rc


def cmd_gain(args) -> int:
    s = Session.load(args.session)
    changes = surgery.set_track_gain_db(s, args.route, args.db)
    rc = _emit(changes, args.dry)
    _save(s, args, args.dry)
    return rc


def cmd_mono(args) -> int:
    s = Session.load(args.session)
    changes = surgery.mono_pan(s, args.route or None)
    rc = _emit(changes, args.dry)
    _save(s, args, args.dry)
    return rc


def cmd_rename_bus(args) -> int:
    s = Session.load(args.session)
    changes = surgery.rename_mixbus(s, args.bus, args.new_name)
    rc = _emit(changes, args.dry)
    _save(s, args, args.dry)
    return rc


def cmd_color(args) -> int:
    s = Session.load(args.session)
    changes = surgery.set_route_color(s, args.route, args.rgba)
    rc = _emit(changes, args.dry)
    _save(s, args, args.dry)
    return rc


def cmd_fix_flags(args) -> int:
    s = Session.load(args.session)
    changes = surgery.ensure_audiobus_flag(s)
    rc = _emit(changes, args.dry)
    _save(s, args, args.dry)
    return rc


def cmd_delete(args) -> int:
    s = Session.load(args.session)
    changes = surgery.delete_route(s, args.route)
    rc = _emit(changes, args.dry)
    _save(s, args, args.dry)
    return rc


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="mbx", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)

    def common(sp):
        sp.add_argument("session", help="ruta al .ardour (con el DAW cerrado)")
        sp.add_argument("--dry", action="store_true", help="solo mostrar el plan")
        sp.add_argument("--no-backup", action="store_true",
                        help="no escribir el .bak previo (no recomendado)")
        return sp

    common(sub.add_parser("list", help="listar rutas y buses")).set_defaults(func=cmd_list)

    sp = common(sub.add_parser("assign", help="rutear una pista a un mixbus"))
    sp.add_argument("route")
    sp.add_argument("--bus", type=int, required=True, help="1..12")
    sp.set_defaults(func=cmd_assign)

    sp = common(sub.add_parser("master", help="mandar una ruta directa al master"))
    sp.add_argument("route")
    sp.set_defaults(func=cmd_master)

    sp = common(sub.add_parser("level", help="nivel (dB) del envío a un mixbus"))
    sp.add_argument("route")
    sp.add_argument("--bus", type=int, required=True)
    sp.add_argument("--db", type=float, required=True)
    sp.set_defaults(func=cmd_level)

    sp = common(sub.add_parser("gain", help="fader de una pista en dB"))
    sp.add_argument("route")
    sp.add_argument("--db", type=float, required=True)
    sp.set_defaults(func=cmd_gain)

    sp = common(sub.add_parser("mono", help="pan a mono (width 0, centro)"))
    sp.add_argument("route", nargs="*", help="rutas concretas (por defecto: todas)")
    sp.set_defaults(func=cmd_mono)

    sp = common(sub.add_parser("rename-bus", help="renombrar un mixbus"))
    sp.add_argument("bus", type=int)
    sp.add_argument("new_name")
    sp.set_defaults(func=cmd_rename_bus)

    sp = common(sub.add_parser("color", help="color RGBA decimal de una ruta"))
    sp.add_argument("route")
    sp.add_argument("rgba", type=int)
    sp.set_defaults(func=cmd_color)

    common(sub.add_parser("fix-flags", help="restaurar el flag AudioBus de los buses")
           ).set_defaults(func=cmd_fix_flags)

    sp = common(sub.add_parser("delete", help="borrar una pista o bus"))
    sp.add_argument("route")
    sp.set_defaults(func=cmd_delete)

    return p


def main(argv=None) -> int:
    # Windows consoles default to a legacy code page; keep accents readable.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):  # pragma: no cover - older runtimes
            pass
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (FileNotFoundError, KeyError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
