"""Labeled sections from the chosen model; the single owner of model knowledge (research S1, S3).

All-In-One: `all-in-one-infer` (MIT code and weights; feature 001 research R3).
SongFormer: the ASLP-lab Hugging Face repo at one pinned commit. The app is non-commercial, so
the CC-BY-NC MuQ weights embedded in its checkpoint are accepted with credit (spec FR-008).
"""

import os
import sys
import tempfile
import threading
import types
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from reallyhotcues.audio import Decoded
from reallyhotcues.model import RawSegment, SectionModel


@dataclass(frozen=True)
class Component:
    name: str
    license: str
    url: str


@dataclass(frozen=True)
class SectionModelInfo:
    """data-model.md "Section model registry"."""

    id: SectionModel
    name: str
    authors: str
    source_url: str
    components: tuple[Component, ...]
    download_bytes: int | None = None  # None: ships with the app's dependencies
    revision: str | None = None
    sha256: str | None = None  # of model.safetensors


SONGFORMER_REPO = "ASLP-lab/SongFormer"
# code, configs and weights; skips the duplicate SongFormer.pt/.safetensors heads and figures
SONGFORMER_FILES = ["*.py", "*.json", "musicfm/LICENSE", "model.safetensors"]
SONGFORMER_WEIGHTS_BYTES = 2_755_035_132  # model.safetensors at the pinned revision (T001)

SECTION_MODELS: dict[SectionModel, SectionModelInfo] = {
    SectionModel.ALL_IN_ONE: SectionModelInfo(
        id=SectionModel.ALL_IN_ONE,
        name="All-In-One",
        authors="Taejun Kim, Juhan Nam",
        source_url="https://github.com/mir-aidj/all-in-one",
        components=(Component("All-In-One", "MIT", "https://huggingface.co/taejunkim/allinone"),),
    ),
    SectionModel.SONGFORMER: SectionModelInfo(
        id=SectionModel.SONGFORMER,
        name="SongFormer",
        authors="ASLP-lab, Northwestern Polytechnical University",
        source_url="https://huggingface.co/ASLP-lab/SongFormer",
        components=(
            Component("SongFormer", "CC BY 4.0", "https://huggingface.co/ASLP-lab/SongFormer"),
            Component(
                "MuQ (Tencent AI Lab)",
                "CC BY-NC 4.0 (weights), MIT (code)",
                "https://huggingface.co/OpenMuQ/MuQ-large-msd-iter",
            ),
            Component("MusicFM (ByteDance)", "MIT", "https://github.com/minzwon/musicfm"),
        ),
        download_bytes=SONGFORMER_WEIGHTS_BYTES + 200_000,  # + code and configs
        revision="a75880ed1b7375ac71860ec6c4fc9c899cf99515",
        sha256="8dcabf4ea19973edd51b9e5794004775fa7e8de3ecfa07eb1dbce00f516ce7f7",
    ),
}

SONGFORMER_RATE = 24000
SONGFORMER_WINDOW = 420 * SONGFORMER_RATE  # its forward() steps through 420 s windows


def detect_sections(decoded: Decoded, device: str, model: SectionModel) -> list[RawSegment]:
    """Run the chosen model on our own decoded PCM, so its times share our time base (R5)."""
    if model is SectionModel.SONGFORMER:
        return _songformer_sections(decoded, device)
    return _all_in_one_sections(decoded, device)


def _all_in_one_sections(decoded: Decoded, device: str) -> list[RawSegment]:
    import soundfile
    from allin1_infer import analyze

    with tempfile.TemporaryDirectory(prefix="reallyhotcues-") as tmp:
        wav = Path(tmp) / "track.wav"
        soundfile.write(wav, np.clip(decoded.pcm, -1, 1), decoded.sample_rate, subtype="FLOAT")
        result = analyze(
            wav,
            device=device,
            demix_dir=Path(tmp) / "demix",
            spec_dir=Path(tmp) / "spec",
            multiprocess=False,
        )
    return [RawSegment(float(s.start), float(s.end), s.label) for s in result.segments]


def songformer_folder() -> Path:
    """The installed snapshot; raises if it is not downloaded (models_download installs it)."""
    from huggingface_hub import snapshot_download

    info = SECTION_MODELS[SectionModel.SONGFORMER]
    return Path(
        snapshot_download(
            SONGFORMER_REPO,
            revision=info.revision,
            allow_patterns=SONGFORMER_FILES,
            local_files_only=True,
        )
    )


_lock = threading.Lock()
_songformer = None  # loaded once per process, moved between devices on CPU fallback


def _load_songformer():
    global _songformer
    if _songformer is None:
        from safetensors.torch import load_file

        folder = songformer_folder()
        os.environ["SONGFORMER_LOCAL_DIR"] = str(folder)  # its __init__ reads configs from here
        if str(folder) not in sys.path:
            sys.path.insert(0, str(folder))  # its code imports top-level `model`, `musicfm`, ...
        # model.py imports msaf.eval for training metrics only; msaf does not support numpy 2
        msaf = types.ModuleType("msaf")
        msaf.eval = types.ModuleType("msaf.eval")
        msaf.eval.compute_results = None
        sys.modules.setdefault("msaf", msaf)
        sys.modules.setdefault("msaf.eval", msaf.eval)
        from configuration_songformer import SongFormerConfig
        from modeling_songformer import SongFormerModel

        # built directly: transformers' from_pretrained builds on the meta device, which its code
        # does not support
        net = SongFormerModel(SongFormerConfig())
        net.load_state_dict(load_file(folder / "model.safetensors"), strict=True)
        _songformer = net.eval()
    return _songformer


def _songformer_sections(decoded: Decoded, device: str) -> list[RawSegment]:
    import librosa

    # the same resampler as SongFormer's own librosa.load(sr=24000)
    audio = librosa.resample(decoded.mono, orig_sr=decoded.sample_rate, target_sr=SONGFORMER_RATE)
    # its window loop never ends when a window would start with <= 1024 samples left; pad past it
    tail = len(audio) % SONGFORMER_WINDOW
    if 0 < tail <= 1024:
        audio = np.pad(audio, (0, 1025 - tail))
    with _lock:
        net = _load_songformer().to(device)
        result = net(np.ascontiguousarray(audio, dtype=np.float32))
    return [RawSegment(float(s["start"]), float(s["end"]), s["label"]) for s in result]
