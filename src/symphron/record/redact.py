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


def _tokens(text: str, before: str, after: str) -> list[str | None]:
    """The literal pieces of `text` in order, each redaction mark standing as None."""
    pieces, end, pos = [], 0, 0
    while (start := text.find(before, pos)) >= 0:
        stop = text.find(after, start + len(before) + 1)
        if stop < 0:
            break  # no later start can find a closing after either
        pieces.append(text[end:start])
        pieces.append(None)
        end = pos = stop + len(after)
    pieces.append(text[end:])
    out: list[str | None] = []
    for piece in pieces:
        if piece is None:
            if not out or out[-1] is not None:
                out.append(None)
        elif piece:
            out.append(piece)
    return out


def _plain(tokens: list[str | None]) -> list[str | None]:
    """The token list with adjacent wildcards collapsed and empty literals dropped."""
    out: list[str | None] = []
    for token in tokens:
        if token is None:
            if not out or out[-1] is not None:
                out.append(None)
        elif token:
            out.append(token)
    return out


def _compatible(a: list[str | None], b: list[str | None]) -> bool:
    """Whether one text is matched by both lists of literals and wildcards. Each wildcard jumps
    to the occurrences of the other side's next literal with `str.find`, so long runs cost their
    length rather than the product of both lengths."""
    a, b = _plain(a), _plain(b)
    # a pattern that opens or closes with a literal fixes that literal at the text's start or end,
    # so two different literals there cannot share a text
    if a and b and a[0] is not None and b[0] is not None:
        if not (a[0].startswith(b[0]) or b[0].startswith(a[0])):
            return False
    if a and b and a[-1] is not None and b[-1] is not None:
        if not (a[-1].endswith(b[-1]) or b[-1].endswith(a[-1])):
            return False
    stack, seen = [(0, 0, 0, 0)], set()
    while stack:
        i, p, j, q = stack.pop()
        while i < len(a) and a[i] is not None and p == len(a[i]):
            i, p = i + 1, 0
        while j < len(b) and b[j] is not None and q == len(b[j]):
            j, q = j + 1, 0
        if (i, p, j, q) in seen:
            continue
        seen.add((i, p, j, q))
        if i == len(a) or j == len(b):
            rest = b[j:] if i == len(a) else a[i:]
            if all(token is None for token in rest):
                return True
            continue
        ai, bj = a[i], b[j]
        if ai is None and bj is None:
            stack.append((i + 1, 0, j, 0))
            stack.append((i, 0, j + 1, 0))
        elif ai is None:
            if i + 1 == len(a):
                return True  # a trailing wildcard matches whatever follows
            nxt = a[i + 1]
            stack.append((i + 1, 0, j, q))
            stack.append((i, 0, j + 1, 0))
            at = bj.find(nxt, q)
            while at >= 0:
                stack.append((i + 1, 0, j, at))
                at = bj.find(nxt, at + 1)
        elif bj is None:
            if j + 1 == len(b):
                return True
            nxt = b[j + 1]
            stack.append((i, p, j + 1, 0))
            stack.append((i + 1, 0, j, 0))
            at = ai.find(nxt, p)
            while at >= 0:
                stack.append((i, at, j + 1, 0))
                at = ai.find(nxt, at + 1)
        else:
            span = min(len(ai) - p, len(bj) - q)
            if ai[p : p + span] == bj[q : q + span]:
                stack.append((i, p + span, j, q + span))
    return False


def redacted_matches(stored: str, raw: str) -> bool:
    """Whether some text matches both `stored` and `raw`, with each redaction mark in either text
    standing for any text. The literal pieces of both are matched in order with a small search over
    their positions."""
    before, found, after = _redaction()["mark"].partition("{rule}")
    if not found:
        return stored == raw
    return _compatible(_tokens(stored, before, after), _tokens(raw, before, after))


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
    try:
        found = tuple(int(n) for n in re.findall(r"\d+", version.stdout)[:3])
    except ValueError:
        raise RedactionUnavailable(
            f"{rules['scanner']} gave a version this host cannot read"
        ) from None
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
        candidates = list(crossing.get(index, ()))
        for secret, rule in ordered:
            at = text.find(secret)
            while at != -1:
                candidates.append((at, at + len(secret), rule, secret))
                at = text.find(secret, at + 1)
        for start, stop, rule, secret in sorted(candidates, key=lambda s: (s[0], s[0] - s[1])):
            if taken and start < taken[-1][1]:
                lo, hi, first_rule, first_secret = taken[-1]
                taken[-1] = (lo, max(hi, stop), first_rule, first_secret)
            else:
                taken.append((start, stop, rule, secret))
        pieces, cursor = [], 0
        for start, stop, rule, _ in taken:
            pieces.append(text[cursor:start])
            pieces.append(rules["mark"].format(rule=rule))
            cursor = stop
            # every candidate lies inside or overlaps a taken span, so its secret is replaced
            used.update(candidate[3] for candidate in candidates if start <= candidate[0] < stop)
        pieces.append(text[cursor:])
        out.append(("".join(pieces), len(taken)))
    if len(out) == len(scanned) and any(secret not in used for secret in secrets):
        raise RedactionUnavailable(
            f"{rules['scanner']} reported a secret that was not found in the scanned texts"
        )
    return out
