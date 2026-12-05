import pytest

from rice_calibrate import load as L

from helpers import write


@pytest.mark.parametrize("raw,expected", [
    ("12,400", 12400.0), ("1.2k", 1200.0), ("$3m", 3e6), ("80%", 80.0), ("  7 ", 7.0), ("", None),
])
def test_parse_number(raw, expected):
    assert L.parse_number(raw) == expected


@pytest.mark.parametrize("raw", ["abc", "nan", "inf", "1..2"])
def test_parse_number_rejects_junk(raw):
    with pytest.raises(ValueError):
        L.parse_number(raw)


def test_impact_words_and_bools():
    assert L.parse_impact("Massive") == 3.0
    assert L.parse_impact("minimal") == 0.25
    assert L.parse_impact("0.5") == 0.5
    assert L.parse_bool("Yes") is True and L.parse_bool("missed") is False
    assert L.parse_bool("") is None
    with pytest.raises(ValueError):
        L.parse_bool("maybe")


def test_confidence_scale_is_decided_per_column():
    assert L.detect_confidence_scale(["80%", "0.5"]) == "percent"
    assert L.detect_confidence_scale(["0.5", "0.8", "1"]) == "unit"
    assert L.detect_confidence_scale(["5", "8", "10"]) == "ten"
    assert L.detect_confidence_scale(["50", "80", "100"]) == "percent"
    assert L.detect_confidence_scale(["8"], "percent") == "percent"
    assert L.parse_confidence("8", "ten") == pytest.approx(0.8)
    assert L.parse_confidence("80%", "unit") == pytest.approx(0.8)
    with pytest.raises(ValueError):
        L.parse_confidence("1.5", "unit")


def test_join_and_aliases(tmp_path):
    est = write(tmp_path, "e.csv", "Key,Feature,Owner,Squad,Reach,Impact,Conf,Effort\n"
                "A-1,Dark mode,Ana,Core,1000,2,80%,2\nA-2,SSO,Ben,Platform,500,1,50%,1\n")
    out = write(tmp_path, "o.csv", "ticket,reach,impact,effort,learning\nA-1,900,1,3,meh\n")
    ds = L.load(est, out)
    assert ds.method == "rice"
    a1, a2 = ds.forecasts
    assert (a1.name, a1.pm, a1.team) == ("Dark mode", "Ana", "Core")
    assert (a1.actual_reach, a1.actual_impact, a1.actual_effort) == (900, 1, 3)
    assert a1.notes == "meh"
    assert not a2.resolved


def test_semicolon_csv_and_combined_file(tmp_path):
    p = write(tmp_path, "c.csv", "id;impact;confidence;actual_impact;ease\nX;3;0.9;1;5\n")
    ds = L.load(p)
    assert ds.method == "ice"
    assert ds.forecasts[0].actual_impact == 1
    assert ds.forecasts[0].effort == 5


def test_bad_rows_become_warnings(tmp_path):
    est = write(tmp_path, "e.csv", "id,reach,impact,confidence,effort\nA,10,2,80%,1\nA,10,2,80%,1\n"
                "B,10,lots,80%,1\nC,-4,1,50%,1\nD,10,1,,1\n")
    out = write(tmp_path, "o.csv", "id,actual_impact\nZ,1\nA,1\nA,2\n")
    ds = L.load(est, out)
    assert [f.id for f in ds.forecasts] == ["A"]
    text = " ".join(ds.warnings)
    for needle in ("duplicate id A", "unreadable value", "negative value", "no impact or "
                   "confidence", "unknown id Z", "second outcome for A"):
        assert needle in text
    assert ds.forecasts[0].actual_impact == 1


def test_missing_columns_are_errors(tmp_path):
    with pytest.raises(L.InputError, match="no 'confidence' column"):
        L.load(write(tmp_path, "e.csv", "id,impact\nA,1\n"))
    est = write(tmp_path, "e2.csv", "id,impact,confidence\nA,1,50%\n")
    with pytest.raises(L.InputError, match="actual_impact"):
        L.load(est, write(tmp_path, "o.csv", "id,foo\nA,1\n"))
    with pytest.raises(L.InputError, match="no such file"):
        L.load(tmp_path / "missing.csv")


def test_size_and_row_caps(tmp_path, monkeypatch):
    p = write(tmp_path, "e.csv", "id,impact,confidence\n" + "A,1,50%\n" * 20)
    monkeypatch.setattr(L, "MAX_ROWS", 5)
    with pytest.raises(L.InputError, match="more than 5 rows"):
        L.load(p)
    monkeypatch.setattr(L, "MAX_BYTES", 10)
    with pytest.raises(L.InputError, match="larger than"):
        L.load(p)


def test_anonymize_in_order_of_appearance(tmp_path):
    p = write(tmp_path, "e.csv", "id,impact,confidence,pm\n1,1,50%,Zoe\n2,1,50%,Al\n3,1,50%,Zoe\n")
    ds = L.load(p)
    mapping = L.anonymize(ds)
    assert mapping == {"Zoe": "PM A", "Al": "PM B"}
    assert [f.pm for f in ds.forecasts] == ["PM A", "PM B", "PM A"]
