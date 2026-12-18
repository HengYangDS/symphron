"""Secret redaction of the texts the record stores: the texts go to the scanner in batches, and
every secret the scanner reports is replaced by a mark naming its rule."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import time
from importlib import resources

from symphron import reading

from ..extraction import conventions


class RedactionUnavailable(Exception):
    """The secret scanner cannot run, so words are not stored."""


def _redaction() -> dict:
    return conventions()["redaction"]


def _scanner() -> str | None:
    return shutil.which(_redaction()["scanner"])


def redacted_matches(stored: str, raw: str) -> bool:
    """Whether `raw` is `stored` with each redaction mark standing for any text. The literal
    pieces between the marks are found in order, so the cost stays linear in the text."""
    before, found, after = _redaction()["mark"].partition("{rule}")
    if not found:
        return stored == raw
    pieces, end, pos = [], 0, 0
    while (start := stored.find(before, pos)) >= 0:
        stop = stored.find(after, start + len(before) + 1)
        if stop < 0:
            break  # no later start can find a closing after either
        pieces.append(stored[end:start])
        end = pos = stop + len(after)
    if not pieces:
        return stored == raw
    pieces.append(stored[end:])
    first, last = pieces[0], pieces[-1]
    if len(raw) < len(first) + len(last):
        return False
    if not (raw.startswith(first) and raw.endswith(last)):
        return False
    pos, stop = len(first), len(raw) - len(last)
    for piece in pieces[1:-1]:
        at = raw.find(piece, pos, stop)
        if at < 0:
            return False
        pos = at + len(piece)
    return True


def redact_texts(texts: list[str], deadline: float | None = None) -> list[tuple[str, int]]:
    """Each text with every secret the scanner finds replaced by a mark naming its rule, and the
    number of places replaced. The texts go to the scanner in batches of the declared size, as one
    line-feed-joined stream per batch, with the packaged configuration from an empty directory, so
    neither the working directory nor its environment nor an allow comment in the text decides what
    is found; a scanner that cannot run, or writes a report that is not a list of findings, raises
    RedactionUnavailable. Every secret any batch reports is replaced in every text scanned; a
    match crossing the line feed between two texts of a batch is replaced in each text by the
    piece of it inside that text. A reported secret placed in no scanned text fails the run once
    every scanned text is returned. With a deadline (a `time.monotonic()` value), scanning stops
    there, at a batch boundary or before another text is replaced, and the texts finished so far
    are returned, so the result may be shorter than `texts`; a run cut short by the deadline is
    the deadline reached, while a run that outlasts the scanner's own limit is a scanner that did
    not finish."""
    rules, scanner = _redaction(), _scanner()
    if scanner is None or not os.access(scanner, os.X_OK):
        raise RedactionUnavailable(f"{rules['scanner']} is not on PATH, so words are not stored")

    def left() -> float:
        return float("inf") if deadline is None else deadline - time.monotonic()

    def limit() -> tuple[float, bool]:
        """A run's timeout, and whether it is the deadline rather than the scanner's limit."""
        remaining = left()
        run_limit = rules["run_timeout_seconds"]
        return min(run_limit, remaining), remaining < run_limit

    if left() <= 0:
        return []
    timeout, by_deadline = limit()
    try:
        version = subprocess.run(
            [scanner, "version"],
            capture_output=True,
            text=True,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired as error:
        if by_deadline:
            return []
        raise RedactionUnavailable(f"{rules['scanner']} did not run: {error}") from None
    except OSError as error:
        raise RedactionUnavailable(f"{rules['scanner']} did not run: {error}") from None
    found = tuple(int(n) for n in re.findall(r"\d+", version.stdout)[:3])
    if version.returncode != 0 or found < tuple(
        int(n) for n in rules["minimum_version"].split(".")
    ):
        raise RedactionUnavailable(
            f"{rules['scanner']} {version.stdout.strip()!r} is older than "
            f"{rules['minimum_version']} or failed"
        )
    config = str(resources.files("symphron") / "gitleaks-rules.toml")
    size, secrets, scanned = int(rules["batch_texts"]), {}, []
    # per scanned text: pieces of a match that crossed the join, as (start, end, rule, secret)
    crossing: dict[int, list[tuple[int, int, str, str]]] = {}
    with tempfile.TemporaryDirectory() as empty:
        for start in range(0, len(texts), size):
            if left() <= 0:
                break
            batch = texts[start : start + size]
            timeout, by_deadline = limit()
            try:
                run = subprocess.run(
                    [
                        scanner,
                        "stdin",
                        "--no-banner",
                        "--no-color",
                        "--log-level",
                        "error",
                        "--redact=0",
                        "--report-format",
                        "json",
                        "--report-path",
                        "-",
                        "--exit-code",
                        "0",
                        "--config",
                        config,
                        "--ignore-gitleaks-allow",
                    ],
                    input="\n".join(batch),
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    cwd=empty,
                )
            except subprocess.TimeoutExpired as error:
                if by_deadline:
                    break
                raise RedactionUnavailable(f"{rules['scanner']} did not finish: {error}") from None
            except OSError as error:
                raise RedactionUnavailable(f"{rules['scanner']} did not finish: {error}") from None
            if run.returncode != 0:
                raise RedactionUnavailable(
                    f"{rules['scanner']} exited {run.returncode}: {run.stderr.strip()[:200]}"
                )
            try:
                findings = reading.loads(run.stdout or "[]")
            except ValueError:
                raise RedactionUnavailable(
                    f"{rules['scanner']} wrote a report that is not JSON"
                ) from None
            if not isinstance(findings, list) or not all(
                isinstance(finding, dict)
                and isinstance(finding.get("Secret"), str)
                and finding["Secret"]
                and isinstance(finding.get("RuleID"), str)
                and finding["RuleID"]
                for finding in findings
            ):
                raise RedactionUnavailable(
                    f"{rules['scanner']} wrote a report that is not a list of findings"
                )
            base = len(scanned)
            joined = "\n".join(batch)
            spans, offset = [], 0
            for text in batch:
                spans.append((offset, offset + len(text)))
                offset += len(text) + 1
            for finding in findings:
                secret, rule = finding["Secret"], finding["RuleID"]
                secrets.setdefault(secret, rule)
                at = joined.find(secret)
                while at != -1:
                    stop = at + len(secret)
                    if not any(lo <= at and stop <= hi for lo, hi in spans):
                        for index, (lo, hi) in enumerate(spans):
                            inside = max(at, lo), min(stop, hi)
                            if inside[0] < inside[1]:
                                crossing.setdefault(base + index, []).append(
                                    (inside[0] - lo, inside[1] - lo, rule, secret)
                                )
                    at = joined.find(secret, at + 1)
            scanned.extend(batch)
    ordered = sorted(secrets.items(), key=lambda pair: -len(pair[0]))
    out, used = [], set()
    for index, text in enumerate(scanned):
        if out and left() <= 0:
            break
        taken: list[tuple[int, int, str, str]] = []

        def free(start: int, stop: int, taken: list[tuple[int, int, str, str]] = taken) -> bool:
            return all(stop <= lo or start >= hi for lo, hi, _, _ in taken)

        for start, stop, rule, secret in sorted(crossing.get(index, ())):
            if free(start, stop):
                taken.append((start, stop, rule, secret))
        for secret, rule in ordered:
            at = text.find(secret)
            while at != -1:
                if free(at, at + len(secret)):
                    taken.append((at, at + len(secret), rule, secret))
                at = text.find(secret, at + 1)
        taken.sort()
        pieces, cursor = [], 0
        for start, stop, rule, secret in taken:
            pieces.append(text[cursor:start])
            pieces.append(rules["mark"].format(rule=rule))
            cursor = stop
            used.add(secret)
            # a reported secret nested inside a replaced span counts as used too
            for s2 in list(secrets):
                if s2 != secret:
                    at2 = text.find(s2, start, stop)
                    if at2 != -1:
                        used.add(s2)
        pieces.append(text[cursor:])
        out.append(("".join(pieces), len(taken)))
    if len(out) == len(scanned) and any(secret not in used for secret in secrets):
        raise RedactionUnavailable(
            f"{rules['scanner']} reported a secret that was not found in the scanned texts"
        )
    return out
