import json
import shutil

import popia_gate
from pw_common import DATA_DIR


def run(path):
    return popia_gate.main(["popia_gate.py", str(path)])


def edit(data_copy, fn):
    p = data_copy / "sources.json"
    doc = json.loads(p.read_text())
    fn(doc)
    p.write_text(json.dumps(doc))
    return data_copy


def test_committed_data_passes():
    assert popia_gate.check_tree(DATA_DIR) == []
    assert run(DATA_DIR) == 0


def test_missing_dir_fails(tmp_path):
    assert run(tmp_path / "nope") == 1


def test_empty_dir_fails(tmp_path):
    d = tmp_path / "data"
    d.mkdir()
    assert run(d) == 1


def test_empty_sources_file_fails(data_copy):
    (data_copy / "sources.json").write_text("")
    assert run(data_copy) == 1


def test_invalid_json_fails(data_copy):
    (data_copy / "sources.json").write_text("{")
    assert run(data_copy) == 1


def test_empty_sources_list_fails(data_copy):
    assert run(edit(data_copy, lambda d: d.__setitem__("sources", []))) == 1


def test_missing_sources_json_fails(data_copy):
    (data_copy / "sources.json").unlink()
    (data_copy / "other.csv").write_text("a,b\n1,2\n")
    assert run(data_copy) == 1


def test_unexpected_field_fails(data_copy):
    assert run(edit(data_copy, lambda d: d["sources"][0].__setitem__("officer", "x"))) == 1


def test_unreviewed_json_fails(data_copy):
    (data_copy / "people.json").write_text("{}")
    assert run(data_copy) == 1


def test_unreviewed_file_type_fails(data_copy):
    (data_copy / "annexure.xlsx").write_bytes(b"PK")
    assert run(data_copy) == 1


def test_csv_without_allowlist_fails(data_copy):
    (data_copy / "fleet.csv").write_text("province,count\nGauteng,1\n")
    assert run(data_copy) == 1


def set_note(text):
    return lambda d: d["sources"][0].__setitem__("notes", text)


def test_identity_number_fails(data_copy):
    assert run(edit(data_copy, set_note("ID 8001015009087 on file"))) == 1


def test_phone_fails(data_copy):
    assert run(edit(data_copy, set_note("call 082 123 4567"))) == 1
    assert run(edit(data_copy, set_note("call +27 82 123 4567"))) == 1


def test_email_fails(data_copy):
    assert run(edit(data_copy, set_note("write to someone@example.org"))) == 1


def test_encoded_email_fails(data_copy):
    assert run(edit(data_copy, set_note("write to someone&#64;example.org"))) == 1


def test_privacy_contact_is_allowed(data_copy):
    assert run(edit(data_copy, set_note("Corrections go to privacy@grokforum.site."))) == 0


def test_vehicle_plate_fails(data_copy):
    for plate in ("ABC 123 GP", "CA 123-456", "BX 12 CD GP", "ND 456 789"):
        assert run(edit(data_copy, set_note(f"vehicle {plate} listed"))) == 1, plate


def test_internal_path_fails(data_copy):
    for p in ("/" + "workspace/x", "/" + "home/box/y", "file:" + "///etc/hosts"):
        assert run(edit(data_copy, set_note(f"saved at {p}"))) == 1, p


def test_internal_name_in_data_fails(data_copy, monkeypatch, tmp_path):
    import hashlib
    banned = tmp_path / "banned.txt"
    banned.write_text(hashlib.sha256(b"secretname").hexdigest() + "\n")
    monkeypatch.setattr(popia_gate, "load_banned_hashes", lambda: {banned.read_text().strip()})
    assert run(edit(data_copy, set_note("drafted by SecretName"))) == 1


def test_missing_banned_list_fails_closed(monkeypatch):
    def boom():
        raise FileNotFoundError("missing")
    monkeypatch.setattr(popia_gate, "load_banned_hashes", boom)
    assert run(DATA_DIR) == 1


def test_question_numbers_and_dates_do_not_trip_patterns():
    from pw_common import personal_info_findings
    for text in ("NW2490, 13 Aug 2026", "42,648 vehicles", "2026-12-09", "RNW4070-2026-08-27"):
        assert personal_info_findings(text, "t") == [], text
