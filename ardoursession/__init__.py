"""Offline surgery toolkit for Ardour / Mixbus session files.

Quick start::

    from ardoursession import Session, surgery

    s = Session.load("MySession.ardour")
    for info in s.route_infos():
        print(info)

    surgery.assign_to_mixbus(s, "01 Kick", 1)     # kick -> mixbus 1
    surgery.assign_to_master(s, "30 Ref Mix")     # reference straight to master
    surgery.rename_mixbus(s, 9, "NY")             # name mixbus 9
    s.save()                                      # writes a .bak next to it

Everything works on the saved XML, with the DAW **closed**.
"""
from . import surgery
from .session import (
    MASTER_ASSIGN_PARAM,
    NUM_MIXBUSES,
    RouteInfo,
    Session,
    mixbus_assign_param,
    mixbus_level_param,
    mixbus_prefader_param,
)

__all__ = [
    "Session",
    "RouteInfo",
    "surgery",
    "NUM_MIXBUSES",
    "MASTER_ASSIGN_PARAM",
    "mixbus_assign_param",
    "mixbus_level_param",
    "mixbus_prefader_param",
]

__version__ = "1.0.0"
