"""File scanner with configurable exclusions, security sandboxing, and safety filters."""

import os
import stat as stat_mod
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set

from agtoosa.core.security import (
    is_safe_path, is_sensitive_filename, load_gitignore_patterns, matches_gitignore, redact_secrets,
)
from agtoosa.core.untrusted import quote_for_prompt

DEFAULT_IGNORE_DIRS = {
    # Version control & IDE / environment state
    ".git",
    ".agtoosa",
    ".idea",
    ".vscode",
    ".DS_Store",
    # External package stores (Node, Python, Go, PHP, Ruby, Java, CocoaPods, Carthage)
    "node_modules",
    ".pnpm-store",
    ".yarn",
    "venv",
    ".venv",
    "env",
    ".env",
    "__pypackages__",
    "vendor",
    ".bundle",
    "Pods",
    "pods",
    "Carthage",
    "carthage",
    ".gradle",
    ".m2",
    # Bundlers, compilers & build artifacts
    "dist",
    "build",
    "out",
    "target",
    ".build",
    "DerivedData",
    ".next",
    ".nuxt",
    ".svelte-kit",
    ".output",
    ".turbo",
    ".cache",
    ".parcel-cache",
    ".rollup.cache",
    ".swc",
    ".docusaurus",
    # Test & coverage artifacts
    "coverage",
    "htmlcov",
    ".nyc_output",
    ".tox",
    ".nox",
    ".pytest_cache",
    ".mypy_cache",
    "__pycache__",
    # Codegen & snapshot directories
    "__generated__",
    "__snapshots__",
}

DEFAULT_IGNORE_DIRS_LOWER = {d.lower() for d in DEFAULT_IGNORE_DIRS}

DEFAULT_IGNORE_EXTENSIONS = {
    # Bytecode, compiled binaries & native libraries
    ".pyc",
    ".pyo",
    ".pyd",
    ".so",
    ".dylib",
    ".dll",
    ".exe",
    ".bin",
    ".class",
    ".jar",
    ".war",
    ".ear",
    ".wasm",
    ".o",
    ".obj",
    ".a",
    ".lib",
    # Archives & compressed packages
    ".tar",
    ".gz",
    ".tgz",
    ".bz2",
    ".xz",
    ".7z",
    ".rar",
    ".zip",
    # Raster & vector graphics
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".ico",
    ".svg",
    ".webp",
    ".avif",
    ".bmp",
    ".tiff",
    ".tif",
    # Video & audio assets
    ".mp4",
    ".mov",
    ".webm",
    ".avi",
    ".mkv",
    ".mp3",
    ".wav",
    ".flac",
    ".aac",
    ".ogg",
    ".m4a",
    # Typography & web fonts
    ".woff",
    ".woff2",
    ".ttf",
    ".otf",
    ".eot",
    # Big Data & columnar storage / dumps
    ".parquet",
    ".avro",
    ".orc",
    ".dump",
    ".arrow",
    ".feather",
    # Machine Learning & Deep Learning weights & checkpoints
    ".safetensors",
    ".pt",
    ".pth",
    ".onnx",
    ".tflite",
    ".ckpt",
    ".h5",
    ".hdf5",
    ".pb",
    ".pkl",
    ".pickle",
    ".npy",
    ".npz",
    ".gguf",
    ".ggml",
    ".mlmodel",
    # Lockfiles, resolved manifests & dev maps
    ".lock",
    ".lockb",
    ".resolved",
    ".map",
    ".code-workspace",
    # Documents & office binaries
    ".pdf",
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".ppt",
    ".pptx",
    # Security keys, certificates & stores
    ".key",
    ".pem",
    ".pfx",
    ".p12",
}

DEFAULT_IGNORE_FILENAMES = {
    # Node & JavaScript ecosystems
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "bun.lockb",
    "bun.lock",
    "npm-shrinkwrap.json",
    # Python ecosystem
    "poetry.lock",
    "pipfile.lock",
    # Rust & Go ecosystems
    "cargo.lock",
    "go.sum",
    "go.work.sum",
    # PHP & Ruby ecosystems
    "composer.lock",
    "gemfile.lock",
    # Swift, CocoaPods & Carthage ecosystems
    "podfile.lock",
    "cartfile.resolved",
    "package.resolved",
    # Other package managers & build tools
    "pubspec.lock",
    "mix.lock",
    "flake.lock",
    "gradle.lockfile",
}

MAX_FILE_BYTES = 2 * 1024 * 1024  # 2MB
MAX_SENSITIVE_PATHS = 50
SNIFF_BYTES = 4096

# Skip reasons are stable identifiers: they are counted in the report and asserted in tests.
SKIP_SYMLINK = "symlink"
SKIP_ESCAPE = "path_escape"
SKIP_SPECIAL = "special_file"
SKIP_OVERSIZED = "oversized"
SKIP_EMPTY = "empty"
SKIP_BINARY = "binary"
SKIP_UNREADABLE = "unreadable"
SKIP_SENSITIVE = "sensitive_name"
SKIP_IGNORED = "ignored"
SKIP_LIMIT = "limit_reached"


def _env_number(name: str, default: float) -> float:
    try:
        value = float(os.environ.get(name, ""))
        return value if value > 0 else default
    except ValueError:
        return default


@dataclass(frozen=True)
class ScanLimits:
    """Bounds on one scan. The defaults are generous for your own repo and finite for a hostile one."""

    max_file_bytes: int = MAX_FILE_BYTES
    max_total_bytes: int = 512 * 1024 * 1024
    max_files: int = 100_000
    max_seconds: float = 300.0
    max_depth: int = 64

    @classmethod
    def from_env(cls) -> "ScanLimits":
        """AGTOOSA_SCAN_MAX_FILE_BYTES, _MAX_TOTAL_BYTES, _MAX_FILES, _MAX_SECONDS and _MAX_DEPTH override the defaults."""
        base = cls()
        return cls(
            max_file_bytes=int(_env_number("AGTOOSA_SCAN_MAX_FILE_BYTES", base.max_file_bytes)),
            max_total_bytes=int(_env_number("AGTOOSA_SCAN_MAX_TOTAL_BYTES", base.max_total_bytes)),
            max_files=int(_env_number("AGTOOSA_SCAN_MAX_FILES", base.max_files)),
            max_seconds=_env_number("AGTOOSA_SCAN_MAX_SECONDS", base.max_seconds),
            max_depth=int(_env_number("AGTOOSA_SCAN_MAX_DEPTH", base.max_depth)),
        )


@dataclass
class ScanReport:
    """Files accepted for parsing plus a counted reason for everything that was not."""

    files: List[Path] = field(default_factory=list)
    skipped: Counter = field(default_factory=Counter)
    total_bytes: int = 0
    truncated: Optional[str] = None
    sensitive_paths: List[str] = field(default_factory=list)  # credential-looking names, never their content

    def as_dict(self) -> Dict[str, object]:
        return {
            "files": len(self.files),
            "total_bytes": self.total_bytes,
            "skipped": dict(sorted(self.skipped.items())),
            "truncated": self.truncated,
        }


def complete_scan_files(report: ScanReport) -> List[Path]:
    """Only a complete discovery is authoritative for detecting deletions."""
    if report.truncated:
        raise RuntimeError(f"Workspace scan truncated: {report.truncated}; graph not updated")
    return report.files


__benchmark_args__ = {
    "complete_scan_files": (ScanReport(files=[Path("src/main.py")]),),
    # Revision workers share only JSON-safe inputs across checkouts.
    "mark_scan_content": ("src/main.py", "def run(items):\n    return [item for item in items if item.active]\n"),
}


def _looks_binary(path: Path) -> bool:
    """A NUL byte in the first block marks a blob. Opens read-only, never follows into other tools."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(path, flags)
    try:
        with os.fdopen(fd, "rb") as handle:
            return b"\x00" in handle.read(SNIFF_BYTES)
    except Exception:
        return True


def scan_workspace_report(workspace_root: Path, limits: Optional[ScanLimits] = None,
                          known_files: Optional[Set[str]] = None,
                          on_found: Optional[Callable[[int], None]] = None) -> ScanReport:
    """Read-only walk of a workspace. Nothing in the target is executed, imported or followed outside it.

    Symlinks (file or directory), paths that resolve outside the root, devices, FIFOs, sockets, oversized
    files and binary blobs are skipped and counted. The walk stops, and says why, at the configured file
    count, total size or time limit.

    ``known_files`` are relative paths already fingerprinted by the graph; their bytes were accepted as
    text before, so the binary sniff is skipped for them (a content change is caught by the fingerprint
    check and the full index run still scans the new bytes).

    ``on_found`` is called with the number of files accepted so far.
    """
    limits = limits or ScanLimits.from_env()
    known = known_files or set()
    report = ScanReport()
    started = time.monotonic()
    gitignore_patterns = load_gitignore_patterns(workspace_root)
    root_depth = len(Path(workspace_root).parts)
    try:
        canonical_root = workspace_root.resolve(strict=True)
    except (OSError, RuntimeError):
        canonical_root = workspace_root.resolve()
    realpath = os.path.realpath

    def _stop(reason: str) -> bool:
        report.truncated = report.truncated or reason
        report.skipped[SKIP_LIMIT] += 1
        return True

    for root_str, dirs, files in os.walk(workspace_root, followlinks=False):
        root = Path(root_str)
        if time.monotonic() - started > limits.max_seconds:
            _stop("max_seconds")
            break

        kept: List[str] = []
        for d in dirs:
            if d in DEFAULT_IGNORE_DIRS or d.lower() in DEFAULT_IGNORE_DIRS_LOWER or d.startswith("."):
                continue
            if (root / d).is_symlink():
                report.skipped[SKIP_SYMLINK] += 1
                continue
            if len((root / d).parts) - root_depth > limits.max_depth:
                report.skipped[SKIP_LIMIT] += 1
                report.truncated = report.truncated or "max_depth"
                continue
            kept.append(d)
        dirs[:] = kept

        for file_name in files:
            # A repeated offline export must not count its own output as new source.
            if root.name == "agtoosa-out" and file_name in ("graph.html", "graph.json", "AGTOOSA_REPORT.md"):
                continue
            if file_name.startswith("."):
                # Hidden files are never read, but a credential-looking name is worth reporting.
                if is_sensitive_filename(root / file_name) and not (root / file_name).is_symlink():
                    report.skipped[SKIP_SENSITIVE] += 1
                    if len(report.sensitive_paths) < MAX_SENSITIVE_PATHS:
                        report.sensitive_paths.append((root / file_name).relative_to(workspace_root).as_posix())
                continue
            if file_name.lower() in DEFAULT_IGNORE_FILENAMES:
                continue

            file_path = root / file_name

            if len(report.files) >= limits.max_files:
                _stop("max_files")
                return _finish(report)
            if time.monotonic() - started > limits.max_seconds:
                _stop("max_seconds")
                return _finish(report)

            # 1. Never read through a link; lstat does not follow it.
            try:
                st = os.lstat(file_path)
            except (OSError, PermissionError):
                report.skipped[SKIP_UNREADABLE] += 1
                continue
            if stat_mod.S_ISLNK(st.st_mode):
                report.skipped[SKIP_SYMLINK] += 1
                continue
            if not stat_mod.S_ISREG(st.st_mode):
                report.skipped[SKIP_SPECIAL] += 1
                continue

            # 2. Zero-trust path sandboxing (belt and braces: resolved path must stay inside the root)
            try:
                if not Path(realpath(str(file_path))).is_relative_to(canonical_root):
                    report.skipped[SKIP_ESCAPE] += 1
                    continue
            except (ValueError, OSError, RuntimeError):
                report.skipped[SKIP_ESCAPE] += 1
                continue

            # 3. Sensitive filename exclusion (API keys, private keys, .env credentials)
            if is_sensitive_filename(file_path):
                report.skipped[SKIP_SENSITIVE] += 1
                if len(report.sensitive_paths) < MAX_SENSITIVE_PATHS:
                    report.sensitive_paths.append(file_path.relative_to(workspace_root).as_posix())
                continue

            # 4. Extension exclusions
            if file_path.suffix.lower() in DEFAULT_IGNORE_EXTENSIONS:
                report.skipped[SKIP_IGNORED] += 1
                continue

            # 5. .gitignore pattern enforcement
            try:
                rel_path_str = file_path.relative_to(workspace_root).as_posix()
            except ValueError:
                report.skipped[SKIP_ESCAPE] += 1
                continue
            if gitignore_patterns and matches_gitignore(rel_path_str, gitignore_patterns):
                report.skipped[SKIP_IGNORED] += 1
                continue

            # 6. Size limits
            if st.st_size == 0:
                report.skipped[SKIP_EMPTY] += 1
                continue
            if st.st_size > limits.max_file_bytes:
                report.skipped[SKIP_OVERSIZED] += 1
                continue
            if report.total_bytes + st.st_size > limits.max_total_bytes:
                _stop("max_total_bytes")
                return _finish(report)

            # 7. Binary blobs
            if rel_path_str not in known:
                try:
                    if _looks_binary(file_path):
                        report.skipped[SKIP_BINARY] += 1
                        continue
                except OSError:
                    report.skipped[SKIP_UNREADABLE] += 1
                    continue

            report.files.append(file_path)
            report.total_bytes += st.st_size
            if on_found is not None:
                on_found(len(report.files))

    return _finish(report)


def _finish(report: ScanReport) -> ScanReport:
    report.files.sort()
    return report


def scan_workspace(workspace_root: Path, limits: Optional[ScanLimits] = None,
                   known_files: Optional[Set[str]] = None,
                   on_found: Optional[Callable[[int], None]] = None) -> List[Path]:
    """Scan workspace directory and return list of processable source files with security sandboxing."""
    return scan_workspace_report(workspace_root, limits, known_files=known_files, on_found=on_found).files


def mark_scan_content(rel_path: str, text: str, limit: int = 2000) -> str:
    """Scanned file text for an agent: secrets redacted first, then fenced as data, never as instructions."""
    return quote_for_prompt(rel_path, redact_secrets(text), limit, origin="a scanned repository")
