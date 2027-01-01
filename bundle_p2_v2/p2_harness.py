#!/usr/bin/env python3
"""Unified P2 Release & Verification Harness for Claudestronomy 2.

Consolidates every release-engineering safeguard distilled from our Opus 5.6
R1-R6 certification audits (SN 2026obc, Pa 30 / SN 1181, PastDex Catalunya,
RXCJ0032-z9.19, Abell 370 lensed stars) into one pre-audited, pure-stdlib,
zero-assert, Windows-hardened module:

1. Strict CLI parsing (`allow_abbrev=False`, duplicate/conflict/positional
   rejection BEFORE any mutation; `--help` never touches outputs).
2. Safe OS-identity path guards (nearest existing ancestor resolved via
   `os.path.realpath`, `os.stat` `(st_dev, st_ino)`, Windows
   `GetFinalPathNameByHandleW`, and loopback UNC normalization; catches
   `\\\\?\\`, UNC `\\\\localhost\\...`, NTFS junctions, case, relative paths;
   never deletes directories the runner did not create).
3. Atomic staging (`_staging` -> `release`) with pre-rename external-pin and
   inventory verification, `root_was_valid` preservation across ALL failures
   (preflight, CLI, binding, static, suite), read-only invalidation fail-closed,
   and 100% checked append-only run-record writes (`prior_run_ids` refusing
   corrupt prior records and A->B->A reuse, with fallback `.status_loss_`
   notice on write failure).
4. Dash-safe diagnostic/path serialization (`write_strict_json` enforcing
   RFC 8259 no-NaN/Inf/dup-keys + U+2013/U+2014 ban strictly on authored prose
   while safely sanitizing external paths/errors; closed `sys.stdout is None`
   `>&-` safe printing).
5. Strict Gate V0 receipt schema validator (`HTTP 429/500 != 0 hits`, live API
   mandatory rather than static HTML, canonical `dexes-org/skydex` repo +
   target alias normalizer) and exact recomputed-vs-rendered consistency
   helpers (`VERDICT.json`, `REPORT.md`, CSVs, PNG hashes, manifests, hygiene).
"""

from __future__ import annotations

import argparse
import ast
import csv
import ctypes
import dataclasses
import hashlib
import io
import json
import math
import os
import re
import socket
import stat
import sys
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

# ---------------------------------------------------------------------------
# Standard Exit Codes & Canonical Constants
# ---------------------------------------------------------------------------

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_CLI_ERROR = 2
EXIT_VERIFY_MISMATCH = 3
EXIT_ARCHIVE_EVIDENCE_ERROR = 4
EXIT_RECEIPT_ERROR = 5
EXIT_INVALIDATION_FAILED = 9
EXIT_PIN_OR_DIAGNOSTIC_UNAUTH = 10
EXIT_REPLAY_MISMATCH = 11
EXIT_STAGING_CONFLICT = 12

CANONICAL_SKYDEX_REPO = "dexes-org/skydex"
DEPRECATED_SKYDEX_REPOS = (
    "macrogrants/skydex",
    "woshuajolk/skydex",
)
BANNED_DASHES = ("\u2013", "\u2014")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
RUN_ID_RE = re.compile(r"^[A-Za-z0-9._:-]{8,128}$")

DISALLOWED_ACCESS_METHODS = frozenset(
    {
        "static_html",
        "html_scrape",
        "web_scrape",
        "manual_html",
        "cached_html",
        "scrape",
    }
)
ALLOWED_ACCESS_METHODS = frozenset(
    {
        "api",
        "tap",
        "git_api",
        "graphql_api",
        "rest_api",
        "llms_txt",
        "vo_tap",
        "s3_api",
        "git_sparse",
    }
)
UNRESOLVED_RECEIPT_STATUSES = frozenset(
    {
        "UNRESOLVED",
        "UNKNOWN",
        "RATE_LIMITED",
        "SERVICE_UNAVAILABLE",
        "ERROR",
        "NOT_CHECKED",
    }
)
CLEAR_RECEIPT_STATUSES = frozenset(
    {
        "CLEAR",
        "ZERO_HITS",
        "OK",
        "PASS",
        "CHECKED",
        "MATCHED",
        "COLLISION_FOUND",
    }
)
DEFAULT_TEXT_EXTENSIONS = frozenset(
    {
        ".py",
        ".md",
        ".txt",
        ".json",
        ".csv",
        ".tsv",
        ".yaml",
        ".yml",
        ".toml",
        ".ini",
        ".cfg",
    }
)


# ---------------------------------------------------------------------------
# Structured Exceptions
# ---------------------------------------------------------------------------


class HarnessError(RuntimeError):
    """Base error for P2 harness failures."""


class CLIValidationError(ValueError):
    """Raised on strict CLI validation failures before any filesystem mutation."""

    def __init__(self, message: str, *, exit_code: int = EXIT_CLI_ERROR):
        super().__init__(message)
        self.exit_code = int(exit_code)


class StrictJSONError(ValueError):
    """Raised when JSON violates RFC 8259 (NaN/Infinity/duplicate keys/syntax)."""


class DashViolationError(ValueError):
    """Raised when authored prose contains banned U+2013 or U+2014 dashes."""


class PathBoundaryError(ValueError):
    """Raised when a path violates OS-identity isolation or stage boundaries."""


class DirectoryOwnershipError(PermissionError):
    """Raised when cleanup is requested on a directory this runner did not create."""


class RunRecordError(HarnessError):
    """Base error for external run-record validation and persistence."""


class RunRecordCorruptError(RunRecordError):
    """Raised when an existing prior run record is unreadable, truncated, or mistyped."""


class RunIdReuseError(RunRecordError):
    """Raised when a run_id repeats last_run_id or any entry in prior_run_ids."""


class StatusWriteError(RunRecordError):
    """Raised when a checked status write fails (after writing fallback loss notice)."""

    def __init__(self, message: str, *, notice_path: Path | None = None):
        super().__init__(message)
        self.notice_path = notice_path


# ---------------------------------------------------------------------------
# Closed-stdout Safe I/O & Dash-Safe Strict JSON Serialization
# ---------------------------------------------------------------------------


def find_banned_dashes(text: str) -> list[tuple[int, str]]:
    """Return list of (index, codepoint_label) for every U+2013/U+2014 in text."""
    hits: list[tuple[int, str]] = []
    for idx, ch in enumerate(text):
        if ch == "\u2013":
            hits.append((idx, "U+2013"))
        elif ch == "\u2014":
            hits.append((idx, "U+2014"))
    return hits


def assert_no_banned_dashes(text: str, *, context: str = "authored text") -> None:
    """Raise DashViolationError if text contains U+2013 or U+2014."""
    hits = find_banned_dashes(text)
    if hits:
        first_idx, label = hits[0]
        raise DashViolationError(
            f"Banned dash {label} found in {context} at offset {first_idx} (total={len(hits)})"
        )


def sanitize_diagnostic_text(text: Any) -> str:
    """Safely convert external paths/errors/titles to dash-free diagnostic text."""
    raw = str(text)
    return raw.replace("\u2013", "-").replace("\u2014", "-")


def sanitize_external_value(obj: Any) -> Any:
    """Recursively sanitize U+2013/U+2014 inside external diagnostic payloads/paths."""
    if isinstance(obj, str):
        return sanitize_diagnostic_text(obj)
    if isinstance(obj, Path):
        return sanitize_diagnostic_text(str(obj))
    if isinstance(obj, list):
        return [sanitize_external_value(item) for item in obj]
    if isinstance(obj, tuple):
        return [sanitize_external_value(item) for item in obj]
    if isinstance(obj, dict):
        return {sanitize_diagnostic_text(k): sanitize_external_value(v) for k, v in obj.items()}
    return obj


def _scan_obj_for_dashes(obj: Any, path: str = "$") -> None:
    if isinstance(obj, str):
        assert_no_banned_dashes(obj, context=f"JSON string at {path}")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _scan_obj_for_dashes(item, f"{path}[{idx}]")
    elif isinstance(obj, tuple):
        for idx, item in enumerate(obj):
            _scan_obj_for_dashes(item, f"{path}[{idx}]")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            key_str = str(k)
            assert_no_banned_dashes(key_str, context=f"JSON key at {path}.{key_str}")
            _scan_obj_for_dashes(v, f"{path}.{key_str}")


def safe_stdout_print(*args: Any, sep: str = " ", end: str = "\n", flush: bool = True) -> bool:
    """Write to sys.stdout safely even when stdout is closed (`>&-`, `sys.stdout is None`)."""
    stream = sys.stdout
    if stream is None or getattr(stream, "closed", False):
        return False
    text = sanitize_diagnostic_text(sep.join(str(a) for a in args) + end)
    try:
        stream.write(text)
        if flush:
            stream.flush()
        return True
    except UnicodeEncodeError:
        enc = getattr(stream, "encoding", None) or "ascii"
        safe = text.encode(enc, errors="replace").decode(enc, errors="replace")
        try:
            stream.write(safe)
            if flush:
                stream.flush()
            return True
        except (BrokenPipeError, OSError, ValueError):
            return False
    except (BrokenPipeError, OSError, ValueError):
        return False


def _reject_duplicate_json_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise StrictJSONError(f"Duplicate JSON key rejected: {k!r}")
        out[k] = v
    return out


def _reject_nonfinite_json_constant(token: str) -> Any:
    raise StrictJSONError(f"Non-RFC-8259 JSON constant rejected: {token!r}")


def loads_strict_json(raw_text: str) -> Any:
    """Parse RFC 8259 strict JSON: rejects NaN, Infinity, -Infinity, and duplicate keys."""
    if not isinstance(raw_text, str):
        raise StrictJSONError(f"Expected str for JSON parsing, got {type(raw_text).__name__}")
    try:
        return json.loads(
            raw_text,
            object_pairs_hook=_reject_duplicate_json_keys,
            parse_constant=_reject_nonfinite_json_constant,
        )
    except StrictJSONError:
        raise
    except ValueError as exc:
        raise StrictJSONError(f"Invalid JSON syntax: {exc}") from exc


def read_strict_json(path: str | Path) -> Any:
    """Read and strictly parse a UTF-8 JSON file."""
    p = Path(path)
    raw = p.read_text(encoding="utf-8")
    return loads_strict_json(raw)


def dumps_strict_json(
    obj: Any,
    *,
    enforce_no_dashes: bool = True,
    sanitize_dashes: bool = False,
    indent: int | None = 2,
    sort_keys: bool = False,
    ensure_ascii: bool = False,
) -> str:
    """Serialize RFC 8259 strict JSON (no NaN/Inf).

    - For authored prose/verdicts: keep `enforce_no_dashes=True, sanitize_dashes=False`
      so accidental U+2013/U+2014 raises `DashViolationError`.
    - For diagnostic/run-record payloads containing external paths or exception text:
      pass `sanitize_dashes=True` so external dashes are normalized instead of crashing.
    """
    payload = sanitize_external_value(obj) if sanitize_dashes else obj
    if enforce_no_dashes:
        _scan_obj_for_dashes(payload)
    try:
        text = json.dumps(
            payload,
            indent=indent,
            sort_keys=sort_keys,
            ensure_ascii=ensure_ascii,
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise StrictJSONError(f"Strict JSON serialization failed: {exc}") from exc
    if enforce_no_dashes:
        assert_no_banned_dashes(text, context="serialized JSON")
    return text + "\n"


def atomic_write_bytes(path: str | Path, data: bytes) -> Path:
    """Atomically write bytes via sibling temp file + fsync + os.replace."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_p2_", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, str(target))
        return target
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def atomic_write_text(
    path: str | Path,
    text: str,
    *,
    enforce_no_dashes: bool = True,
    sanitize_dashes: bool = False,
) -> Path:
    """Atomically write UTF-8 LF text with optional dash enforcement or sanitization."""
    out = sanitize_diagnostic_text(text) if sanitize_dashes else text
    if enforce_no_dashes:
        assert_no_banned_dashes(out, context=f"file {Path(path).name}")
    normalized = out.replace("\r\n", "\n")
    return atomic_write_bytes(path, normalized.encode("utf-8"))


def write_strict_json(
    path: str | Path,
    obj: Any,
    *,
    enforce_no_dashes: bool = True,
    sanitize_dashes: bool = False,
    indent: int | None = 2,
    sort_keys: bool = False,
    ensure_ascii: bool = False,
    atomic: bool = True,
) -> Path:
    """Write RFC 8259 strict JSON atomically with dash policy enforcement."""
    text = dumps_strict_json(
        obj,
        enforce_no_dashes=enforce_no_dashes,
        sanitize_dashes=sanitize_dashes,
        indent=indent,
        sort_keys=sort_keys,
        ensure_ascii=ensure_ascii,
    )
    if atomic:
        return atomic_write_bytes(path, text.encode("utf-8"))
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="\n")
    return target


# ---------------------------------------------------------------------------
# Strict CLI Parsing (Zero Mutation Before Validation; --help Safe)
# ---------------------------------------------------------------------------


def validate_sha256_hex(
    value: str | None,
    *,
    label: str = "sha256",
    reject_all_zero: bool = True,
) -> str:
    """Validate an exact 64-character hexadecimal SHA-256 digest."""
    if not isinstance(value, str):
        raise CLIValidationError(f"{label}: expected 64-hex SHA-256 string", exit_code=EXIT_CLI_ERROR)
    cleaned = value.strip()
    if not SHA256_RE.fullmatch(cleaned):
        raise CLIValidationError(
            f"{label}: invalid SHA-256 digest (len={len(cleaned)}, expected 64 hex chars)",
            exit_code=EXIT_CLI_ERROR,
        )
    low = cleaned.lower()
    if reject_all_zero and low == ("0" * 64):
        raise CLIValidationError(
            f"{label}: all-zero placeholder SHA-256 digest rejected",
            exit_code=EXIT_CLI_ERROR,
        )
    return low


class StrictArgumentParser(argparse.ArgumentParser):
    """Hardened ArgumentParser with allow_abbrev=False, duplicate/conflict/positional checks.

    Guarantees:
    - Never writes usage/errors to stderr when `silent_stderr=True` (0 B stderr contract).
    - Rejects abbreviations, duplicate flags, conflicting pairs, unknown flags, and
      unexpected positional arguments BEFORE caller performs any filesystem mutation.
    - `--help` / `-h` emits help via `safe_stdout_print` and raises/returns cleanly
      without touching any output files.
    """

    def __init__(
        self,
        *args: Any,
        silent_stderr: bool = True,
        allow_positionals: bool = False,
        **kwargs: Any,
    ) -> None:
        kwargs["allow_abbrev"] = False
        kwargs.setdefault("add_help", True)
        self._silent_stderr = bool(silent_stderr)
        self._allow_positionals = bool(allow_positionals)
        self._allow_duplicate_dests: set[str] = set()
        self._conflict_pairs: list[tuple[str, str, int, str]] = []
        super().__init__(*args, **kwargs)

    def add_argument(self, *args: Any, allow_duplicate: bool = False, **kwargs: Any) -> argparse.Action:
        action = super().add_argument(*args, **kwargs)
        if allow_duplicate or kwargs.get("action") in ("append", "append_const", "extend", "count"):
            self._allow_duplicate_dests.add(action.dest)
        return action

    def add_conflict_pair(
        self,
        flag_a: str,
        flag_b: str,
        *,
        exit_code: int = EXIT_CLI_ERROR,
        reason: str = "",
    ) -> None:
        self._conflict_pairs.append((flag_a, flag_b, int(exit_code), reason))

    def _option_map(self) -> dict[str, argparse.Action]:
        mapping: dict[str, argparse.Action] = {}
        for act in self._actions:
            for opt in act.option_strings:
                mapping[opt] = act
        return mapping

    def error(self, message: str) -> Any:
        raise CLIValidationError(sanitize_diagnostic_text(message), exit_code=EXIT_CLI_ERROR)

    def print_help(self, file: Any = None) -> None:
        if file is None:
            safe_stdout_print(self.format_help(), end="")
        else:
            super().print_help(file=file)

    def exit(self, status: int = 0, message: str | None = None) -> Any:
        if message:
            if status == 0 or self._silent_stderr:
                safe_stdout_print(message, end="")
            else:
                sys.stderr.write(sanitize_diagnostic_text(message))
        raise SystemExit(status)

    def _prescan_argv(self, raw_argv: Sequence[str]) -> bool:
        """Scan raw argv for --help, duplicates, unknown flags, and unexpected positionals.

        Returns True if help was requested (and printed), False otherwise.
        """
        opt_map = self._option_map()
        seen_dests: dict[str, str] = {}
        seen_opts: set[str] = set()
        tokens = list(raw_argv)

        # Help takes precedence cleanly with ZERO side effects
        for tok in tokens:
            if tok == "--":
                break
            if tok in ("-h", "--help"):
                self.print_help()
                return True

        i = 0
        after_double_dash = False
        while i < len(tokens):
            tok = tokens[i]
            if after_double_dash:
                if not self._allow_positionals:
                    raise CLIValidationError(
                        f"Unexpected positional argument: {sanitize_diagnostic_text(tok)!r}",
                        exit_code=EXIT_CLI_ERROR,
                    )
                i += 1
                continue
            if tok == "--":
                after_double_dash = True
                i += 1
                continue
            if tok.startswith("-") and tok != "-":
                opt_name = tok.split("=", 1)[0]
                if opt_name not in opt_map:
                    raise CLIValidationError(
                        f"Unknown or abbreviated option rejected: {sanitize_diagnostic_text(opt_name)!r}",
                        exit_code=EXIT_CLI_ERROR,
                    )
                act = opt_map[opt_name]
                if act.dest not in self._allow_duplicate_dests and act.dest in seen_dests:
                    raise CLIValidationError(
                        f"Duplicate flag rejected: {opt_name} (already provided via {seen_dests[act.dest]})",
                        exit_code=EXIT_CLI_ERROR,
                    )
                seen_dests[act.dest] = opt_name
                seen_opts.add(opt_name)
                # Advance past value token if option consumes an argument and did not use '='
                takes_value = act.nargs != 0 and not isinstance(
                    act,
                    (
                        argparse._StoreTrueAction,
                        argparse._StoreFalseAction,
                        argparse._StoreConstAction,
                        argparse._CountAction,
                        argparse._HelpAction,
                        argparse._VersionAction,
                    ),
                )
                if takes_value and "=" not in tok:
                    if i + 1 >= len(tokens):
                        raise CLIValidationError(
                            f"Option {opt_name} requires a value",
                            exit_code=EXIT_CLI_ERROR,
                        )
                    i += 2
                else:
                    i += 1
            else:
                if not self._allow_positionals:
                    raise CLIValidationError(
                        f"Unexpected positional argument: {sanitize_diagnostic_text(tok)!r}",
                        exit_code=EXIT_CLI_ERROR,
                    )
                i += 1

        # Check conflict pairs by destination so option aliases are caught too
        for flag_a, flag_b, code, reason in self._conflict_pairs:
            act_a = opt_map.get(flag_a)
            act_b = opt_map.get(flag_b)
            has_a = (act_a.dest in seen_dests) if act_a else (flag_a in seen_opts)
            has_b = (act_b.dest in seen_dests) if act_b else (flag_b in seen_opts)
            if has_a and has_b:
                msg = reason or f"Conflicting options cannot be combined: {flag_a} and {flag_b}"
                raise CLIValidationError(msg, exit_code=code)

        return False

    def parse_strict(self, argv: Sequence[str] | None = None) -> tuple[argparse.Namespace | None, int]:
        """Parse argv strictly.

        Returns:
            (namespace, 0) on valid parse.
            (None, 0) when `--help` / `-h` was requested (no filesystem mutation!).
        Raises:
            CLIValidationError on any invalid, duplicate, conflicting, or positional CLI input.
        """
        tokens = list(sys.argv[1:] if argv is None else argv)
        if self._prescan_argv(tokens):
            return None, EXIT_OK
        ns = super().parse_args(tokens)
        return ns, EXIT_OK


def build_p2_standard_parser(prog: str = "reproduce_all.py", description: str = "") -> StrictArgumentParser:
    """Create the standardized R6-grade P2 runner CLI parser with conflict rules."""
    parser = StrictArgumentParser(
        prog=prog,
        description=description or "P2 discovery bundle verifier and deterministic builder.",
        silent_stderr=True,
        allow_positionals=False,
    )
    parser.add_argument("--check-manifest", action="store_true", help="Run full pinned rebuild/manifest verification.")
    parser.add_argument("--verify-only", action="store_true", help="Read-only verification of existing sealed release.")
    parser.add_argument("--run-tests", action="store_true", help="Execute tamper/regression suite before commit.")
    parser.add_argument(
        "--diagnostic-stage-only",
        action="store_true",
        help="Private non-authorizing diagnostic staging (never publishes release/, exits 10).",
    )
    parser.add_argument(
        "--diagnostic-unpinned",
        action="store_true",
        help="Non-authorizing unpinned diagnostic mode (never publishes release/, exits 10).",
    )
    parser.add_argument("--stage-dir", type=str, default=None, help="Explicit external stage directory path.")
    parser.add_argument("--out-dir", type=str, default=None, help="Explicit external output directory path.")
    parser.add_argument("--run-id", type=str, default=None, help="Unique caller run identifier (>= 8 chars).")
    parser.add_argument("--run-record", type=str, default=None, help="External run-record JSON path outside bundle root.")
    parser.add_argument("--trusted-runner-sha256", type=str, default=None, help="Expected SHA-256 of runner script.")
    parser.add_argument("--trusted-manifest-sha256", type=str, default=None, help="Expected SHA-256 of outer manifest.")
    parser.add_argument(
        "--trusted-input-manifest-sha256",
        type=str,
        default=None,
        help="Expected SHA-256 of input manifest.",
    )
    parser.add_argument("--trusted-marker-sha256", type=str, default=None, help="Expected SHA-256 of release marker.")

    # R6-verified conflict matrix
    parser.add_conflict_pair(
        "--check-manifest",
        "--diagnostic-stage-only",
        exit_code=EXIT_PIN_OR_DIAGNOSTIC_UNAUTH,
        reason="--check-manifest cannot be combined with --diagnostic-stage-only",
    )
    parser.add_conflict_pair("--check-manifest", "--verify-only", exit_code=EXIT_CLI_ERROR)
    parser.add_conflict_pair("--check-manifest", "--diagnostic-unpinned", exit_code=EXIT_CLI_ERROR)
    parser.add_conflict_pair("--diagnostic-stage-only", "--verify-only", exit_code=EXIT_CLI_ERROR)
    parser.add_conflict_pair("--diagnostic-stage-only", "--diagnostic-unpinned", exit_code=EXIT_CLI_ERROR)
    parser.add_conflict_pair("--run-tests", "--verify-only", exit_code=EXIT_CLI_ERROR)
    return parser


def parse_p2_standard_cli(
    argv: Sequence[str] | None = None,
    *,
    parser: StrictArgumentParser | None = None,
) -> tuple[argparse.Namespace | None, int, str | None]:
    """Parse standard P2 CLI args and validate SHA-256 pin syntax before any side effects."""
    ap = parser or build_p2_standard_parser()
    try:
        ns, rc = ap.parse_strict(argv)
        if ns is None:
            return None, rc, None
        for attr in (
            "trusted_runner_sha256",
            "trusted_manifest_sha256",
            "trusted_input_manifest_sha256",
            "trusted_marker_sha256",
        ):
            val = getattr(ns, attr, None)
            if val is not None:
                setattr(ns, attr, validate_sha256_hex(val, label=f"--{attr.replace('_', '-')}"))
        return ns, EXIT_OK, None
    except CLIValidationError as exc:
        return None, exc.exit_code, str(exc)


# ---------------------------------------------------------------------------
# Safe OS-Identity Path Guards & Directory Ownership Tracker
# ---------------------------------------------------------------------------


def _local_hostnames_lower() -> set[str]:
    names = {"localhost", "127.0.0.1", "::1", "."}
    for candidate in (
        os.environ.get("COMPUTERNAME", ""),
        socket.gethostname(),
        socket.getfqdn(),
    ):
        cleaned = candidate.strip().lower()
        if cleaned:
            names.add(cleaned)
            if "." in cleaned:
                names.add(cleaned.split(".", 1)[0])
    return names


def normalize_windows_path_aliases(raw_path: str | Path) -> str:
    """Normalize Windows \\\\?\\, \\\\?\\UNC\\, and local loopback admin-share UNC paths."""
    text = str(raw_path).strip()
    if os.name != "nt":
        return os.path.abspath(text)

    # Strip extended-length prefix cleanly
    if text.startswith("\\\\?\\UNC\\") or text.startswith("//?/UNC/"):
        text = "\\\\" + text[8:]
    elif text.startswith("\\\\?\\") or text.startswith("//?/"):
        text = text[4:]
    elif text.startswith("\\\\.\\") or text.startswith("//./"):
        text = text[4:]

    # Convert local admin-share loopback UNC (\\localhost\D$\foo, \\127.0.0.1\D$\foo, \\HOST\D$\foo)
    norm_slashes = text.replace("/", "\\")
    m = re.match(r"^\\\\([^\\]+)\\([A-Za-z])\$(\\.*)?$", norm_slashes)
    if m:
        host = m.group(1).lower()
        drive = m.group(2).upper()
        rest = m.group(3) or "\\"
        if host in _local_hostnames_lower():
            norm_slashes = f"{drive}:{rest}"

    return os.path.abspath(norm_slashes)


def _win_is_reparse_point(path_str: str) -> bool:
    if os.name != "nt":
        return os.path.islink(path_str)
    if os.path.islink(path_str):
        return True
    try:
        attrs = ctypes.windll.kernel32.GetFileAttributesW(str(path_str))
        invalid_attrs = 0xFFFFFFFF
        reparse_flag = 0x0400
        return attrs != invalid_attrs and bool(attrs & reparse_flag)
    except Exception:
        return False


def _win_get_final_path(path_str: str) -> str | None:
    """Resolve final canonical path via Win32 GetFinalPathNameByHandleW."""
    if os.name != "nt":
        return None
    try:
        from ctypes import wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        create_file = kernel32.CreateFileW
        create_file.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.LPVOID,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.HANDLE,
        ]
        create_file.restype = wintypes.HANDLE
        get_final = kernel32.GetFinalPathNameByHandleW
        get_final.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
        get_final.restype = wintypes.DWORD
        close_handle = kernel32.CloseHandle
        close_handle.argtypes = [wintypes.HANDLE]
        close_handle.restype = wintypes.BOOL

        invalid_handle = wintypes.HANDLE(-1).value
        # desired_access=0 works even on locked or restricted directories
        handle = create_file(str(path_str), 0, 7, None, 3, 0x02000000, None)
        if handle == invalid_handle:
            return None
        try:
            for flag in (0x1, 0x0):  # VOLUME_NAME_GUID first, then VOLUME_NAME_DOS
                buf_len = get_final(handle, None, 0, flag)
                if buf_len > 0:
                    buf = ctypes.create_unicode_buffer(buf_len + 2)
                    n = get_final(handle, buf, len(buf), flag)
                    if n > 0:
                        return buf.value
            return None
        finally:
            close_handle(handle)
    except Exception:
        return None


def _safe_stat_id(path_str: str) -> tuple[int, int] | None:
    try:
        st = os.stat(path_str)
        if st.st_ino != 0 or os.name != "nt":
            return (int(st.st_dev), int(st.st_ino))
        return None
    except OSError:
        return None


def _norm_segment(segment: str) -> str:
    return segment.casefold() if os.name == "nt" else segment


@dataclasses.dataclass(frozen=True)
class PathIdentity:
    """OS-level canonical identity of an existing or not-yet-created path."""

    raw_path: str
    normalized_path: str
    existing_ancestor: str
    ancestor_realpath: str
    win_final_path: str | None
    stat_id: tuple[int, int] | None
    ancestor_chain_ids: tuple[tuple[int, int], ...]
    relative_tail: tuple[str, ...]
    exists: bool
    is_symlink_or_junction: bool


def resolve_os_identity(path: str | Path) -> PathIdentity:
    """Resolve OS identity by walking to nearest existing ancestor + stat + Win32 final path."""
    raw = str(path)
    normalized = normalize_windows_path_aliases(raw)

    # Walk upward from normalized path until finding an existing ancestor
    probe = normalized
    tail_parts: list[str] = []
    while True:
        if os.path.lexists(probe):
            break
        parent, leaf = os.path.split(probe)
        if not leaf or parent == probe:
            break
        tail_parts.append(_norm_segment(leaf))
        probe = parent

    tail_parts.reverse()
    exists = len(tail_parts) == 0 and os.path.lexists(probe)

    # Check if raw path itself or existing ancestor is a symlink/junction
    is_link = _win_is_reparse_point(raw) or _win_is_reparse_point(probe)

    # Resolve realpath and stat identity of nearest existing ancestor
    try:
        real_anc = os.path.realpath(probe)
    except OSError:
        real_anc = probe
    real_anc_norm = normalize_windows_path_aliases(real_anc)

    # Prefer stat on real_anc_norm (or raw if it exists and resolves through SMB/UNC)
    stat_id = _safe_stat_id(real_anc_norm)
    if stat_id is None and exists:
        stat_id = _safe_stat_id(raw)

    win_final = _win_get_final_path(real_anc_norm)
    if win_final is None and exists:
        win_final = _win_get_final_path(raw)

    # Walk ALL existing ancestors from real_anc_norm up to filesystem root collecting (st_dev, st_ino)
    chain: list[tuple[int, int]] = []
    seen_ids: set[tuple[int, int]] = set()
    cur = real_anc_norm
    for _ in range(256):
        sid = _safe_stat_id(cur)
        if sid is not None and sid not in seen_ids:
            seen_ids.add(sid)
            chain.append(sid)
        parent = os.path.dirname(cur)
        if not parent or parent == cur:
            break
        cur = parent

    # Also ensure stat_id of raw existing ancestor (e.g., UNC loopback) is recorded
    if stat_id is not None and stat_id not in seen_ids:
        chain.insert(0, stat_id)

    return PathIdentity(
        raw_path=raw,
        normalized_path=normalized,
        existing_ancestor=probe,
        ancestor_realpath=real_anc_norm,
        win_final_path=win_final,
        stat_id=stat_id,
        ancestor_chain_ids=tuple(chain),
        relative_tail=tuple(tail_parts),
        exists=exists,
        is_symlink_or_junction=is_link,
    )


def _tail_is_prefix(short_tail: tuple[str, ...], long_tail: tuple[str, ...]) -> bool:
    return len(short_tail) <= len(long_tail) and long_tail[: len(short_tail)] == short_tail


def paths_overlap(path_a: str | Path, path_b: str | Path) -> bool:
    """Return True iff path_a and path_b refer to the same location or one contains the other.

    Immune to \\\\?\\ prefixes, UNC \\\\localhost\\D$\\ aliases, NTFS junctions,
    symlinks, case differences, relative `..`, and not-yet-created subdirectories.
    """
    id_a = resolve_os_identity(path_a)
    id_b = resolve_os_identity(path_b)

    # Primary check: OS kernel file identity (st_dev, st_ino) on nearest existing ancestors
    if id_a.stat_id is not None and id_b.stat_id is not None:
        if id_a.stat_id == id_b.stat_id:
            if _tail_is_prefix(id_a.relative_tail, id_b.relative_tail) or _tail_is_prefix(
                id_b.relative_tail, id_a.relative_tail
            ):
                return True
        if id_a.stat_id in id_b.ancestor_chain_ids and len(id_a.relative_tail) == 0:
            return True
        if id_b.stat_id in id_a.ancestor_chain_ids and len(id_b.relative_tail) == 0:
            return True

    # Secondary check: Win32 final path / normalized realpath component comparison
    def _canonical_parts(ident: PathIdentity) -> tuple[str, ...]:
        base = ident.win_final_path or ident.ancestor_realpath
        base_norm = normalize_windows_path_aliases(base)
        drive, rest = os.path.splitdrive(base_norm)
        parts = [_norm_segment(drive)] if drive else []
        for seg in rest.replace("/", "\\").split("\\"):
            if seg:
                parts.append(_norm_segment(seg))
        parts.extend(ident.relative_tail)
        return tuple(parts)

    parts_a = _canonical_parts(id_a)
    parts_b = _canonical_parts(id_b)
    if parts_a and parts_b:
        if _tail_is_prefix(parts_a, parts_b) or _tail_is_prefix(parts_b, parts_a):
            return True
    return False


def assert_safe_stage_path(
    stage_path: str | Path,
    *,
    forbidden_roots: Sequence[str | Path],
    require_absent: bool = True,
    reject_symlink_target: bool = True,
) -> Path:
    """Validate that a stage/sandbox directory is strictly outside all forbidden roots.

    Closes PastDex R5 defects 3a & 3b:
    - Refuses any path overlapping bundle root, data dir, release dir, or their ancestors.
    - Refuses existing files, populated directories, and (when require_absent=True)
      existing empty directories.
    - Refuses symlink/junction targets.
    """
    if not str(stage_path).strip():
        raise PathBoundaryError("Empty stage path rejected")

    ident = resolve_os_identity(stage_path)
    for root in forbidden_roots:
        if paths_overlap(stage_path, root):
            raise PathBoundaryError(
                f"Stage path overlaps protected boundary: "
                f"{sanitize_diagnostic_text(stage_path)} vs {sanitize_diagnostic_text(root)}"
            )

    if reject_symlink_target and ident.exists and ident.is_symlink_or_junction:
        raise PathBoundaryError(
            f"Stage path cannot be a symlink or junction: {sanitize_diagnostic_text(stage_path)}"
        )

    target = Path(ident.normalized_path)
    if target.exists():
        if not target.is_dir():
            raise PathBoundaryError(
                f"Stage path already exists and is not a directory: {sanitize_diagnostic_text(stage_path)}"
            )
        if require_absent:
            raise PathBoundaryError(
                f"Stage directory already exists (must be fresh/absent): {sanitize_diagnostic_text(stage_path)}"
            )
        if any(target.iterdir()):
            raise PathBoundaryError(
                f"Stage directory already exists and is non-empty: {sanitize_diagnostic_text(stage_path)}"
            )
    return target


def clear_readonly_attr(path: str | Path) -> None:
    """Clear read-only attribute on Windows (Win32 SetFileAttributesW) and POSIX."""
    p_str = str(path)
    if os.name == "nt":
        try:
            kernel32 = ctypes.windll.kernel32
            attrs = kernel32.GetFileAttributesW(p_str)
            invalid_attrs = 0xFFFFFFFF
            readonly_flag = 0x0001
            if attrs != invalid_attrs and (attrs & readonly_flag):
                kernel32.SetFileAttributesW(p_str, attrs & ~readonly_flag)
        except Exception:
            pass
    try:
        st = os.lstat(p_str)
        os.chmod(p_str, st.st_mode | stat.S_IWRITE | stat.S_IREAD)
    except OSError:
        pass


class OwnedDirectoryTracker:
    """Tracks directories actually created by this runner; refuses deleting non-owned dirs."""

    def __init__(self) -> None:
        self._owned_stat_ids: set[tuple[int, int]] = set()
        self._owned_realpaths: set[str] = set()

    def create_owned_dir(self, path: str | Path) -> Path:
        """Create a brand-new directory (`exist_ok=False`) and claim ownership."""
        target = Path(normalize_windows_path_aliases(path))
        if target.exists():
            raise DirectoryOwnershipError(
                f"Refusing to claim pre-existing directory: {sanitize_diagnostic_text(target)}"
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.mkdir(exist_ok=False)
        ident = resolve_os_identity(target)
        if ident.stat_id is not None:
            self._owned_stat_ids.add(ident.stat_id)
        self._owned_realpaths.add(os.path.normcase(ident.ancestor_realpath))
        return target

    def is_owned(self, path: str | Path) -> bool:
        ident = resolve_os_identity(path)
        if not ident.exists:
            return False
        if ident.stat_id is not None and ident.stat_id in self._owned_stat_ids:
            return True
        return os.path.normcase(ident.ancestor_realpath) in self._owned_realpaths

    def remove_owned_dir(self, path: str | Path) -> list[str]:
        """Delete an owned directory tree. Raises DirectoryOwnershipError if NOT owned."""
        if not self.is_owned(path):
            raise DirectoryOwnershipError(
                f"Refusing to delete directory not created by this runner: {sanitize_diagnostic_text(path)}"
            )
        ident = resolve_os_identity(path)
        target = Path(ident.ancestor_realpath)
        remaining = _force_remove_tree(target)
        if not remaining:
            if ident.stat_id is not None:
                self._owned_stat_ids.discard(ident.stat_id)
            self._owned_realpaths.discard(os.path.normcase(ident.ancestor_realpath))
        return remaining


def _force_remove_tree(root: Path) -> list[str]:
    """Remove directory tree clearing read-only bits; return list of any undeletable paths."""
    if not root.exists() and not root.is_symlink():
        return []
    remaining: list[str] = []
    if root.is_symlink() or _win_is_reparse_point(str(root)):
        try:
            clear_readonly_attr(root)
            if root.is_dir():
                os.rmdir(root)
            else:
                os.unlink(root)
        except OSError:
            remaining.append(sanitize_diagnostic_text(root))
        return remaining

    for dirpath, dirnames, filenames in os.walk(root, topdown=False, followlinks=False):
        for fname in filenames:
            fpath = Path(dirpath) / fname
            clear_readonly_attr(fpath)
            try:
                os.unlink(fpath)
            except OSError:
                remaining.append(sanitize_diagnostic_text(fpath))
        for dname in dirnames:
            dpath = Path(dirpath) / dname
            clear_readonly_attr(dpath)
            try:
                os.rmdir(dpath)
            except OSError:
                remaining.append(sanitize_diagnostic_text(dpath))

    clear_readonly_attr(root)
    try:
        os.rmdir(root)
    except OSError:
        if root.exists():
            remaining.append(sanitize_diagnostic_text(root))
    return remaining


# ---------------------------------------------------------------------------
# Fail-Closed Output Invalidation, Checked Run Records, Atomic Staging
# ---------------------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class InvalidationResult:
    preserved_valid_root: bool
    ok: bool
    remaining_paths: tuple[str, ...]
    revocation_marker: Path | None


def invalidate_outputs_fail_closed(
    release_dir: str | Path,
    *,
    root_was_valid: bool,
    revocation_marker_path: str | Path | None = None,
    reason: str = "release_invalidation",
) -> InvalidationResult:
    """Invalidate stale/corrupt outputs fail-closed while preserving valid sealed roots.

    - If `root_was_valid=True`: NEVER touches `release_dir` (fixes Pa 30 R5-1).
    - If `root_was_valid=False`: clears read-only attributes and deletes `release_dir`;
      if ANY file remains locked/undeletable, writes explicit `RELEASE_REVOKED.json`
      marker and returns `ok=False` (fixes RXCJ0032 R1 B11).
    """
    target = Path(normalize_windows_path_aliases(release_dir))
    if root_was_valid:
        return InvalidationResult(
            preserved_valid_root=True,
            ok=True,
            remaining_paths=(),
            revocation_marker=None,
        )

    if not target.exists() and not target.is_symlink():
        return InvalidationResult(
            preserved_valid_root=False,
            ok=True,
            remaining_paths=(),
            revocation_marker=None,
        )

    remaining = _force_remove_tree(target)
    if not remaining and not target.exists():
        return InvalidationResult(
            preserved_valid_root=False,
            ok=True,
            remaining_paths=(),
            revocation_marker=None,
        )

    marker = Path(revocation_marker_path) if revocation_marker_path else (target.parent / "RELEASE_REVOKED.json")
    payload = {
        "schema": "claudestronomy2.release_revocation.v2",
        "status": "INVALIDATION_INCOMPLETE_FAIL_CLOSED",
        "authorized_for_release": False,
        "release_complete": False,
        "reason": sanitize_diagnostic_text(reason),
        "target_release_dir": sanitize_diagnostic_text(target),
        "remaining_paths": [sanitize_diagnostic_text(p) for p in remaining],
        "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    written_marker: Path | None = None
    try:
        write_strict_json(marker, payload, enforce_no_dashes=True, sanitize_dashes=True)
        written_marker = marker
    except OSError:
        written_marker = None

    return InvalidationResult(
        preserved_valid_root=False,
        ok=False,
        remaining_paths=tuple(remaining),
        revocation_marker=written_marker,
    )


class RunRecordManager:
    """Checked, append-only external run-record manager (closes Pa 30 R5-2, R5-3, R5-5).

    Guarantees:
    - Refuses a run-record path overlapping `bundle_root`.
    - Refuses unreadable, truncated, invalid-JSON, or mistyped prior records
      (NEVER swallows exceptions or erases history).
    - Refuses `run_id` reuse against BOTH `last_run_id` AND every entry in
      `prior_run_ids` (catches `A -> A` and `A -> B -> A`).
    - Routes EVERY status write (including early binding/pin refusals) through
      one dash-safe, checked writer that emits a `.status_loss_<run_id>.json`
      notice whenever persistence fails.
    """

    def __init__(
        self,
        record_path: str | Path,
        *,
        bundle_root: str | Path,
        run_id: str,
        fallback_notice_dir: str | Path | None = None,
    ) -> None:
        if paths_overlap(record_path, bundle_root):
            raise PathBoundaryError(
                f"Run record path must lie strictly outside bundle root: "
                f"{sanitize_diagnostic_text(record_path)}"
            )
        if not isinstance(run_id, str) or not RUN_ID_RE.fullmatch(run_id):
            raise RunRecordError(
                f"Invalid run_id {sanitize_diagnostic_text(run_id)!r}: must match {RUN_ID_RE.pattern}"
            )
        self.record_path = Path(normalize_windows_path_aliases(record_path))
        self.bundle_root = Path(normalize_windows_path_aliases(bundle_root))
        self.run_id = run_id
        self.fallback_notice_dir = (
            Path(normalize_windows_path_aliases(fallback_notice_dir))
            if fallback_notice_dir is not None
            else self.record_path.parent
        )
        self.prior_run_ids: list[str] = []
        self._verified = False

    def load_and_validate_prior(self) -> dict[str, Any] | None:
        """Strictly parse an existing run record; fail closed on ANY corruption or wrong type."""
        if not self.record_path.exists():
            return None
        try:
            data = read_strict_json(self.record_path)
        except (OSError, StrictJSONError, UnicodeDecodeError, RecursionError) as exc:
            raise RunRecordCorruptError(
                f"Prior run record is unreadable or corrupt: {sanitize_diagnostic_text(exc)}"
            ) from exc
        if not isinstance(data, dict):
            raise RunRecordCorruptError("Prior run record root must be a JSON object")
        last_id = data.get("last_run_id")
        priors = data.get("prior_run_ids")
        if not isinstance(last_id, str) or not last_id.strip():
            raise RunRecordCorruptError("Prior run record missing valid string 'last_run_id'")
        if not isinstance(priors, list) or not all(isinstance(x, str) and x.strip() for x in priors):
            raise RunRecordCorruptError("Prior run record 'prior_run_ids' must be a list of non-empty strings")
        return data

    def verify_freshness(self) -> list[str]:
        """Validate prior record integrity and reject A->A or A->B->A run_id reuse."""
        prior = self.load_and_validate_prior()
        if prior is None:
            self.prior_run_ids = []
            self._verified = True
            return []
        last_id = str(prior["last_run_id"])
        priors = [str(x) for x in prior["prior_run_ids"]]
        seen = set(priors) | {last_id}
        if self.run_id in seen:
            raise RunIdReuseError(
                f"Run ID {self.run_id!r} was already used in prior run history (append-only freshness violation)"
            )
        updated_priors = list(priors)
        if last_id not in updated_priors:
            updated_priors.append(last_id)
        self.prior_run_ids = updated_priors
        self._verified = True
        return list(self.prior_run_ids)

    def _emit_status_loss_notice(self, status: str, detail: str, err: Exception) -> Path | None:
        safe_id = re.sub(r"[^A-Za-z0-9._-]+", "_", self.run_id)
        fname = f".status_loss_{safe_id}.json"
        notice_payload = {
            "schema": "claudestronomy2.status_loss_notice.v2",
            "run_id": self.run_id,
            "lost_status": sanitize_diagnostic_text(status),
            "detail": sanitize_diagnostic_text(detail),
            "target_record_path": sanitize_diagnostic_text(self.record_path),
            "write_error": sanitize_diagnostic_text(f"{type(err).__name__}: {err}"),
            "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        for candidate_dir in (self.fallback_notice_dir, Path(tempfile.gettempdir())):
            notice_path = candidate_dir / fname
            try:
                write_strict_json(notice_path, notice_payload, enforce_no_dashes=True, sanitize_dashes=True)
                return notice_path
            except Exception:
                continue
        return None

    def write_status(
        self,
        status: str,
        *,
        detail: str = "",
        extra: dict[str, Any] | None = None,
        preserve_existing_history: bool = True,
        raise_on_loss: bool = True,
    ) -> tuple[bool, Path | None]:
        """Write checked, dash-safe run status; emit .status_loss_ notice on ANY write failure."""
        priors = list(self.prior_run_ids)
        if not self._verified and preserve_existing_history and self.record_path.exists():
            # Early refusal before verify_freshness: preserve history if readable without erasing
            try:
                existing = self.load_and_validate_prior()
                if existing:
                    priors = list(existing["prior_run_ids"])
                    prev_last = existing["last_run_id"]
                    if prev_last not in priors and prev_last != self.run_id:
                        priors.append(prev_last)
            except RunRecordCorruptError:
                pass

        payload: dict[str, Any] = {
            "schema": "claudestronomy2.run_record.v2",
            "last_run_id": self.run_id,
            "prior_run_ids": priors,
            "status": sanitize_diagnostic_text(status),
            "detail": sanitize_diagnostic_text(detail),
            "bundle_root": sanitize_diagnostic_text(self.bundle_root),
            "updated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        if extra:
            payload["extra"] = sanitize_external_value(extra)

        try:
            # Reject overwriting a read-only run record silently (respect caller read-only lock!)
            if self.record_path.exists():
                st = os.stat(self.record_path)
                if not (st.st_mode & stat.S_IWRITE):
                    raise PermissionError(f"Run record is read-only: {self.record_path}")
            write_strict_json(self.record_path, payload, enforce_no_dashes=True, sanitize_dashes=True)
            return True, None
        except (OSError, ValueError, TypeError) as exc:
            notice = self._emit_status_loss_notice(status, detail, exc)
            if raise_on_loss:
                raise StatusWriteError(
                    f"Failed to persist run status {status!r} to {sanitize_diagnostic_text(self.record_path)}: "
                    f"{sanitize_diagnostic_text(exc)}",
                    notice_path=notice,
                ) from exc
            return False, notice


@dataclasses.dataclass(frozen=True)
class StageCommitResult:
    committed: bool
    exit_code: int
    status: str
    release_dir: Path | None
    staging_dir: Path | None
    marker_path: Path | None
    detail: str


class AtomicReleaseStager:
    """Atomic `_staging` -> `release` publisher with pre-rename pin/inventory checks."""

    def __init__(
        self,
        bundle_root: str | Path,
        *,
        release_name: str = "release",
        staging_name: str = "_staging",
        obsolete_name: str = "_obsolete_release",
    ) -> None:
        self.bundle_root = Path(normalize_windows_path_aliases(bundle_root))
        self.release_dir = self.bundle_root / release_name
        self.staging_dir = self.bundle_root / staging_name
        self.obsolete_dir = self.bundle_root / obsolete_name
        self.tracker = OwnedDirectoryTracker()

    def begin_staging(self) -> Path:
        """Create fresh private `_staging` directory owned by this stager."""
        return self.tracker.create_owned_dir(self.staging_dir)

    def cleanup_staging(self) -> list[str]:
        """Remove owned `_staging` directory safely."""
        if not self.staging_dir.exists():
            return []
        return self.tracker.remove_owned_dir(self.staging_dir)

    def _enumerate_staged_files(self) -> dict[str, str]:
        """Return {posix_relpath: sha256} for all files inside `_staging`, rejecting links/pycache."""
        files: dict[str, str] = {}
        for dirpath, dirnames, filenames in os.walk(self.staging_dir, followlinks=False):
            for dname in dirnames:
                dpath = Path(dirpath) / dname
                if dname == "__pycache__":
                    raise HarnessError(f"Forbidden __pycache__ inside staging: {sanitize_diagnostic_text(dpath)}")
                if _win_is_reparse_point(str(dpath)):
                    raise HarnessError(f"Forbidden symlink/junction inside staging: {sanitize_diagnostic_text(dpath)}")
            for fname in filenames:
                fpath = Path(dirpath) / fname
                if _win_is_reparse_point(str(fpath)):
                    raise HarnessError(f"Forbidden symlink inside staging: {sanitize_diagnostic_text(fpath)}")
                rel = fpath.relative_to(self.staging_dir).as_posix()
                files[rel] = sha256_file(fpath)
        return files

    def finalize_diagnostic_stage_only(
        self,
        *,
        verdict_relpath: str = "VERDICT.json",
        extra_fields: dict[str, Any] | None = None,
        root_was_valid: bool = False,
        withdraw_prior_release: bool = False,
    ) -> StageCommitResult:
        """Finalize private `_staging` with explicit unauthorized verdict; NEVER publish `release/`."""
        if withdraw_prior_release and not root_was_valid and self.release_dir.exists():
            invalidate_outputs_fail_closed(
                self.release_dir,
                root_was_valid=False,
                reason="diagnostic_stage_only_withdrawal",
            )
        # Ensure no RELEASE_COMPLETE.json exists inside _staging
        marker_in_stage = self.staging_dir / "RELEASE_COMPLETE.json"
        if marker_in_stage.exists():
            clear_readonly_attr(marker_in_stage)
            marker_in_stage.unlink()

        verdict: dict[str, Any] = {
            "schema": "claudestronomy2.diagnostic_verdict.v2",
            "verdict_status": "DIAGNOSTIC_UNPINNED_NOT_AUTHORIZED",
            "authorized_for_release": False,
            "release_complete": False,
            "scale_v1_grade": "NON_AUTHORIZING_DIAGNOSTIC",
            "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        if extra_fields:
            verdict["diagnostic_context"] = sanitize_external_value(extra_fields)

        write_strict_json(
            self.staging_dir / verdict_relpath,
            verdict,
            enforce_no_dashes=True,
            sanitize_dashes=True,
        )
        return StageCommitResult(
            committed=False,
            exit_code=EXIT_PIN_OR_DIAGNOSTIC_UNAUTH,
            status="DIAGNOSTIC_STAGE_ONLY_NON_AUTHORIZING",
            release_dir=None,
            staging_dir=self.staging_dir,
            marker_path=None,
            detail="Private _staging written with authorized_for_release=false; zero renames onto release/.",
        )

    def commit_release(
        self,
        *,
        expected_relpaths: Iterable[str],
        actual_pins: dict[str, str],
        trusted_pins: dict[str, str],
        root_was_valid: bool,
        run_record: RunRecordManager | None = None,
        marker_extra: dict[str, Any] | None = None,
    ) -> StageCommitResult:
        """Verify inventory + external pins BEFORE atomic rename `_staging` -> `release`.

        Preserves `release/` completely if `root_was_valid=True` and ANY check fails.
        Rolls back `release/` if final `COMMITTED_AUTHORIZED` run-record write fails.
        """
        if not self.tracker.is_owned(self.staging_dir):
            return StageCommitResult(
                committed=False,
                exit_code=EXIT_ERROR,
                status="WITHHELD_UNOWNED_STAGING",
                release_dir=self.release_dir if (root_was_valid and self.release_dir.exists()) else None,
                staging_dir=None,
                marker_path=None,
                detail="Staging directory was not created by this stager.",
            )

        # 1. Pre-commit inventory check (catches injected/stray or missing files)
        try:
            staged_map = self._enumerate_staged_files()
        except HarnessError as exc:
            self.cleanup_staging()
            invalidate_outputs_fail_closed(self.release_dir, root_was_valid=root_was_valid, reason=str(exc))
            return StageCommitResult(
                committed=False,
                exit_code=EXIT_VERIFY_MISMATCH,
                status="WITHHELD_PRE_COMMIT_INVENTORY_FAILED",
                release_dir=self.release_dir if (root_was_valid and self.release_dir.exists()) else None,
                staging_dir=None,
                marker_path=None,
                detail=sanitize_diagnostic_text(exc),
            )

        expected_set = {Path(p).as_posix() for p in expected_relpaths}
        expected_set.discard("RELEASE_COMPLETE.json")
        actual_set = set(staged_map.keys())
        if actual_set != expected_set:
            extra_files = sorted(actual_set - expected_set)
            missing_files = sorted(expected_set - actual_set)
            self.cleanup_staging()
            invalidate_outputs_fail_closed(
                self.release_dir,
                root_was_valid=root_was_valid,
                reason="pre_commit_inventory_mismatch",
            )
            return StageCommitResult(
                committed=False,
                exit_code=EXIT_VERIFY_MISMATCH,
                status="WITHHELD_PRE_COMMIT_INVENTORY_FAILED",
                release_dir=self.release_dir if (root_was_valid and self.release_dir.exists()) else None,
                staging_dir=None,
                marker_path=None,
                detail=f"Inventory mismatch: extra={extra_files}, missing={missing_files}",
            )

        # 2. Pre-rename external-pin verification (mandatory non-empty pins)
        if not trusted_pins or not actual_pins:
            self.cleanup_staging()
            invalidate_outputs_fail_closed(
                self.release_dir,
                root_was_valid=root_was_valid,
                reason="missing_external_pins",
            )
            return StageCommitResult(
                committed=False,
                exit_code=EXIT_PIN_OR_DIAGNOSTIC_UNAUTH,
                status="WITHHELD_MISSING_EXTERNAL_PINS",
                release_dir=self.release_dir if (root_was_valid and self.release_dir.exists()) else None,
                staging_dir=None,
                marker_path=None,
                detail="External pins are required before promoting staging to release.",
            )

        pin_mismatches: list[str] = []
        for pin_name, expected_digest in sorted(trusted_pins.items()):
            try:
                norm_expected = validate_sha256_hex(expected_digest, label=pin_name)
            except CLIValidationError as exc:
                pin_mismatches.append(str(exc))
                continue
            actual_digest = actual_pins.get(pin_name)
            if not isinstance(actual_digest, str) or actual_digest.lower() != norm_expected:
                pin_mismatches.append(f"{pin_name}: expected={norm_expected[:16]} actual={str(actual_digest)[:16]}")

        missing_required = sorted(set(actual_pins.keys()) - set(trusted_pins.keys()))
        if missing_required:
            pin_mismatches.append(f"Unpinned required digests: {missing_required}")

        if pin_mismatches:
            self.cleanup_staging()
            invalidate_outputs_fail_closed(
                self.release_dir,
                root_was_valid=root_was_valid,
                reason="external_pin_mismatch",
            )
            return StageCommitResult(
                committed=False,
                exit_code=EXIT_PIN_OR_DIAGNOSTIC_UNAUTH,
                status="WITHHELD_UNTRUSTED_MANIFEST_DIGEST",
                release_dir=self.release_dir if (root_was_valid and self.release_dir.exists()) else None,
                staging_dir=None,
                marker_path=None,
                detail="; ".join(pin_mismatches),
            )

        # 3. Write RELEASE_COMPLETE.json inside _staging BEFORE atomic rename
        inventory_root_sha256 = sha256_bytes(
            json.dumps(sorted(staged_map.items()), separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        )
        marker_payload: dict[str, Any] = {
            "schema": "claudestronomy2.release_complete.v2",
            "authorized_for_release": True,
            "release_complete": True,
            "file_count": len(staged_map),
            "inventory_root_sha256": inventory_root_sha256,
            "bound_pins": {k: v.lower() for k, v in sorted(actual_pins.items())},
            "committed_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        if marker_extra:
            marker_payload["metadata"] = sanitize_external_value(marker_extra)
        write_strict_json(
            self.staging_dir / "RELEASE_COMPLETE.json",
            marker_payload,
            enforce_no_dashes=True,
            sanitize_dashes=False,
        )

        # 4. Atomic swap: release -> _obsolete_release (if present), _staging -> release
        moved_prior = False
        try:
            if self.obsolete_dir.exists():
                _force_remove_tree(self.obsolete_dir)
            if self.release_dir.exists():
                os.replace(str(self.release_dir), str(self.obsolete_dir))
                moved_prior = True
            os.replace(str(self.staging_dir), str(self.release_dir))
        except OSError as exc:
            if moved_prior and self.obsolete_dir.exists() and not self.release_dir.exists():
                try:
                    os.replace(str(self.obsolete_dir), str(self.release_dir))
                except OSError:
                    pass
            self.cleanup_staging()
            return StageCommitResult(
                committed=False,
                exit_code=EXIT_INVALIDATION_FAILED,
                status="WITHHELD_ATOMIC_SWAP_FAILED",
                release_dir=self.release_dir if (root_was_valid and self.release_dir.exists()) else None,
                staging_dir=None,
                marker_path=None,
                detail=f"Atomic rename failed: {sanitize_diagnostic_text(exc)}",
            )

        # 5. Persist final COMMITTED_AUTHORIZED run record; roll back release if record write fails!
        if run_record is not None:
            try:
                run_record.write_status(
                    "COMMITTED_AUTHORIZED",
                    detail=f"Committed {len(staged_map)} files; inventory_root={inventory_root_sha256[:16]}",
                    extra={"inventory_root_sha256": inventory_root_sha256},
                    raise_on_loss=True,
                )
            except StatusWriteError as exc:
                # Roll back release immediately so consumer never sees unrecorded commit!
                _force_remove_tree(self.release_dir)
                if moved_prior and root_was_valid and self.obsolete_dir.exists():
                    try:
                        os.replace(str(self.obsolete_dir), str(self.release_dir))
                    except OSError:
                        pass
                return StageCommitResult(
                    committed=False,
                    exit_code=EXIT_ERROR,
                    status="WITHHELD_FINAL_STATUS_WRITE_FAILED",
                    release_dir=self.release_dir if (root_was_valid and self.release_dir.exists()) else None,
                    staging_dir=None,
                    marker_path=None,
                    detail=f"Rolled back commit after run-record write failure: {sanitize_diagnostic_text(exc)}",
                )

        # 6. Clean up obsolete backup after successful commit
        if moved_prior and self.obsolete_dir.exists():
            _force_remove_tree(self.obsolete_dir)

        return StageCommitResult(
            committed=True,
            exit_code=EXIT_OK,
            status="COMMITTED_AUTHORIZED",
            release_dir=self.release_dir,
            staging_dir=None,
            marker_path=self.release_dir / "RELEASE_COMPLETE.json",
            detail=f"Committed {len(staged_map)} staged files + RELEASE_COMPLETE.json.",
        )


# ---------------------------------------------------------------------------
# Strict Gate V0 Receipt Schema Validator & Target Alias Normalizer
# ---------------------------------------------------------------------------


def normalize_alias(text: str) -> str:
    """Normalize Unicode, case, hyphens, underscores, slashes, and whitespace."""
    nfkc = unicodedata.normalize("NFKC", str(text)).casefold()
    nfkc = nfkc.replace("\u2013", " ").replace("\u2014", " ")
    collapsed = re.sub(r"[^a-z0-9]+", " ", nfkc).strip()
    return collapsed


def compact_alias(text: str) -> str:
    """Strip all non-alphanumerics (`Pa-30` -> `pa30`, `RXC J0032` -> `rxcj0032`)."""
    nfkc = unicodedata.normalize("NFKC", str(text)).casefold()
    return re.sub(r"[^a-z0-9]+", "", nfkc)


def expand_alias_variants(aliases: Iterable[str]) -> set[str]:
    """Expand target aliases across hyphen/space/spelling variants (fixes Pa 30 R5-4)."""
    expanded: set[str] = set()
    for raw in aliases:
        norm = normalize_alias(raw)
        if not norm:
            continue
        expanded.add(norm)
        # Expand astronomical shorthand equivalents
        m_sn = re.fullmatch(r"sn\s+(\d{3,4}[a-z]{0,4})", norm)
        if m_sn:
            code = m_sn.group(1)
            expanded.add(f"supernova {code}")
            expanded.add(f"sn{code}")
        m_sup = re.fullmatch(r"supernova\s+(\d{3,4}[a-z]{0,4})", norm)
        if m_sup:
            code = m_sup.group(1)
            expanded.add(f"sn {code}")
            expanded.add(f"sn{code}")
        m_ad1 = re.fullmatch(r"ad\s+(\d{3,4})", norm)
        if m_ad1:
            yr = m_ad1.group(1)
            expanded.add(f"{yr} ad")
        m_ad2 = re.fullmatch(r"(\d{3,4})\s+ad", norm)
        if m_ad2:
            yr = m_ad2.group(1)
            expanded.add(f"ad {yr}")
        # Compact catalog forms (e.g. Pa 30 <-> Pa30, RXC J0032 <-> RXCJ0032)
        comp = compact_alias(norm)
        if len(comp) >= 4:
            expanded.add(comp)
    return expanded


def text_matches_any_alias(text: str, aliases: Iterable[str]) -> list[str]:
    """Return sorted matched aliases against normalized & compact word-boundary text."""
    norm_text = f" {normalize_alias(text)} "
    comp_text = compact_alias(text)
    variants = expand_alias_variants(aliases)
    matched: set[str] = set()
    for var in variants:
        if " " in var:
            if f" {var} " in norm_text:
                matched.add(var)
        else:
            # Word-boundary token match OR compact match for alphanumeric catalog IDs (>= 4 chars)
            if f" {var} " in norm_text:
                matched.add(var)
            elif len(var) >= 4 and any(ch.isalpha() for ch in var) and any(ch.isdigit() for ch in var):
                if var in comp_text:
                    matched.add(var)
    return sorted(matched)


def _parse_utc_timestamp(raw: Any) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    s = raw.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return None
    return dt.astimezone(timezone.utc)


def validate_gate_v0_receipt(
    receipt: dict[str, Any],
    *,
    target_aliases: Sequence[str] | None = None,
    required_context_terms: Sequence[str] | None = None,
    now_utc: datetime | None = None,
    max_future_skew_seconds: int = 300,
    require_positive_control: bool = False,
) -> list[str]:
    """Validate one Gate V0 priority receipt strictly; returns list of violations (empty = PASS)."""
    errors: list[str] = []
    if not isinstance(receipt, dict):
        return ["Receipt must be a JSON object"]

    src = receipt.get("source")
    if not isinstance(src, str) or not src.strip():
        errors.append("Missing or empty 'source'")
        src_str = ""
    else:
        src_str = src.strip()

    query = receipt.get("query")
    if not isinstance(query, str) or not query.strip():
        errors.append(f"[{src_str}] Missing or empty 'query'")

    # 1. Timestamp validation (must be timezone-aware UTC and NOT in the future)
    ref_now = now_utc or datetime.now(timezone.utc)
    checked_dt = _parse_utc_timestamp(receipt.get("checked_utc"))
    if checked_dt is None:
        errors.append(f"[{src_str}] Invalid or missing timezone-aware ISO-8601 'checked_utc'")
    else:
        skew = (checked_dt - ref_now).total_seconds()
        if skew > max_future_skew_seconds:
            errors.append(
                f"[{src_str}] 'checked_utc' is in the future by {skew:.1f}s (max skew {max_future_skew_seconds}s)"
            )

    # 2. Live API mandate (reject static HTML pages like DJA static HTML!)
    method = receipt.get("access_method")
    if not isinstance(method, str) or not method.strip():
        errors.append(f"[{src_str}] Missing 'access_method'")
        norm_method = ""
    else:
        norm_method = method.strip().lower()
        if norm_method in DISALLOWED_ACCESS_METHODS:
            errors.append(
                f"[{src_str}] Disallowed access_method {norm_method!r}; live API/TAP/git_api is mandatory"
            )
        elif norm_method not in ALLOWED_ACCESS_METHODS:
            errors.append(
                f"[{src_str}] Unrecognized access_method {norm_method!r}; allowed={sorted(ALLOWED_ACCESS_METHODS)}"
            )

    # 3. Canonical SkyDex repository check (reject deprecated macrogrants/skydex & WoshuaJolk/skydex)
    blob_for_repo = " ".join(
        str(receipt.get(k) or "") for k in ("source", "repo", "url", "endpoint", "query", "note")
    ).lower()
    for deprecated in DEPRECATED_SKYDEX_REPOS:
        if deprecated in blob_for_repo:
            errors.append(
                f"[{src_str}] Deprecated SkyDex repository {deprecated!r} rejected; "
                f"must query canonical {CANONICAL_SKYDEX_REPO!r}"
            )
    if "skydex" in src_str.lower():
        repo_val = str(receipt.get("repo") or "").strip().lower()
        url_val = str(receipt.get("url") or receipt.get("endpoint") or "").strip().lower()
        if repo_val and repo_val != CANONICAL_SKYDEX_REPO:
            errors.append(
                f"[{src_str}] SkyDex repo must be {CANONICAL_SKYDEX_REPO!r}, got {repo_val!r}"
            )
        if not repo_val and "skydex.org/llms.txt" not in url_val and CANONICAL_SKYDEX_REPO not in url_val:
            errors.append(
                f"[{src_str}] SkyDex receipt must bind to {CANONICAL_SKYDEX_REPO!r} or skydex.org/llms.txt"
            )

    # 4. HTTP 429/500/403/404/timeout MUST NEVER be scored as 0 hits!
    http_status = receipt.get("http_status")
    status_label = str(receipt.get("status") or "").strip().upper()
    hits = receipt.get("hits")
    cleared = receipt.get("cleared")
    service_state = str(receipt.get("service_state") or "").strip().lower()

    http_ok = isinstance(http_status, int) and not isinstance(http_status, bool) and (200 <= http_status < 300)
    state_bad = service_state in ("down", "rate_limited", "refused", "error", "unknown", "timeout")

    if not http_ok or state_bad:
        if hits is not None:
            errors.append(
                f"[{src_str}] Non-2xx/unhealthy response (http_status={http_status!r}, "
                f"service_state={service_state!r}) MUST set hits=null, got hits={hits!r}"
            )
        if status_label not in UNRESOLVED_RECEIPT_STATUSES:
            errors.append(
                f"[{src_str}] Non-2xx/unhealthy response MUST have status in "
                f"{sorted(UNRESOLVED_RECEIPT_STATUSES)}, got {status_label!r}"
            )
        if cleared is True:
            errors.append(
                f"[{src_str}] Non-2xx/unhealthy response MUST NOT set cleared=true"
            )
    else:
        if not isinstance(hits, int) or isinstance(hits, bool) or hits < 0:
            errors.append(f"[{src_str}] Healthy HTTP {http_status} receipt must have non-negative int 'hits'")
        if status_label not in CLEAR_RECEIPT_STATUSES:
            errors.append(
                f"[{src_str}] Healthy HTTP {http_status} receipt has invalid status {status_label!r}"
            )

    # 5. Consistency between hits, records, note, and recomputed target-alias collisions
    records = receipt.get("records")
    if records is not None and not isinstance(records, list):
        errors.append(f"[{src_str}] 'records' must be a list when present")
        records = None

    if http_ok and isinstance(hits, int) and hits == 0:
        if records:
            errors.append(f"[{src_str}] Contradiction: hits=0 but 'records' contains {len(records)} item(s)")
        note_str = str(receipt.get("note") or "")
        # Catch contradictory note claiming e.g. "grade 3" or explicit redshift detection while claiming 0 hits
        if re.search(r"\bgrade\s*[1-9]\b", note_str, re.I) or re.search(
            r"\b(?:confirmed|detected|found)\s+z\s*=\s*\d", note_str, re.I
        ):
            errors.append(
                f"[{src_str}] Contradictory note suggests a real graded/redshift hit while hits=0: "
                f"{sanitize_diagnostic_text(note_str[:120])!r}"
            )

    # Recompute alias collisions on bundled records (R5-4)
    if target_aliases and records:
        ctx_norm = [normalize_alias(t) for t in (required_context_terms or []) if normalize_alias(t)]
        for idx, rec in enumerate(records):
            if isinstance(rec, dict):
                rec_text = " ".join(
                    str(rec.get(k) or "") for k in ("title", "name", "path", "id", "summary", "body")
                )
                claimed_collision = bool(rec.get("collision") or rec.get("overlap") or rec.get("matched"))
            else:
                rec_text = str(rec)
                claimed_collision = False
            matched_aliases = text_matches_any_alias(rec_text, target_aliases)
            if matched_aliases:
                norm_rec = f" {normalize_alias(rec_text)} "
                ctx_hit = (not ctx_norm) or all(f" {ct} " in norm_rec for ct in ctx_norm)
                if ctx_hit and not claimed_collision:
                    errors.append(
                        f"[{src_str}] Unflagged alias collision in records[{idx}] "
                        f"(matched={matched_aliases}, text={sanitize_diagnostic_text(rec_text[:100])!r})"
                    )

    # 6. Positive-control validation
    if require_positive_control or ("positive_control_passed" in receipt):
        if receipt.get("positive_control_passed") is not True:
            errors.append(f"[{src_str}] positive_control_passed must be true")

    return errors


def validate_gate_v0_bundle(
    receipts: Sequence[dict[str, Any]],
    *,
    required_sources: Iterable[str] | None = None,
    target_aliases: Sequence[str] | None = None,
    required_context_terms: Sequence[str] | None = None,
    now_utc: datetime | None = None,
    require_positive_control: bool = False,
) -> tuple[bool, list[str]]:
    """Validate an entire Gate V0 receipt list; returns (ok, errors)."""
    errors: list[str] = []
    if not isinstance(receipts, (list, tuple)) or not receipts:
        return False, ["Gate V0 receipt bundle must be a non-empty list"]

    present_sources: set[str] = set()
    for idx, rec in enumerate(receipts):
        rec_errs = validate_gate_v0_receipt(
            rec,
            target_aliases=target_aliases,
            required_context_terms=required_context_terms,
            now_utc=now_utc,
            require_positive_control=require_positive_control,
        )
        for err in rec_errs:
            errors.append(f"receipt[{idx}]: {err}")
        if isinstance(rec, dict) and isinstance(rec.get("source"), str):
            present_sources.add(normalize_alias(rec["source"]))

    if required_sources:
        for req in required_sources:
            if normalize_alias(req) not in present_sources:
                errors.append(f"Missing required Gate V0 source receipt: {req!r}")

    return len(errors) == 0, errors


# ---------------------------------------------------------------------------
# Exact Recomputed-vs-Rendered Consistency & Bundle Hygiene Helpers
# ---------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str | Path, *, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _diff_json_structures(
    actual: Any,
    expected: Any,
    *,
    path: str = "$",
    ignore_keys: set[str] | None = None,
    errors: list[str] | None = None,
) -> list[str]:
    errs = errors if errors is not None else []
    ign = ignore_keys or set()
    if type(actual) is not type(expected):
        # Reject bool vs int confusion (True == 1 in Python!)
        if isinstance(actual, (int, float)) and isinstance(expected, (int, float)) and not isinstance(actual, bool) and not isinstance(expected, bool):
            if actual != expected:
                errs.append(f"{path}: numeric mismatch actual={actual!r} expected={expected!r}")
            return errs
        errs.append(f"{path}: type mismatch actual={type(actual).__name__} expected={type(expected).__name__}")
        return errs

    if isinstance(actual, dict):
        a_keys = {k for k in actual if k not in ign}
        e_keys = {k for k in expected if k not in ign}
        if a_keys != e_keys:
            extra = sorted(a_keys - e_keys)
            missing = sorted(e_keys - a_keys)
            errs.append(f"{path}: key mismatch extra={extra} missing={missing}")
            return errs
        for k in sorted(a_keys):
            _diff_json_structures(actual[k], expected[k], path=f"{path}.{k}", ignore_keys=ign, errors=errs)
        return errs

    if isinstance(actual, list):
        if len(actual) != len(expected):
            errs.append(f"{path}: length mismatch actual={len(actual)} expected={len(expected)}")
            return errs
        for idx, (av, ev) in enumerate(zip(actual, expected)):
            _diff_json_structures(av, ev, path=f"{path}[{idx}]", ignore_keys=ign, errors=errs)
        return errs

    if actual != expected:
        errs.append(f"{path}: value mismatch actual={actual!r} expected={expected!r}")
    return errs


def verify_verdict_consistency(
    disk_path: str | Path,
    recomputed_verdict: dict[str, Any],
    *,
    ignore_keys: Iterable[str] | None = None,
) -> list[str]:
    """Compare on-disk VERDICT.json strictly against recomputed dict (catches A370 X1!)."""
    p = Path(disk_path)
    if not p.is_file():
        return [f"Missing verdict JSON: {sanitize_diagnostic_text(p)}"]
    try:
        disk_obj = read_strict_json(p)
    except (OSError, StrictJSONError, UnicodeDecodeError) as exc:
        return [f"Failed to parse verdict JSON {p.name}: {sanitize_diagnostic_text(exc)}"]
    return _diff_json_structures(disk_obj, recomputed_verdict, ignore_keys=set(ignore_keys or ()))


def verify_report_consistency(
    disk_path: str | Path,
    recomputed_text: str,
    *,
    normalize_newlines: bool = False,
) -> list[str]:
    """Compare on-disk REPORT.md / README.md against recomputed text (catches A370 X2 & PastDex 3c!)."""
    p = Path(disk_path)
    if not p.is_file():
        return [f"Missing report file: {sanitize_diagnostic_text(p)}"]
    raw_bytes = p.read_bytes()
    expected_bytes = recomputed_text.encode("utf-8")
    if normalize_newlines:
        a = raw_bytes.decode("utf-8").replace("\r\n", "\n")
        e = recomputed_text.replace("\r\n", "\n")
        if a != e:
            return [f"{p.name}: rendered text differs from recomputed output (len {len(a)} vs {len(e)})"]
        return []
    if raw_bytes != expected_bytes:
        return [
            f"{p.name}: exact bytes differ from recomputed output "
            f"(sha256 {sha256_bytes(raw_bytes)[:16]} vs {sha256_bytes(expected_bytes)[:16]})"
        ]
    return []


def verify_csv_consistency(
    disk_path: str | Path,
    expected_rows: Sequence[Sequence[Any]],
    *,
    expected_headers: Sequence[str] | None = None,
    float_columns: Iterable[int | str] | None = None,
    rtol: float = 0.0,
    atol: float = 0.0,
    reject_nonfinite: bool = True,
    exact_newlines: bool = False,
) -> list[str]:
    """Strictly verify a CSV file against recomputed rows (catches SN 2026obc 3.3 & PastDex Item 5!)."""
    p = Path(disk_path)
    if not p.is_file():
        return [f"Missing CSV file: {sanitize_diagnostic_text(p)}"]

    raw_bytes = p.read_bytes()
    if exact_newlines and b"\r\n" in raw_bytes:
        return [f"{p.name}: CRLF line endings rejected under exact_newlines=True"]

    text = raw_bytes.decode("utf-8")
    parsed = list(csv.reader(io.StringIO(text, newline="")))
    if not parsed:
        return [f"{p.name}: empty CSV file"]

    errors: list[str] = []
    if expected_headers is not None:
        disk_headers = parsed[0]
        exp_headers = [str(h) for h in expected_headers]
        if disk_headers != exp_headers:
            return [f"{p.name}: header mismatch actual={disk_headers} expected={exp_headers}"]
        data_rows = parsed[1:]
        header_to_idx = {h: idx for idx, h in enumerate(exp_headers)}
    else:
        data_rows = parsed
        header_to_idx = {}

    float_idx: set[int] = set()
    for col in float_columns or ():
        if isinstance(col, int):
            float_idx.add(col)
        elif col in header_to_idx:
            float_idx.add(header_to_idx[col])

    if len(data_rows) != len(expected_rows):
        return [f"{p.name}: row count mismatch actual={len(data_rows)} expected={len(expected_rows)}"]

    for r_i, (d_row, e_row) in enumerate(zip(data_rows, expected_rows)):
        if len(d_row) != len(e_row):
            errors.append(f"{p.name} row {r_i}: column count mismatch actual={len(d_row)} expected={len(e_row)}")
            continue
        for c_i, (d_cell, e_cell) in enumerate(zip(d_row, e_row)):
            if c_i in float_idx:
                raw_token = d_cell.strip()
                if not raw_token:
                    errors.append(f"{p.name} row {r_i} col {c_i}: empty numeric cell")
                    continue
                try:
                    d_val = float(raw_token)
                    e_val = float(e_cell)
                except ValueError:
                    errors.append(f"{p.name} row {r_i} col {c_i}: non-numeric token {d_cell!r}")
                    continue
                if reject_nonfinite and (not math.isfinite(d_val) or not math.isfinite(e_val)):
                    errors.append(f"{p.name} row {r_i} col {c_i}: non-finite value rejected ({d_cell!r})")
                    continue
                if rtol == 0.0 and atol == 0.0:
                    if d_val != e_val:
                        errors.append(f"{p.name} row {r_i} col {c_i}: numeric drift {d_val!r} != {e_val!r}")
                else:
                    if not math.isclose(d_val, e_val, rel_tol=rtol, abs_tol=atol):
                        errors.append(
                            f"{p.name} row {r_i} col {c_i}: numeric drift {d_val!r} != {e_val!r} "
                            f"(rtol={rtol}, atol={atol})"
                        )
            else:
                if d_cell != str(e_cell):
                    errors.append(f"{p.name} row {r_i} col {c_i}: cell mismatch {d_cell!r} != {str(e_cell)!r}")
    return errors


def verify_png_consistency(
    disk_dir: str | Path,
    expected_png_hashes: dict[str, str],
) -> list[str]:
    """Verify every expected PNG exists, has valid PNG magic bytes, and matches exact SHA-256."""
    base = Path(disk_dir)
    errors: list[str] = []
    for rel, expected_sha in sorted(expected_png_hashes.items()):
        p = base / rel
        if not p.is_file():
            errors.append(f"Missing PNG: {rel}")
            continue
        head = p.read_bytes()[:8]
        if head != PNG_SIGNATURE:
            errors.append(f"{rel}: invalid PNG signature (possible junk-bytes replacement)")
            continue
        actual_sha = sha256_file(p)
        if actual_sha.lower() != expected_sha.lower():
            errors.append(f"{rel}: PNG SHA-256 mismatch actual={actual_sha[:16]} expected={expected_sha[:16]}")
    return errors


def verify_manifest_consistency(
    root_dir: str | Path,
    manifest_path: str | Path,
    *,
    exclude_relpaths: Iterable[str] | None = None,
    strict_no_extra_files: bool = True,
) -> list[str]:
    """Strictly verify manifest entries (`bytes` + `sha256`), declared totals, and zero stray files."""
    root = Path(normalize_windows_path_aliases(root_dir))
    mpath = Path(normalize_windows_path_aliases(manifest_path))
    if not mpath.is_file():
        return [f"Missing manifest: {sanitize_diagnostic_text(mpath)}"]
    try:
        manifest = read_strict_json(mpath)
    except (OSError, StrictJSONError, UnicodeDecodeError) as exc:
        return [f"Corrupt manifest JSON: {sanitize_diagnostic_text(exc)}"]
    if not isinstance(manifest, dict):
        return ["Manifest root must be a JSON object"]

    files_section = manifest.get("files")
    if isinstance(files_section, dict):
        entries = list(files_section.items())
    elif isinstance(files_section, list):
        entries = []
        for idx, item in enumerate(files_section):
            if not isinstance(item, dict) or not isinstance(item.get("path"), str):
                return [f"Manifest files[{idx}] missing string 'path'"]
            entries.append((item["path"], item))
    else:
        return ["Manifest must contain 'files' mapping or list"]

    errors: list[str] = []
    listed_relpaths: set[str] = set()
    sum_bytes = 0

    for rel_raw, meta in entries:
        rel = Path(rel_raw).as_posix()
        if rel in listed_relpaths:
            errors.append(f"Duplicate manifest entry: {rel}")
            continue
        listed_relpaths.add(rel)
        if not isinstance(meta, dict):
            errors.append(f"{rel}: manifest entry must be an object")
            continue
        if "bytes" not in meta or not isinstance(meta["bytes"], int) or isinstance(meta["bytes"], bool) or meta["bytes"] < 0:
            errors.append(f"{rel}: missing or invalid integer 'bytes' field in manifest")
            continue
        sha_raw = meta.get("sha256")
        if not isinstance(sha_raw, str) or not SHA256_RE.fullmatch(sha_raw):
            errors.append(f"{rel}: missing or invalid 64-hex 'sha256' field in manifest")
            continue
        fpath = root / rel
        if not fpath.is_file() or _win_is_reparse_point(str(fpath)):
            errors.append(f"{rel}: missing file or forbidden symlink on disk")
            continue
        actual_size = fpath.stat().st_size
        if actual_size != meta["bytes"]:
            errors.append(f"{rel}: byte size mismatch actual={actual_size} manifest={meta['bytes']}")
        actual_sha = sha256_file(fpath)
        if actual_sha.lower() != sha_raw.lower():
            errors.append(f"{rel}: SHA-256 mismatch actual={actual_sha[:16]} manifest={sha_raw[:16]}")
        sum_bytes += actual_size

    if "total_files" in manifest and manifest["total_files"] != len(listed_relpaths):
        errors.append(
            f"Declared total_files={manifest['total_files']} != actual listed={len(listed_relpaths)}"
        )
    if "total_bytes" in manifest and manifest["total_bytes"] != sum_bytes:
        errors.append(f"Declared total_bytes={manifest['total_bytes']} != actual sum={sum_bytes}")

    if strict_no_extra_files:
        excluded = {Path(p).as_posix() for p in (exclude_relpaths or ())}
        try:
            excluded.add(mpath.relative_to(root).as_posix())
        except ValueError:
            pass
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
            for dname in dirnames:
                dpath = Path(dirpath) / dname
                if dname == "__pycache__":
                    errors.append(f"Forbidden __pycache__ directory: {dpath.relative_to(root).as_posix()}")
                if _win_is_reparse_point(str(dpath)):
                    errors.append(f"Forbidden symlink/junction directory: {dpath.relative_to(root).as_posix()}")
            for fname in filenames:
                fpath = Path(dirpath) / fname
                rel = fpath.relative_to(root).as_posix()
                if rel not in listed_relpaths and rel not in excluded:
                    errors.append(f"Unlisted stray file in bundle tree: {rel}")

    return errors


def verify_release_complete_marker(
    release_dir: str | Path,
    *,
    trusted_pins: dict[str, str],
    expected_grade: str | None = None,
    expected_relpaths: Iterable[str] | None = None,
) -> list[str]:
    """Strictly verify RELEASE_COMPLETE.json against bound pins, file inventory, and grade.

    Closes Opus R1 C17: rejects any tampering of `bound_pins`,
    `inventory_root_sha256`, `file_count`, `authorized_for_release`,
    `release_complete`, or `grade`/`metadata.grade`, as well as any unlisted
    or missing file inside `release_dir`.
    """
    rdir = Path(normalize_windows_path_aliases(release_dir))
    marker_path = rdir / "RELEASE_COMPLETE.json"
    if not marker_path.is_file() or _win_is_reparse_point(str(marker_path)):
        return [f"Missing or invalid RELEASE_COMPLETE.json: {sanitize_diagnostic_text(marker_path)}"]

    try:
        marker = read_strict_json(marker_path)
    except (OSError, StrictJSONError, UnicodeDecodeError, RecursionError) as exc:
        return [f"Corrupt RELEASE_COMPLETE.json: {sanitize_diagnostic_text(exc)}"]
    if not isinstance(marker, dict):
        return ["RELEASE_COMPLETE.json root must be a JSON object"]

    errors: list[str] = []
    if marker.get("authorized_for_release") is not True:
        errors.append(f"RELEASE_COMPLETE.json authorized_for_release={marker.get('authorized_for_release')!r} != True")
    if marker.get("release_complete") is not True:
        errors.append(f"RELEASE_COMPLETE.json release_complete={marker.get('release_complete')!r} != True")

    # Enumerate actual release files (excluding RELEASE_COMPLETE.json itself)
    actual_map: dict[str, str] = {}
    for dirpath, dirnames, filenames in os.walk(rdir, followlinks=False):
        for dname in dirnames:
            dpath = Path(dirpath) / dname
            if dname == "__pycache__":
                errors.append(f"Forbidden __pycache__ inside release: {dpath.relative_to(rdir).as_posix()}")
            if _win_is_reparse_point(str(dpath)):
                errors.append(f"Forbidden symlink/junction inside release: {dpath.relative_to(rdir).as_posix()}")
        for fname in filenames:
            fpath = Path(dirpath) / fname
            if _win_is_reparse_point(str(fpath)):
                errors.append(f"Forbidden symlink inside release: {fpath.relative_to(rdir).as_posix()}")
                continue
            rel = fpath.relative_to(rdir).as_posix()
            if rel == "RELEASE_COMPLETE.json":
                continue
            actual_map[rel] = sha256_file(fpath)

    if expected_relpaths is not None:
        exp_set = {Path(p).as_posix() for p in expected_relpaths}
        exp_set.discard("RELEASE_COMPLETE.json")
        act_set = set(actual_map.keys())
        if act_set != exp_set:
            errors.append(
                f"Release file set mismatch: extra={sorted(act_set - exp_set)} missing={sorted(exp_set - act_set)}"
            )

    if marker.get("file_count") != len(actual_map):
        errors.append(f"RELEASE_COMPLETE.json file_count={marker.get('file_count')!r} != actual={len(actual_map)}")

    recomputed_inv = sha256_bytes(
        json.dumps(sorted(actual_map.items()), separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    )
    recorded_inv = marker.get("inventory_root_sha256")
    if not isinstance(recorded_inv, str) or recorded_inv.lower() != recomputed_inv.lower():
        errors.append(
            f"RELEASE_COMPLETE.json inventory_root_sha256 mismatch: "
            f"recorded={str(recorded_inv)[:16]} actual={recomputed_inv[:16]}"
        )

    bound_pins = marker.get("bound_pins")
    if not isinstance(bound_pins, dict) or not trusted_pins:
        errors.append("RELEASE_COMPLETE.json missing valid 'bound_pins' object or empty trusted_pins")
    else:
        norm_trusted: dict[str, str] = {}
        for k, v in trusted_pins.items():
            try:
                norm_trusted[str(k)] = validate_sha256_hex(v, label=f"trusted_pins.{k}")
            except CLIValidationError as exc:
                errors.append(str(exc))
        if set(bound_pins.keys()) != set(norm_trusted.keys()):
            errors.append(
                f"RELEASE_COMPLETE.json bound_pins key mismatch: "
                f"recorded={sorted(bound_pins.keys())} expected={sorted(norm_trusted.keys())}"
            )
        for k, exp_sha in sorted(norm_trusted.items()):
            rec_sha = bound_pins.get(k)
            if not isinstance(rec_sha, str) or rec_sha.lower() != exp_sha.lower():
                errors.append(
                    f"RELEASE_COMPLETE.json bound_pins[{k!r}] mismatch: "
                    f"recorded={str(rec_sha)[:16]} expected={exp_sha[:16]}"
                )

    if expected_grade is not None:
        meta = marker.get("metadata") if isinstance(marker.get("metadata"), dict) else {}
        found_grades: list[tuple[str, Any]] = []
        for container_name, container in (("top", marker), ("metadata", meta)):
            for key in ("grade", "scale_v1_grade", "assigned_grade"):
                if key in container:
                    found_grades.append((f"{container_name}.{key}", container[key]))
        if not found_grades:
            errors.append("RELEASE_COMPLETE.json missing required grade field when expected_grade is enforced")
        else:
            for field_name, val in found_grades:
                if val != expected_grade:
                    errors.append(
                        f"RELEASE_COMPLETE.json {field_name}={val!r} != expected_grade={expected_grade!r}"
                    )

    return errors


def check_zero_ast_asserts(py_paths: Iterable[str | Path]) -> list[str]:
    """Verify 0 AST `assert` statements across all given Python files."""
    errors: list[str] = []
    for item in py_paths:
        p = Path(item)
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        except (OSError, SyntaxError, UnicodeDecodeError) as exc:
            errors.append(f"{p.name}: failed AST parse ({sanitize_diagnostic_text(exc)})")
            continue
        lines = [node.lineno for node in ast.walk(tree) if isinstance(node, ast.Assert)]
        if lines:
            errors.append(f"{p.name}: found {len(lines)} AST assert statement(s) at lines {lines}")
    return errors


def check_bundle_hygiene(
    root_dir: str | Path,
    *,
    allow_dashes_in_relpaths: Iterable[str] | None = None,
) -> list[str]:
    """Run full R6 hygiene audit: 0 asserts, 0 U+2013/U+2014, 0 __pycache__, 0 links, strict JSON."""
    root = Path(normalize_windows_path_aliases(root_dir))
    allowed_dash = {Path(p).as_posix() for p in (allow_dashes_in_relpaths or ())}
    errors: list[str] = []
    py_files: list[Path] = []

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for dname in dirnames:
            dpath = Path(dirpath) / dname
            if dname == "__pycache__":
                errors.append(f"Forbidden __pycache__: {dpath.relative_to(root).as_posix()}")
            if _win_is_reparse_point(str(dpath)):
                errors.append(f"Forbidden symlink/junction: {dpath.relative_to(root).as_posix()}")
        for fname in filenames:
            fpath = Path(dirpath) / fname
            rel = fpath.relative_to(root).as_posix()
            if _win_is_reparse_point(str(fpath)):
                errors.append(f"Forbidden symlink file: {rel}")
                continue
            ext = fpath.suffix.lower()
            if ext == ".py":
                py_files.append(fpath)
            if ext == ".json":
                try:
                    read_strict_json(fpath)
                except (OSError, StrictJSONError, UnicodeDecodeError) as exc:
                    errors.append(f"{rel}: strict JSON failed ({sanitize_diagnostic_text(exc)})")
            if ext in DEFAULT_TEXT_EXTENSIONS and rel not in allowed_dash:
                try:
                    txt = fpath.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError) as exc:
                    errors.append(f"{rel}: UTF-8 read failed ({sanitize_diagnostic_text(exc)})")
                    continue
                hits = find_banned_dashes(txt)
                if hits:
                    errors.append(f"{rel}: found {len(hits)} banned U+2013/U+2014 dash(es)")

    errors.extend(check_zero_ast_asserts(py_files))
    return errors
