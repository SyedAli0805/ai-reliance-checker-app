import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "prepare_dataset.py"
spec = importlib.util.spec_from_file_location("prepare_dataset", SCRIPT)
prep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prep)


def test_refang_and_link_extraction():
    body = "Go to https://nebulon[.]com/a/b. or hrportal.nebulon[.]com, thanks"
    assert prep.extract_links(body) == [
        "https://nebulon.com/a/b",
        "hrportal.nebulon.com",
    ]


def test_clean_body_moves_attachment_and_normalises():
    body, attachments = prep.clean_body(
        "Hi,  \r\nSee nebulon[.]com\r\nAttachment: a.pdf.zip"
    )
    assert body == "Hi,\nSee nebulon.com"
    assert attachments == ["a.pdf.zip"]


@pytest.fixture(scope="module")
def result():
    if not prep.DEFAULT_SRC.exists():
        pytest.skip("dataset/final_email_dataset.csv not present")
    return prep.prepare(prep.DEFAULT_SRC)


def test_counts(result):
    counts = result["meta"]["counts"]
    assert counts["emails"] == 145
    assert (counts["phish"], counts["legit"]) == (69, 76)
    assert counts["complete_pairs"] == 61
    assert [r["id"] for r in result["meta"]["removed"]] == ["legit81"]


def test_emails_are_clean(result):
    emails = result["emails"]
    assert len({e["id"] for e in emails}) == len(emails)
    for e in emails:
        assert "[.]" not in e["body"]
        assert "Attachment:" not in e["body"]
        assert "\r" not in e["body"]
        assert e["subject"] and e["body"] and e["sender"] and e["recipient"]
        assert e["total_signals"] == sum(e["cues"].values())


def test_difficulty_equal_thirds_within_label(result):
    emails = result["emails"]
    for label, sizes in (("phish", [23, 23, 23]), ("legit", [25, 25, 26])):
        group = [e for e in emails if e["label"] == label]
        counts = [
            sum(e["difficulty"] == b for e in group) for b in prep.DIFFICULTY_BANDS
        ]
        assert counts == sizes
        # every easy email is at least as accurate as every medium, medium >= hard
        acc = {
            b: [
                e["human_baseline"]["mean_accuracy"]
                for e in group
                if e["difficulty"] == b
            ]
            for b in prep.DIFFICULTY_BANDS
        }
        assert min(acc["easy"]) >= max(acc["medium"])
        assert min(acc["medium"]) >= max(acc["hard"])


def test_pairs_share_theme(result):
    pairs = {}
    for e in result["emails"]:
        if e["has_pair"]:
            pairs.setdefault(e["pair_id"], []).append(e)
    for members in pairs.values():
        assert sorted(m["label"] for m in members) == ["legit", "phish"]
        assert members[0]["theme"] == members[1]["theme"]
