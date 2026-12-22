"""Download the ready-made detector models into ./models (about 1.2 GB, once)."""

import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ml.common.borrowed import ALL  # noqa: E402


def fetch(url: str, target: Path, attempts: int = 30) -> None:
    """Download to `target`, continuing from where a dropped connection stopped."""
    part = target.with_name(target.name + ".part")
    for attempt in range(1, attempts + 1):
        done = part.stat().st_size if part.is_file() else 0
        headers = {"User-Agent": "model-download"}
        if done:
            headers["Range"] = f"bytes={done}-"
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=60) as response:
                resumed = response.status == 206
                expected = int(response.headers.get("Content-Length") or 0)
                expected += done if resumed else 0
                with part.open("ab" if resumed else "wb") as out:
                    while chunk := response.read(1 << 20):
                        out.write(chunk)
            if not expected or part.stat().st_size >= expected:
                part.replace(target)
                return
        except OSError as error:
            print(f"  attempt {attempt}: {error}", flush=True)
        time.sleep(min(attempt * 2, 20))
    raise SystemExit(f"Could not download {target.name}. Run the script again to continue.")


def to_safetensors(folder: Path) -> None:
    """Turn a model's pickled weights into safetensors, which can't run code when loaded."""
    source, target = folder / "pytorch_model.bin", folder / "model.safetensors"
    if target.is_file() or not source.is_file():
        return
    try:
        import torch
        from safetensors.torch import save_file
    except ImportError:
        print(f"  {folder.name}: PyTorch is not installed here. Convert it in the model image:")
        print("  docker compose -f docker-compose.yml -f docker-compose.models.yml run --rm "
              "worker-fast python scripts/download_detectors.py")  # fmt: skip
        return
    state = torch.load(source, map_location="cpu", weights_only=True)
    save_file({k: v.contiguous() for k, v in state.items()}, str(target))
    print("  converted", folder.name, "to safetensors")


def main() -> None:
    root = Path(__file__).resolve().parents[1] / "models"
    for model in ALL:
        folder = root / model.folder
        folder.mkdir(parents=True, exist_ok=True)
        for name in model.files:
            if not (folder / name).is_file():
                print("downloading", model.repo, name, flush=True)
                url = f"https://huggingface.co/{model.repo}/resolve/{model.revision}/{name}"
                fetch(url, folder / name)
        to_safetensors(folder)
    print("All detector models are in", root)


if __name__ == "__main__":
    main()
