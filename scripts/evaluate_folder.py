"""Score your own files with the app's detectors and report how often they are right.

Lay the files out like this (leave out what you do not have):

    eval_data/
      real/            genuine recordings, photos (.jpg/.png) or writing (.txt)
      fake/            AI-made ones
      speakers/asha/   two or more clips of one person, one folder for each person
      speakers/ravi/

Run it with `scripts/evaluate_folder.ps1 <folder>`. A small set of your own files shows how
the app behaves on them. It is not a benchmark, so report the number of files with the result.
"""

import argparse
import sys
from collections.abc import Callable
from itertools import combinations
from pathlib import Path

AUDIO = {".wav", ".mp3", ".opus", ".ogg", ".m4a", ".flac", ".aac", ".mpeg"}
IMAGE = {".jpg", ".jpeg", ".png", ".webp"}
TEXT = {".txt"}


def kind_of(path: Path) -> str | None:
    suffix = path.suffix.lower()
    for kind, suffixes in (("audio", AUDIO), ("image", IMAGE), ("text", TEXT)):
        if suffix in suffixes:
            return kind
    return None


def summarise(real: list[float], fake: list[float], threshold: float = 0.5) -> dict[str, float]:
    """Scores are the chance of the file being fake. Both lists must be non-empty."""
    false_alarms = sum(score >= threshold for score in real)
    misses = sum(score < threshold for score in fake)
    wins = sum((f > r) + 0.5 * (f == r) for f in fake for r in real)
    return {
        "accuracy": 1 - (false_alarms + misses) / (len(real) + len(fake)),
        "false_alarm_rate": false_alarms / len(real),
        "miss_rate": misses / len(fake),
        "auc": wins / (len(real) * len(fake)),
    }


def _detector(kind: str) -> Callable[[bytes], tuple[float, bool]]:
    """(fake probability, usable) for one file, through the same code the app runs."""
    from app.services import audio_detector, media_detectors
    from ml.common import borrowed

    if kind == "audio":
        if not audio_detector.enabled():
            sys.exit("The audio model is not installed (models/audio/best.pt).")

        def run(data: bytes) -> tuple[float, bool]:
            finding = audio_detector.analyse(data).findings[0]
            usable = "unusable_audio" not in [str(w.value) for w in finding.warnings]
            return finding.calibrated_probability, usable

        return run

    model = borrowed.IMAGE if kind == "image" else borrowed.TEXT
    if not media_detectors.enabled(model):
        sys.exit(f"The {kind} model is not installed. Run scripts/download_detectors.py.")

    def run_media(data: bytes) -> tuple[float, bool]:
        output = (
            media_detectors.image(data, [])
            if kind == "image"
            else media_detectors.text(data.decode("utf-8", "replace"))
        )
        return output.findings[0].calibrated_probability, True

    return run_media


def fakes(root: Path) -> None:
    for kind in ("audio", "image", "text"):
        scores: dict[str, list[float]] = {"real": [], "fake": []}
        files = [
            (truth, path)
            for truth in scores
            for path in sorted((root / truth).glob("*"))
            if kind_of(path) == kind
        ]
        if not files:
            continue
        print(f"\n== {kind}: {len(files)} files (score is the chance it is AI-made)")
        run = _detector(kind)
        for truth, path in files:
            try:
                score, usable = run(path.read_bytes())
            except Exception as error:  # noqa: BLE001 - one bad file should not stop the run
                print(f"  {truth}/{path.name}: could not be read ({type(error).__name__})")
                continue
            if not usable:
                print(f"  {truth}/{path.name}: not usable, left out")
                continue
            scores[truth].append(score)
            wrong = (score >= 0.5) != (truth == "fake")
            print(f"  {truth}/{path.name}: {score:.3f}{'   <-- wrong' if wrong else ''}")
        if scores["real"] and scores["fake"]:
            result = summarise(scores["real"], scores["fake"])
            print(
                f"  {len(scores['real'])} real, {len(scores['fake'])} fake | "
                f"accuracy {result['accuracy']:.0%} | real called fake "
                f"{result['false_alarm_rate']:.0%} | fake missed {result['miss_rate']:.0%} | "
                f"AUC {result['auc']:.2f}"
            )
        else:
            print("  Add both real and fake files to get accuracy figures.")


def speakers(root: Path) -> None:
    folders = sorted(p for p in (root / "speakers").glob("*") if p.is_dir())
    clips = [(f.name, p) for f in folders for p in sorted(f.glob("*")) if kind_of(p) == "audio"]
    if len(clips) < 2:
        return
    from app.services import speaker_detector

    if not speaker_detector.enabled():
        sys.exit("The speaker model is not installed. Run scripts/download_detectors.py.")
    print(f"\n== voice match: {len(clips)} clips from {len(folders)} people")
    prints = {}
    for person, path in clips:
        try:
            voice = speaker_detector._voice(path.read_bytes())
            prints[path] = (person, speaker_detector._embed(voice))
        except Exception as error:  # noqa: BLE001
            print(f"  {person}/{path.name}: not usable ({type(error).__name__})")
    groups: dict[bool, list[float]] = {True: [], False: []}
    for (first, (a, x)), (second, (b, y)) in combinations(prints.items(), 2):
        similarity = float(x @ y)
        groups[a == b].append(similarity)
        label = speaker_detector.label_for(similarity).value
        print(f"  {a}/{first.name} vs {b}/{second.name}: {similarity:.3f} {label}")
    for same, name in ((True, "same person"), (False, "different people")):
        values = groups[same]
        if values:
            spread = f"lowest {min(values):.3f}, highest {max(values):.3f}"
            print(f"  {name}: {len(values)} pairs, {spread}")
    print(
        f"  Cut-offs now: same at {speaker_detector.SAME_AT}, "
        f"different below {speaker_detector.DIFFERENT_BELOW}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("folder", type=Path)
    root = parser.parse_args().folder
    if not any((root / name).is_dir() for name in ("real", "fake", "speakers")):
        sys.exit(f"{root} has no real, fake or speakers folder.")
    fakes(root)
    speakers(root)


if __name__ == "__main__":
    main()
