#!/usr/bin/env python3
"""Regenerates `examples/minimal_session.xml`.

The example is synthetic on purpose: it models only what the toolkit reads (routes,
presentation flags, Pannable, the hidden mbsend on tracks) so it is safe to publish
and small enough to read in a diff. Mixbuses are written without the hidden send to
keep the file short.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tests"))

from session_factory import make_session  # noqa: E402

OUT = HERE / "minimal_session.xml"


def pretty(xml: str) -> str:
    return xml.replace("><", ">\n<") + "\n"


def main() -> int:
    xml = make_session(
        track_names=["01 Kick", "02 Snare", "07 Bass DI", "99 Reference"],
        groups={"DRUMS": [1, 2], "BASS": [3]},
        name="example-session",
        bus_with_send=False,
    )
    OUT.write_text(pretty(xml), encoding="utf-8", newline="\n")
    print(f"escrito {OUT} ({OUT.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
