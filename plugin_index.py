#!/usr/bin/env python3
"""Index VST2 / VST3 plugins into Ardour's and Mixbus' plugin cache.

Why this exists
---------------
The DAW builds its plugin list **at start-up** from cache files, not by walking
your plugin folders:

    %LOCALAPPDATA%\\Mixbus11\\cache\\vst\\*.v2i    (VST2)
    %LOCALAPPDATA%\\Mixbus11\\cache\\vst\\*.v3i    (VST3)

`plugin-path-vst` / `plugin-path-vst3` in the config only control *scanning*.
So a freshly installed plugin that lands after a scan runs will not appear in the
selector until something writes its cache file - and the config is rewritten by
the DAW on exit, so it cannot be edited while the DAW is running.

This script drives the scanner binaries shipped with the DAW directly, which is
useful when the GUI scan refuses, hangs, or when you want to script it.

The `cwd + PATH` trick
----------------------
Some vendor DLLs (notably MAGIX/Boris FX VST2 builds) load a runtime from their
own directory. Called from elsewhere, they block the scanner forever. Scanning
each DLL with `cwd` set to its folder and that folder prepended to `PATH` makes
them index in seconds. Verified: 22/22 plugins indexed, 0 timeouts.

Usage
-----
    python plugin_index.py vst3 --cache-dir <cache/vst> --scanner <ardour-vst3-scanner> \\
        --path "C:/Program Files/Common Files/VST3"

    python plugin_index.py vst2 --cache-dir <cache/vst> --scanner <ardour-vst-scanner> \\
        --path "C:/VST/SomeVendor/x64" --timeout 30 --local-deps
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

FOUND_RE = re.compile(r"Found Plugin:\s*(.+)")
SKIP_RE = re.compile(r"(proxy|stub|unins|setup|redist|vcredist|crashpad)", re.I)


def collect(paths: list[str], suffix: str, recursive: bool) -> list[Path]:
    found: list[Path] = []
    for root in paths:
        base = Path(root)
        if not base.exists():
            print(f"  ! no existe: {base}", file=sys.stderr)
            continue
        pattern = f"*{suffix}"
        it = base.rglob(pattern) if recursive else base.glob(pattern)
        for item in it:
            if suffix == ".dll" and SKIP_RE.search(item.name):
                continue
            found.append(item)
    return sorted(set(found))


def run_scanner(scanner: str, targets: list[Path], *, timeout: int,
                local_deps: bool, batch: int = 12) -> tuple[list[str], list[str]]:
    found: list[str] = []
    failed: list[str] = []
    for i in range(0, len(targets), batch):
        chunk = targets[i:i + batch]
        cwd = None
        env = None
        if local_deps:
            cwd = str(chunk[0].parent)
            env = dict(os.environ)
            env["PATH"] = cwd + os.pathsep + env.get("PATH", "")
        try:
            proc = subprocess.run(
                [scanner, "--force", "--verbose", *[str(t) for t in chunk]],
                cwd=cwd, env=env, capture_output=True, text=True,
                errors="replace", timeout=timeout * len(chunk),
            )
        except subprocess.TimeoutExpired:
            for t in chunk:
                failed.append(f"{t.name}: timeout")
            continue
        out = (proc.stdout or "") + (proc.stderr or "")
        names = FOUND_RE.findall(out)
        found.extend(n.strip() for n in names)
        if not names:
            failed.append(f"{chunk[0].name} (+{len(chunk) - 1}): no plugin found")
        print(f"  {min(i + batch, len(targets))}/{len(targets)} "
              f"-> {len(found)} indexados", flush=True)
    return found, failed


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["vst2", "vst3"])
    ap.add_argument("--scanner", required=True, help="ruta al escáner del DAW")
    ap.add_argument("--cache-dir", required=True,
                    help="carpeta de caché, p.ej. %%LOCALAPPDATA%%/Mixbus11/cache/vst")
    ap.add_argument("--path", action="append", default=[],
                    help="carpeta a escanear (repetible)")
    ap.add_argument("--no-recursive", action="store_true")
    ap.add_argument("--timeout", type=int, default=30, help="segundos por plugin")
    ap.add_argument("--local-deps", action="store_true",
                    help="VST2: usar cwd + PATH de la carpeta del DLL")
    args = ap.parse_args(argv)

    if not Path(args.scanner).is_file():
        print(f"error: escáner no encontrado: {args.scanner}", file=sys.stderr)
        return 2
    if not Path(args.cache_dir).is_dir():
        print(f"error: caché no encontrada: {args.cache_dir}", file=sys.stderr)
        return 2

    suffix = ".vst3" if args.kind == "vst3" else ".dll"
    targets = collect(args.path, suffix, not args.no_recursive)
    print(f"{args.kind}: {len(targets)} candidatos")
    if not targets:
        return 1

    found, failed = run_scanner(args.scanner, targets, timeout=args.timeout,
                                local_deps=args.local_deps)
    print(f"\nindexados ({len(set(found))}):")
    for name in sorted(set(found)):
        print("  +", name)
    if failed:
        print(f"\nfallos ({len(failed)}):")
        for line in failed[:20]:
            print("  -", line)
    return 0 if found else 1


if __name__ == "__main__":
    raise SystemExit(main())
