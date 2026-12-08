"""Subprocess wrappers for sitespeed.io and Lighthouse via npx."""

import os
import shlex
import shutil
import subprocess
from pathlib import Path


class ToolMissingError(RuntimeError):
    """Raised when a required external executable is not on PATH."""


def find_npx():
    """Return the npx executable path or raise ToolMissingError."""
    path = shutil.which("npx") or shutil.which("npx.cmd")
    if not path:
        raise ToolMissingError(
            "npx not found on PATH; install Node.js LTS first"
        )
    return path


def _shim_names():
    return ["sitespeed.io.cmd", "sitespeed.io"] if os.name == "nt" else ["sitespeed.io"]


def _npx_bin_dirs():
    """node_modules/.bin dirs inside the npx download cache."""
    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA")
        base = Path(local) / "npm-cache" / "_npx" if local else None
    else:
        base = Path.home() / ".npm" / "_npx"
    if not base or not base.is_dir():
        return []
    return sorted(base.glob("*/node_modules/.bin"))


def find_sitespeed():
    """Locate a runnable sitespeed.io shim, or None to fall back to npx.

    npm exec on some Windows setups fails to spawn package bins and tries
    to open the POSIX shim instead; calling the .cmd shim directly avoids
    that. Order: global PATH install, then newest npx-cache shim.
    """
    for name in _shim_names():
        path = shutil.which(name)
        if path:
            return [path]
    best = None
    for bin_dir in _npx_bin_dirs():
        for name in _shim_names():
            shim = bin_dir / name
            if not shim.exists():
                continue
            if os.name != "nt" and not os.access(shim, os.X_OK):
                continue
            if best is None or shim.stat().st_mtime > best.stat().st_mtime:
                best = shim
    if best is not None:
        return [str(best)]
    return None


def _quote_arg(arg):
    """Quote one argument for cmd.exe when it contains metacharacters."""
    arg = str(arg)
    if '"' in arg:
        return arg  # cannot be quoted safely for cmd.exe
    if any(ch in arg for ch in " &|<>^"):
        return f'"{arg}"'
    return arg


def build_sitespeed_command(
    prefix,
    urls_file,
    output_dir,
    *,
    runs,
    profile,
    engine,
    browser="chrome",
):
    """sitespeed.io command: throttled, repeated, with video.

    ``prefix`` is the argv prefix that invokes sitespeed.io, e.g.
    ``["npx", "sitespeed.io"]`` or ``["sitespeed.io.cmd"]``.
    """
    return [
        *prefix,
        str(urls_file),
        "--browsertime.iterations",
        str(runs),
        "-b",
        browser,
        "--video",
        "--visualMetrics",
        "--browsertime.flushDNS",
        "true",
        "--browsertime.connectivity.engine",
        engine,
        "-c",
        profile,
        "--outputFolder",
        str(output_dir),
    ]


def build_lighthouse_command(
    npx,
    url,
    output_path,
    *,
    chrome_flags="--headless=new",
):
    """Lighthouse performance-only audit writing JSON to output_path."""
    return [
        npx,
        "lighthouse",
        url,
        "--only-categories=performance",
        "--output=json",
        f"--output-path={output_path}",
        f"--chrome-flags={chrome_flags}",
    ]


def format_command(cmd):
    """Human-readable command line for --dry-run output."""
    if os.name == "nt":
        return " ".join(_quote_arg(a) for a in cmd)
    return shlex.join([str(a) for a in cmd])


def run_command(cmd, *, cwd=None, dry_run=False):
    """Run one external command; returns its exit code.

    With ``dry_run`` the command is only printed and 0 is returned.
    """
    printable = format_command(cmd)
    if dry_run:
        print(f"[dry-run] {printable}")
        return 0
    print(f"$ {printable}", flush=True)
    if os.name == "nt":
        # npx resolves to a .cmd shim; a quoted command string keeps
        # characters like '&' in URLs from being parsed by cmd.exe
        cmdline = " ".join(_quote_arg(a) for a in cmd)
        result = subprocess.run(cmdline, shell=True, cwd=cwd)
    else:
        result = subprocess.run(cmd, cwd=cwd)
    if result.returncode != 0:
        raise RuntimeError(f"command failed ({result.returncode}): {printable}")
    return result.returncode
