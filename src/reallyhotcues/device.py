"""PyTorch device choice: CUDA, then MPS, then CPU, with a CPU retry per model step (research R6)."""

import logging
from collections.abc import Callable

import torch

log = logging.getLogger(__name__)


def pick_device() -> str:
    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def make_deterministic() -> None:
    """FR-013: same input, same output."""
    torch.manual_seed(0)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True


def run_with_cpu_fallback[T](step: Callable[[str], T], device: str | None = None) -> T:
    """Run step(device); if it fails on a GPU, log it and run step('cpu')."""
    device = device or pick_device()
    if device == "cpu":
        return step("cpu")
    try:
        return step(device)
    except Exception:
        log.warning("Step %s failed on %s; retrying on CPU", step, device, exc_info=True)
        return step("cpu")
