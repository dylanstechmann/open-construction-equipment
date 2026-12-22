# SPDX-License-Identifier: Apache-2.0
"""Shared confined-file, atomic-write, HTML escaping, and link helpers for ACMS-01 studios."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
import html
import json
import os
from pathlib import Path
import posixpath
import stat
import sys
import tempfile


def _describe_mode(mode: int) -> str:
    if stat.S_ISLNK(mode):
        return "symlink"
    if stat.S_ISDIR(mode):
        return "directory"
    if stat.S_ISFIFO(mode):
        return "FIFO"
    if stat.S_ISSOCK(mode):
        return "socket"
    if stat.S_ISCHR(mode) or stat.S_ISBLK(mode):
        return "device"
    return "non-regular file"


def _dedupe_paths(candidates: Iterable[Path]) -> tuple[Path, ...]:
    deduped: list[Path] = []
    seen: set[Path] = set()
    for item in candidates:
        if item not in seen:
            seen.add(item)
            deduped.append(item)
    return tuple(deduped)


def _explicit_anchors(root: Path | None = None, extra_bases: Iterable[Path] = ()) -> tuple[Path, ...]:
    candidates: list[Path] = []
    if root is not None:
        candidates.append(root)
        try:
            candidates.append(root.resolve())
        except OSError:
            pass
    for base in extra_bases:
        candidates.append(base)
        try:
            candidates.append(base.resolve())
        except OSError:
            pass
    return _dedupe_paths(candidates)


def _standard_anchors() -> tuple[Path, ...]:
    candidates: list[Path] = []
    try:
        candidates.append(Path.cwd().resolve())
    except OSError:
        candidates.append(Path.cwd())
    try:
        # Resolve tempfile.gettempdir() so an attacker-controlled symlinked $TMPDIR
        # is never trusted as a raw lexical prefix.
        candidates.append(Path(tempfile.gettempdir()).resolve())
    except OSError:
        pass
    if sys.platform == "darwin":
        # Allowlist OS-owned macOS symlink prefixes (/tmp -> /private/tmp,
        # /var/tmp -> /private/var/tmp, /var/folders -> /private/var/folders)
        # while still scanning every component below them.
        candidates.extend(
            (
                Path("/tmp"),
                Path("/var/tmp"),
                Path("/var/folders"),
                Path("/private/tmp"),
                Path("/private/var/tmp"),
                Path("/private/var/folders"),
            )
        )
    return _dedupe_paths(candidates)


def _scan_parent_chain(
    candidate: Path,
    explicit_anchors: tuple[Path, ...],
    std_anchors: tuple[Path, ...],
) -> Path | None:
    # Explicit root / extra_bases always take precedence over cwd / tempdir when
    # candidate is under an explicit anchor so cwd/TMPDIR can never outrank root.
    matching = [anchor for anchor in explicit_anchors if candidate.is_relative_to(anchor)]
    if not matching:
        matching = [anchor for anchor in std_anchors if candidate.is_relative_to(anchor)]
    if matching:
        anchor = max(matching, key=lambda p: len(p.parts))
        rel_parts = candidate.relative_to(anchor).parts[:-1]
        curr = anchor
        for part in rel_parts:
            curr = curr / part
            try:
                st = curr.lstat()
            except FileNotFoundError:
                return None
            if stat.S_ISLNK(st.st_mode):
                return curr
        return None

    for ancestor in reversed([candidate.parent, *candidate.parent.parents]):
        try:
            st = ancestor.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(st.st_mode):
            return ancestor
    return None


def find_symlink_parent(
    target: Path,
    *,
    root: Path | None = None,
    extra_bases: Iterable[Path] = (),
) -> Path | None:
    """Return the first symlinked parent directory under the deepest trusted anchor.

    Inspects both the raw path and its lexically normalized form so neither
    ``symlink_dir/../file`` nor ``nonexistent/../symlink_dir/file`` can bypass
    parent-symlink validation, while tolerating OS-level symlinked system
    prefixes such as ``/tmp -> /private/tmp`` on macOS.
    """
    explicit = _explicit_anchors(root=root, extra_bases=extra_bases)
    standard = _standard_anchors()
    sym_raw = _scan_parent_chain(target, explicit, standard)
    if sym_raw is not None:
        return sym_raw
    norm_target = Path(os.path.normpath(target))
    if norm_target != target:
        return _scan_parent_chain(norm_target, explicit, standard)
    return None


def check_anchored_parent_symlinks(
    target: Path,
    *,
    root: Path | None = None,
    extra_bases: Iterable[Path] = (),
) -> None:
    """Raise ``OSError`` if ``target`` or any parent under the deepest trusted anchor is a symlink."""
    candidates = [target]
    norm_target = Path(os.path.normpath(target))
    if norm_target != target:
        candidates.append(norm_target)
    for cand in candidates:
        try:
            st = cand.lstat()
        except FileNotFoundError:
            st = None
        if st is not None and stat.S_ISLNK(st.st_mode):
            raise OSError(f"refusing to write through symlink: {cand}")
    sym_parent = find_symlink_parent(target, root=root, extra_bases=extra_bases)
    if sym_parent is not None:
        raise OSError(f"refusing to write under symlink parent: {sym_parent}")


def validate_html_out_path(
    out_path: Path,
    root: Path | None = None,
    *,
    raw_out: str | None = None,
    confine_relative_to_root: bool = False,
) -> str | None:
    """Validate an HTML output path without following symlinks or opening special files.

    Returns ``None`` when safe, or a plain human-readable error string (without an
    ``ERROR: `` prefix) describing the violation.
    """
    try:
        sym_parent = find_symlink_parent(out_path, root=root)
    except OSError as exc:
        return f"cannot inspect parent directory for output path {out_path}: {exc}"
    if sym_parent is not None:
        return f"refusing to traverse symlink directory: {sym_parent}"

    candidates = [out_path]
    norm_out = Path(os.path.normpath(out_path))
    if norm_out != out_path:
        candidates.append(norm_out)

    for cand in candidates:
        try:
            st = cand.lstat()
        except FileNotFoundError:
            st = None
        except OSError as exc:
            return f"cannot stat output path {cand}: {exc}"

        if st is not None:
            if stat.S_ISLNK(st.st_mode):
                return f"refusing to use symlink output path: {cand}"
            if not stat.S_ISREG(st.st_mode):
                return f"output path is not a regular file ({_describe_mode(st.st_mode)}): {cand}"

    if confine_relative_to_root and root is not None and raw_out is not None and not Path(raw_out).is_absolute():
        try:
            resolved_root = root.resolve()
            parent_resolved = norm_out.parent.resolve()
        except OSError as exc:
            return f"cannot resolve output path {out_path}: {exc}"
        if not parent_resolved.is_relative_to(resolved_root):
            return f"relative --out path escapes corpus root: {out_path}"

    return None


def atomic_write_bytes(
    target: Path,
    payload: bytes,
    *,
    root: Path | None = None,
    prefix: str = ".oce-acms-",
) -> Path:
    """Validate ``target`` against symlinks/non-regular files and atomically write ``payload``."""
    err = validate_html_out_path(target, root=root)
    if err is not None:
        raise OSError(err)
    norm_target = Path(os.path.normpath(target))
    norm_target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=prefix, suffix=".tmp", dir=str(norm_target.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, norm_target)
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return norm_target


_CONFINED_CACHE: ContextVar[tuple[set[Path], dict[tuple[Path, str], Path | None]] | None] = ContextVar(
    "_oce_confined_file_cache", default=None
)


@contextmanager
def confined_file_cache() -> Iterator[None]:
    """Scope a per-call cache of verified non-symlink directories/files inside one validation pass."""
    token = _CONFINED_CACHE.set((set(), {}))
    try:
        yield
    finally:
        _CONFINED_CACHE.reset(token)


def resolve_confined_file(
    resolved_root: Path,
    rel_path: str,
    *,
    missing_ok: bool = False,
) -> Path | None:
    """Resolve ``rel_path`` strictly inside ``resolved_root``, rejecting symlinks, escapes, and non-regular files."""
    rel = Path(rel_path)
    if rel.is_absolute():
        raise ValueError(f"relative path must not be absolute: {rel_path!r}")
    cache = _CONFINED_CACHE.get()
    cache_key = (resolved_root, rel_path)
    if cache is not None:
        _, verified_files = cache
        if cache_key in verified_files:
            cached_path = verified_files[cache_key]
            if cached_path is None and not missing_ok:
                raise FileNotFoundError(f"missing repository file: {rel_path}")
            return cached_path
    parts = rel.parts
    has_parent_ref = ".." in parts
    if has_parent_ref:
        root_real = resolved_root.resolve()
        norm_candidate = Path(os.path.normpath(resolved_root / rel))
        if not norm_candidate.is_relative_to(resolved_root) and not norm_candidate.is_relative_to(root_real):
            raise OSError(f"path escapes repository root: {rel_path}")
    verified_dirs = cache[0] if cache is not None else None
    curr = resolved_root
    last_st: os.stat_result | None = None
    last_idx = len(parts) - 1
    for idx, part in enumerate(parts):
        curr = curr / part
        if verified_dirs is not None and idx < last_idx and curr in verified_dirs:
            continue
        try:
            part_st = os.lstat(curr)
        except FileNotFoundError:
            if cache is not None and not has_parent_ref:
                cache[1][cache_key] = None
            if missing_ok:
                return None
            raise FileNotFoundError(f"missing repository file: {rel_path}") from None
        if stat.S_ISLNK(part_st.st_mode):
            raise OSError(f"refusing to read through symlink: {curr}")
        if verified_dirs is not None and idx < last_idx and stat.S_ISDIR(part_st.st_mode):
            verified_dirs.add(curr)
        last_st = part_st
    candidate = curr
    if has_parent_ref or last_st is None:
        root_real = resolved_root.resolve()
        target_real = candidate.resolve()
        if not target_real.is_relative_to(root_real):
            raise OSError(f"path escapes repository root: {rel_path}")
        try:
            last_st = os.lstat(candidate)
        except FileNotFoundError:
            if missing_ok:
                return None
            raise FileNotFoundError(f"missing repository file: {rel_path}") from None
        if stat.S_ISLNK(last_st.st_mode):
            raise OSError(f"refusing to read through symlink: {candidate}")
    if not stat.S_ISREG(last_st.st_mode):
        raise OSError(f"expected regular file ({_describe_mode(last_st.st_mode)}): {candidate}")
    if cache is not None and not has_parent_ref:
        cache[1][cache_key] = candidate
    return candidate


def escape_ascii_html(value: object) -> str:
    """Normalize common Unicode punctuation to ASCII and escape HTML entities."""
    raw = (
        str(value)
        .replace("\u2194", "<->")
        .replace("\u2192", "->")
        .replace("\u2190", "<-")
        .replace("\u2014", "-")
        .replace("\u2013", "-")
        .replace("\u00b7", "|")
        .replace("\u00d7", "x")
        .replace("\u00b0", " deg")
        .replace("\u2264", "<=")
        .replace("\u2265", ">=")
    )
    return html.escape(raw, quote=True)


def safe_inline_json(payload: object) -> str:
    """Serialize strict RFC 8259 ASCII JSON safe for embedding inside ``<script type="application/json">``."""
    raw = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    )
    return raw.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def html_mismatch_detail(path: Path, actual: bytes, expected: bytes) -> str:
    """Return a concise byte-mismatch diagnostic including actual/expected lengths and first diff offset."""
    limit = min(len(actual), len(expected))
    diff_idx = next((idx for idx in range(limit) if actual[idx] != expected[idx]), limit)
    return (
        f"HTML byte mismatch at {path} "
        f"(actual={len(actual)} bytes, expected={len(expected)} bytes, first diff at byte {diff_idx})"
    )


def docs_href(root_relative: str, resolved_root: Path, base: Path | None = None) -> str:
    """Emit a portable relative link without ever leaking host checkout paths across directories.

    For ``docs/``-scoped targets, always emit a fixed ``docs/``-relative sibling path
    (for example ``docs/index.html`` -> ``index.html``). This prevents both
    ``../home/<user>/...`` leaks and Windows cross-drive ``ValueError`` when rendering
    to ``--out /tmp/...``.
    """
    normalized = posixpath.normpath(root_relative.replace("\\", "/").lstrip("/")).lstrip("/")
    if normalized == "docs":
        return "."
    if normalized.startswith("docs/"):
        return normalized.removeprefix("docs/")
    if base is not None:
        try:
            root_real = resolved_root.resolve()
            base_real = base.resolve()
            if base_real.is_relative_to(root_real):
                return Path(os.path.relpath(root_real / normalized, base_real)).as_posix()
        except (OSError, ValueError):
            pass
    return normalized
