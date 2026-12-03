import torch

from reallyhotcues import device


def test_preference_order(monkeypatch):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: True)
    assert device.pick_device() == "cuda"
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    assert device.pick_device() == "mps"
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: False)
    assert device.pick_device() == "cpu"


def test_gpu_failure_retries_on_cpu():
    calls = []

    def step(dev):
        calls.append(dev)
        if dev != "cpu":
            raise RuntimeError("out of memory")
        return "done"

    assert device.run_with_cpu_fallback(step, "cuda") == "done"
    assert calls == ["cuda", "cpu"]


def test_cpu_failure_is_not_hidden():
    def step(dev):
        raise ValueError("bad input")

    try:
        device.run_with_cpu_fallback(step, "cpu")
    except ValueError:
        return
    raise AssertionError("a CPU failure must propagate")
