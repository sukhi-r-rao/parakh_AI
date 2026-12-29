from pathlib import Path

from scripts.evaluate_folder import kind_of, summarise


def test_summary_counts_false_alarms_and_misses():
    result = summarise(real=[0.1, 0.9], fake=[0.8, 0.2])
    assert result["accuracy"] == 0.5
    assert result["false_alarm_rate"] == 0.5
    assert result["miss_rate"] == 0.5
    assert result["auc"] == 0.5


def test_files_are_sorted_by_type():
    assert kind_of(Path("a.OPUS")) == "audio"
    assert kind_of(Path("a.jpg")) == "image"
    assert kind_of(Path("a.pdf")) is None
