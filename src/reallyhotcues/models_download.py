"""Install a section model: disk check, download, cancel, hash check, activation (research S2).

The download runs in a child process: huggingface_hub cannot interrupt a file mid-transfer, and
terminating the process is the only clean cancel. Partial files stay `.incomplete`, so they are
never taken as installed, and the next attempt resumes them.
"""

import hashlib
import logging
import multiprocessing
import shutil
import threading
from dataclasses import dataclass, replace
from pathlib import Path

from reallyhotcues.analysis.sections import (
    SECTION_MODELS,
    SONGFORMER_FILES,
    SONGFORMER_REPO,
    SONGFORMER_WEIGHTS_BYTES,
    songformer_folder,
)
from reallyhotcues.model import SectionModel
from reallyhotcues.store import Store

log = logging.getLogger(__name__)

SPACE_MARGIN = 1.10  # free space needed: download size + 10%


@dataclass
class Download:
    """data-model.md "Model download"."""

    model: SectionModel
    state: str = "checking_space"  # checking_space -> downloading -> verifying -> idle
    done_bytes: int = 0
    total_bytes: int = 0
    outcome: str | None = None  # None (success or running) | cancelled | failed
    error: str | None = None


def _cache_dir() -> Path:
    from huggingface_hub import constants

    return Path(constants.HF_HUB_CACHE)


def _blob_bytes() -> int:
    """Bytes of SongFormer already on disk, partial files included."""
    blobs = _cache_dir() / f"models--{SONGFORMER_REPO.replace('/', '--')}" / "blobs"
    return sum(f.stat().st_size for f in blobs.iterdir()) if blobs.is_dir() else 0


def _free_bytes() -> int:
    folder = _cache_dir()
    while not folder.exists():
        folder = folder.parent
    return shutil.disk_usage(folder).free


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 22):
            digest.update(chunk)
    return digest.hexdigest()


def _fetch(revision: str) -> None:
    """Child process body."""
    from huggingface_hub import snapshot_download

    snapshot_download(SONGFORMER_REPO, revision=revision, allow_patterns=SONGFORMER_FILES)


def _fetch_process(revision: str):
    return multiprocessing.get_context("spawn").Process(
        target=_fetch, args=(revision,), daemon=True, name="model-download"
    )


def _gb(n: int) -> str:
    return f"{n / 1e9:.1f} GB"


class Downloads:
    """At most one download at a time; the UI polls state()."""

    def __init__(self, store: Store):
        self._store = store
        self._lock = threading.Lock()
        self._current: Download | None = None
        self._process = None

    def installed(self, model: SectionModel) -> bool:
        info = SECTION_MODELS[model]
        if info.download_bytes is None:
            return True
        from huggingface_hub.errors import LocalEntryNotFoundError

        try:
            weights = songformer_folder() / "model.safetensors"
        except LocalEntryNotFoundError:  # not downloaded (or only partly)
            return False
        # the hash was checked right after the download; the size catches a damaged file
        return weights.is_file() and weights.stat().st_size == SONGFORMER_WEIGHTS_BYTES

    def state(self) -> Download | None:
        with self._lock:
            d = self._current
            if d and d.state == "downloading":
                return replace(d, done_bytes=min(_blob_bytes(), d.total_bytes))
            return replace(d) if d else None

    def start(self, model: SectionModel) -> None:
        with self._lock:
            if self._current and self._current.state != "idle":
                raise RuntimeError("A model download is already running.")
            d = self._current = Download(model, total_bytes=SECTION_MODELS[model].download_bytes)
        threading.Thread(target=self._run, args=(d,), daemon=True, name="model-download").start()

    def cancel(self) -> None:
        with self._lock:
            d = self._current
            if d and d.state in ("checking_space", "downloading"):
                d.outcome = "cancelled"
                if self._process:
                    self._process.terminate()

    def _fail(self, d: Download, error: str) -> None:
        with self._lock:
            d.state, d.outcome, d.error = "idle", "failed", error

    def _run(self, d: Download) -> None:
        info = SECTION_MODELS[d.model]
        try:
            need = int(d.total_bytes * SPACE_MARGIN) - _blob_bytes()
            free = _free_bytes()
            if free < need:
                return self._fail(
                    d, f"Not enough disk space: {_gb(need)} needed, {_gb(free)} free."
                )
            with self._lock:
                if d.outcome == "cancelled":
                    d.state = "idle"
                    return
                d.state = "downloading"
                self._process = _fetch_process(info.revision)
                self._process.start()
            self._process.join()
            with self._lock:
                code, self._process = self._process.exitcode, None
                if d.outcome == "cancelled":
                    d.state = "idle"
                    return
                d.state, d.done_bytes = "verifying", d.total_bytes
            if code != 0:
                return self._fail(
                    d, "The download failed. Check the internet connection, then retry."
                )
            weights = songformer_folder() / "model.safetensors"
            if _sha256(weights) != info.sha256:
                weights.resolve().unlink(
                    missing_ok=True
                )  # the blob: never used, re-fetched on retry
                weights.unlink(missing_ok=True)
                return self._fail(d, "The downloaded model was damaged and was discarded. Retry.")
            self._store.set_setting("section_model", d.model)  # active only once verified (FR-003)
            with self._lock:
                d.state = "idle"
        except Exception as e:
            log.exception("Model download failed")
            self._fail(d, f"The download failed: {e}")
