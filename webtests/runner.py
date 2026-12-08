"""Subprocess wrappers for sitespeed.io and Lighthouse via npx."""

import os
import shlex
import shutil
import subprocess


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


def _quote_arg(arg):
    """Quote one argument for cmd.exe when it contains metacharacters."""
    arg = str(arg)
    if '"' in arg:
        return arg  # cannot be quoted safely for cmd.exe
    if any(ch in arg for ch in " &|<>^"):
        return f'"{arg}"'
    return arg


def build_sitespeed_command(
    npx,
    urls_file,
    output_dir,
    *,
    runs,
    profile,
    engine,
    browser="chrome",
):
    """sitespeed.io command: throttled, repeated, with video."""
    return [
        npx,
        "sitespeed.io",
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
