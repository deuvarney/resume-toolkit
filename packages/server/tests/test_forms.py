"""A read application form as Prepare shows it: saved answers only where they fit."""

import json

import pytest

from rtk_core.paths import Paths
from rtk_server import forms

BANK = """# Facts

## Work authorization
Status: approved
Seen as: "Are you legally authorized to work in the United States?"
Answer: Yes

## Sponsorship
Status: draft
Seen as: "Will you require sponsorship?"
Answer: No

## LinkedIn
Status: approved
Seen as: "LinkedIn profile"
Answer: https://example.com/in/jane
"""


def made(tmp_path, *labels):
    paths = Paths(home=tmp_path, repo=tmp_path)
    (tmp_path / "reference" / "answers").mkdir(parents=True)
    (tmp_path / "reference" / "answers" / "facts.md").write_text(BANK)
    folder = tmp_path / "jobs" / "applications" / "acme_1234567"
    folder.mkdir(parents=True)
    questions = [
        {"label": x, "required": i != 0, "section": "application", "options": []} for i, x in enumerate(labels)
    ]
    form = {"id": "1234567", "board": "acme", "platform": "greenhouse", "title": "Senior Engineer (Remote)",
            "url": "https://boards.example/acme/jobs/1234567", "questions": questions}  # fmt: skip
    (folder / "form.json").write_text(json.dumps(form))
    return paths


def test_answers_go_only_where_they_fit(tmp_path):
    paths = made(
        tmp_path,
        "Gender",
        "Are you legally authorized to work in the United States?",
        "Are you authorized to work in Canada?",
        "Will you require sponsorship?",
        "Email",
        "LinkedIn URL",
    )
    got = forms.find(paths, "https://boards.example/acme/jobs/1234567", "", "")
    by = {q["label"]: (q["state"], q["answer"]) for q in got["questions"]}
    assert by["Are you legally authorized to work in the United States?"] == ("ready", "Yes")
    assert by["Are you authorized to work in Canada?"] == ("check", "Yes")  # same topic, different question
    assert by["Will you require sponsorship?"] == ("check", "No")  # a draft
    assert by["Email"] == ("missing", "") and by["Gender"] == ("you", "")
    assert by["LinkedIn URL"][0] == "check"
    assert got["questions"][-1]["label"] == "Gender"  # required ones first


def test_a_form_is_found_by_company_and_title_and_not_otherwise(tmp_path):
    paths = made(tmp_path, "Email")
    assert forms.find(paths, "", "Acme, Inc.", "Senior Engineer")["found"]
    assert not forms.find(paths, "", "Acme", "Designer")["found"]
    assert not forms.find(paths, "https://elsewhere.example/9", "Globex", "Senior Engineer")["found"]


def test_the_card_is_compared_with_the_board():
    form = {"location": "New York, NY", "updated": "2026-12-01T10:00:00Z", "lines": ["Pay: $150,000 - $180,000 a year"]}
    card = {"location": "New York, NY, USA", "posted": "2026-12-05", "salary_low": "160000", "salary_high": "190000"}
    assert [r["verdict"] for r in forms.compare(card, form)] == ["same", "same", "same"]
    card = {"location": "Austin, TX", "posted": "2026-10-01", "salary_low": "90000", "salary_high": "100000"}
    assert [r["verdict"] for r in forms.compare(card, form)] == ["differs", "differs", "differs"]
    assert [r["verdict"] for r in forms.compare({}, {})] == ["unknown", "unknown", "unknown"]


def test_your_answer_is_saved_for_that_wording_and_your_own_questions_are_not(tmp_path):
    paths = made(tmp_path, "Email", "Gender", "Will you require sponsorship?")
    ids = {"url": "https://boards.example/acme/jobs/1234567"}
    forms.save_answer(paths, {**ids, "label": "Email", "answer": "jane@example.com"})
    forms.save_answer(paths, {**ids, "label": "Will you require sponsorship?", "answer": "No, never."})
    got = {q["label"]: (q["state"], q["answer"]) for q in forms.find(paths, ids["url"], "", "")["questions"]}
    assert got["Email"] == ("ready", "jane@example.com")
    assert got["Will you require sponsorship?"] == ("ready", "No, never.")
    bank = (tmp_path / "reference" / "answers" / "facts.md").read_text()
    assert bank.count("## Sponsorship") == 1 and "## LinkedIn" in bank  # edited in place, the rest kept
    assert list((tmp_path / "reference" / "answers").glob("facts.md.bak-*"))
    for label, text in (("Gender", "x"), ("Email", "## Another"), ("Not asked", "x")):
        with pytest.raises(forms.Refused):
            forms.save_answer(paths, {**ids, "label": label, "answer": text})


def test_a_choice_this_form_does_not_offer_is_to_be_checked(tmp_path):
    paths = made(tmp_path, "Email")
    question = {"label": "Are you legally authorized to work in the United States?", "options": ["I am", "I am not"]}
    got = forms.answer(question, paths.reference / "answers")
    assert got["state"] == "check" and "choices" in got["note"]


def test_links_are_kept_beside_the_form(tmp_path):
    paths = made(tmp_path, "Email")
    ids = {"url": "https://boards.example/acme/jobs/1234567"}
    links = [{"label": "Board", "url": "https://jobs.example/9"}, {"label": "Bad", "url": "javascript:alert(1)"}]
    forms.keep_links(paths, {**ids, "links": links})
    assert forms.find(paths, ids["url"], "", "")["links"] == [{"label": "Board", "url": "https://jobs.example/9"}]


@pytest.mark.parametrize("answer", ["x\r## Email", "x\rStatus: used", "x\r\nSeen as: y"])
def test_an_answer_cannot_add_lines_to_the_bank_with_a_carriage_return(tmp_path, answer):
    paths = made(tmp_path, "Email")
    ids = {"url": "https://boards.example/acme/jobs/1234567"}
    with pytest.raises(forms.Refused):
        forms.save_answer(paths, {**ids, "label": "Email", "answer": answer})
