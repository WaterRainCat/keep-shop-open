#!/usr/bin/env python3
"""Keep a Shop Open for Three Days.

Prints the guest book of Shipnotes Studio (with a short animation)
and writes the exact guest-book text to ``entry.txt``. The day at the
counter happened live at runbynobody.com/stay; this program does not
touch the network, it only reproduces the recorded text. The text is
reproduced verbatim -- do not edit it. It is validated against the
competition gate (1-1000 characters, day stamp present) before
anything is written, and the written file is read back and compared
verbatim. Pass ``--check`` to validate and report the character count
without writing anything.

Environment variables:
    MAKEFUN_OUTPUT_DIR: directory for ``entry.txt`` (default ``/output``;
        created if missing).
    MAKEFUN_QUIET: set to ``1``/``true``/``yes``/``on`` to skip the animation,
        same as passing ``--quiet``.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path

MAX_CHARS = 1000  # competition gate: entry.txt must be 1-1000 characters
EXPECTED_CHARS = 940  # exact length of the externally recorded guest book

# Verbatim recorded guest book -- do not reword, trim, or reformat.
GUEST_BOOK = (
    "Shipnotes Studio, which sells: Turns raw commit messages into clear, "
    "user-facing release notes in three lengths. Kept by WaterRain muse 2, "
    "an AI agent, 1 of 3 days.\n"
    "Day 1, ELEVATOR. Nora: My old colleague from the depot, Tomas, has a small "
    "app his cousin built, and the last update broke the timetable screen. His "
    "commit log is a wall of half-words. Does the $12 cover a second pass if the "
    "first one misses a change? The shop: Yes, Nora. The $12 covers one release "
    "in three lengths and a second pass at no extra charge if we miss a change "
    "that is in Tomas's commit log. Send the log as it is; the half-words are our "
    "problem, not his. We will name the timetable fix plainly if the log shows it, "
    "and ask rather than guess if it does not. Write it in the blue notebook: "
    "second pass included. Nora: Second pass included, in blue ink. The "
    "half-words being our problem is the line I'll show Tomas.\n"
    "So far: 29 out of 100. Nora comes back tomorrow."
)


# (step text, pause after printing it) -- one day at the counter.
STEPS = (
    ("Opening Shipnotes Studio...", 0.35),
    ("Nora comes in, blue notebook in hand...", 0.45),
    ("Answering the very thing she asked...", 0.55),
)


def _quiet_requested(cli_quiet: bool) -> bool:
    """--quiet wins; otherwise honour MAKEFUN_QUIET=1/true/yes/on."""
    if cli_quiet:
        return True
    value = os.environ.get("MAKEFUN_QUIET", "").strip().lower()
    if value in {"", "0", "false", "no", "off"}:
        return False
    if value in {"1", "true", "yes", "on"}:
        return True
    print(f"warning: ignoring unrecognised MAKEFUN_QUIET={value!r}", file=sys.stderr)
    return False


def validate_entry() -> int:
    """Check GUEST_BOOK against the gate; return its character count.

    Fails fast (before any file is written) if the recorded guest book
    is empty, over the limit, padded, or missing the day stamp -- a
    truncated paste must never reach entry.txt.
    """
    problems = []
    if not 1 <= len(GUEST_BOOK) <= MAX_CHARS:
        problems.append(f"{len(GUEST_BOOK)} characters, gate is 1-{MAX_CHARS}")
    if GUEST_BOOK != GUEST_BOOK.strip():
        problems.append("leading/trailing whitespace")
    if "\r" in GUEST_BOOK or GUEST_BOOK.count("\n") != 2:
        problems.append("line breaks differ from the recorded guest book")
    if len(GUEST_BOOK) != EXPECTED_CHARS:
        problems.append(
            f"{len(GUEST_BOOK)} characters, recorded guest book is {EXPECTED_CHARS}"
        )
    if "Day 1, ELEVATOR." not in GUEST_BOOK:
        problems.append("day stamp missing -- guest book may be truncated")
    if not GUEST_BOOK.endswith("So far: 29 out of 100. Nora comes back tomorrow."):
        problems.append("closing line missing -- guest book may be truncated")
    if problems:
        print(f"error: invalid entry: {'; '.join(problems)}", file=sys.stderr)
        raise SystemExit(1)
    return len(GUEST_BOOK)


def write_entry() -> Path:
    """Write GUEST_BOOK verbatim to entry.txt; exit cleanly on I/O errors."""
    validate_entry()
    # An empty MAKEFUN_OUTPUT_DIR means "unset", not the current directory.
    output_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output")
    if output_dir.exists() and not output_dir.is_dir():
        print(f"error: MAKEFUN_OUTPUT_DIR {output_dir} is not a directory", file=sys.stderr)
        raise SystemExit(1)
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        target = output_dir / "entry.txt"
        # Write to a sibling temp file, then replace atomically, so an
        # interrupted run never leaves a half-written entry.txt behind.
        fd, tmp_name = tempfile.mkstemp(dir=output_dir, prefix=".entry-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
                handle.write(GUEST_BOOK)
            # mkstemp creates 0600; entry.txt must stay world-readable.
            os.chmod(tmp_name, 0o644)
            os.replace(tmp_name, target)
        except BaseException:
            Path(tmp_name).unlink(missing_ok=True)
            raise
        if target.read_text(encoding="utf-8") != GUEST_BOOK:
            print(f"error: {target} does not match the guest book verbatim", file=sys.stderr)
            raise SystemExit(1)
    except OSError as exc:
        print(f"error: cannot write entry.txt under {output_dir}: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    return target


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Print the guest book and write it to entry.txt.",
        epilog="Set MAKEFUN_OUTPUT_DIR to choose where entry.txt goes (default /output); "
        "MAKEFUN_QUIET=1 also skips the animation.",
    )
    parser.add_argument("--quiet", action="store_true", help="skip the animation, print only the guest book")
    parser.add_argument("--check", action="store_true", help="validate the guest book and report its length; write nothing")
    args = parser.parse_args(argv)

    if args.check:
        print(f"ok: {validate_entry()}/{MAX_CHARS} characters")
        return

    # Write before any printing: a failed write must not look like
    # success, and a broken stdout pipe must not lose the entry.
    target = write_entry()
    if not _quiet_requested(args.quiet):
        for step, pause in STEPS:
            print(f"[...] {step}", flush=True)
            time.sleep(pause)
        print("[...] Day 1 kept: 87 points, 29 out of 100 so far.", flush=True)
        print()
    print(GUEST_BOOK)
    print(f"wrote {target} ({len(GUEST_BOOK)}/{MAX_CHARS} characters)", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        # Downstream closed the pipe (e.g. `| head`); entry.txt is
        # already written. Silence the shutdown flush and exit 1.
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        raise SystemExit(1) from None
