"""Unit tests for the pure parsers in models.py (no HA, no network)."""

from enabot_local.models import (
    RecordingDay,
    RecordingFile,
    StorageDetails,
    parse_recording_days,
    parse_recording_files,
)


def test_storage_details_known_keys():
    s = StorageDetails.parse(
        {"pic": 3, "video": "12", "task": 1, "used": 1000, "total": 2000, "status": 0}
    )
    assert (s.pic, s.video, s.task, s.used, s.total, s.status) == (3, 12, 1, 1000, 2000, 0)
    assert s.raw["video"] == "12"  # raw payload preserved untouched


def test_storage_details_missing_fields_are_none():
    s = StorageDetails.parse({"status": 0})
    assert s.pic is None and s.total is None
    assert s.status == 0


def test_recording_days_from_strings():
    days = parse_recording_days({"dayNum": 2, "list": ["20260801", "20260802"], "status": 0})
    assert [d.day for d in days] == ["20260801", "20260802"]
    assert all(d.count is None for d in days)


def test_recording_days_from_dicts_with_count():
    days = parse_recording_days(
        {"list": [{"day": "20260801", "count": 5}, {"date": "20260802", "fileNum": 2}]}
    )
    assert days[0] == RecordingDay(day="20260801", count=5, raw={"day": "20260801", "count": 5})
    assert days[1].day == "20260802" and days[1].count == 2


def test_recording_days_skips_unparseable():
    days = parse_recording_days({"list": ["20260801", {}, 42, None]})
    assert [d.day for d in days] == ["20260801"]


def test_recording_days_empty_and_missing_list():
    assert parse_recording_days({"status": 0}) == []
    assert parse_recording_days({"list": None}) == []


def test_recording_files_parsing_and_day_fallback():
    files = parse_recording_files(
        {
            "list": [
                {"name": "a.mp4", "start": 1000, "end": 1030, "size": 999, "duration": 30},
                {"fileName": "b.mp4"},
            ]
        },
        day="20260801",
    )
    assert files[0] == RecordingFile(
        name="a.mp4",
        day="20260801",
        start=1000,
        end=1030,
        size=999,
        duration=30,
        raw=files[0].raw,
    )
    assert files[1].name == "b.mp4" and files[1].day == "20260801"


def test_recording_files_prefers_own_day_over_fallback():
    files = parse_recording_files({"list": [{"name": "a.mp4", "day": "20260731"}]}, day="20260801")
    assert files[0].day == "20260731"


def test_recording_files_bad_entries_dropped():
    files = parse_recording_files({"list": [{"noname": 1}, "x", {"path": "p.mp4"}]})
    assert [f.name for f in files] == ["p.mp4"]
