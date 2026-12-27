"""data/forms.js and "questions ready" on cards (#67): forms read with `uv run ats fetch`."""

import json

from rtk_core.testing import sandbox
from rtk_outputs.viewer import Viewer, application_forms, match_form


def add_form(ctx, folder, form, questions=True, answers=False):
    d = ctx.paths.jobs / "applications" / folder
    d.mkdir(parents=True)
    (d / "form.json").write_text(json.dumps(form))
    if questions:
        (d / "questions.md").write_text("# Questions\n")
    if answers:
        (d / "answers.md").write_text("# Answers\n")


GH = {
    "platform": "greenhouse",
    "board": "acme",
    "id": "4552409009",
    "title": "Engineer",
    "url": "https://boards.example.com/acme/jobs/4552409009",
    "questions": [{"label": "Why us?"}, {"label": "LinkedIn"}],
}
ASHBY = {
    "platform": "ashby",
    "board": "globex",
    "id": "846782b9-3eb9-4350-9dcf-d0363dc2cd67",
    "title": "Staff",
    "url": "https://jobs.example.com/globex/846782b9-3eb9-4350-9dcf-d0363dc2cd67",
    "questions": [],
}


def test_index_lists_fetched_forms_with_relative_paths(tmp_path):
    ctx = sandbox(tmp_path)
    add_form(ctx, "acme_45524090", GH)
    add_form(ctx, "globex_846782b9", ASHBY, answers=True)
    (ctx.paths.jobs / "applications" / "broken_1").mkdir()
    (ctx.paths.jobs / "applications" / "broken_1" / "form.json").write_text("{not json")
    forms = {f["dir"]: f for f in application_forms(ctx)}
    assert set(forms) == {"applications/acme_45524090", "applications/globex_846782b9"}
    assert forms["applications/acme_45524090"]["questions"] == "applications/acme_45524090/questions.md"
    assert forms["applications/acme_45524090"]["answers"] == "" and forms["applications/acme_45524090"]["count"] == 2
    assert forms["applications/globex_846782b9"]["answers"] == "applications/globex_846782b9/answers.md"
    (tmp_path / "empty").mkdir()
    assert application_forms(sandbox(tmp_path / "empty")) == []  # no applications folder: nothing, no error


def test_cards_match_by_url_or_job_id_only():
    forms = [
        {"url": GH["url"], "id": GH["id"], "dir": "a"},
        {"url": ASHBY["url"], "id": ASHBY["id"], "dir": "b"},
        {"url": "https://x.example.com/j/77", "id": "77", "dir": "short"},
    ]
    assert match_form({"url": "https://www.boards.example.com/acme/jobs/4552409009/?src=x"}, forms)["dir"] == "a"
    assert (
        match_form(
            {
                "url": "https://a-listing.example.com/job/1",
                "apply_url": "https://other.example.com/acme/jobs/4552409009",
            },
            forms,
        )["dir"]
        == "a"
    )
    assert match_form({"id": "ashby:globex:846782b9-3eb9-4350-9dcf-d0363dc2cd67", "url": ""}, forms)["dir"] == "b"
    assert match_form({"url": ASHBY["url"] + "/application"}, forms)["dir"] == "b"  # the apply page of the posting
    assert match_form({"url": "https://listing.example.com/job/77"}, forms) is None  # a short ID never matches alone
    assert match_form({"url": "https://boards.example.com/acme/jobs/45524090091"}, forms) is None  # not a whole segment


def test_publish_writes_forms_js_and_tags_matching_cards(tmp_path):
    ctx = sandbox(tmp_path)
    add_form(ctx, "acme_45524090", GH, answers=True)
    views = [
        {"id": "1", "status": "match", "url": "https://listing.example.com/1", "apply_url": GH["url"]},
        {"id": "2", "status": "match", "url": "https://listing.example.com/2"},
    ]
    Viewer(ctx, {}).publish("2026-01-05", "2026-01-05", {"runs": []}, views, None)
    data = ctx.paths.jobs / "data"
    forms = json.loads((data / "forms.js").read_text().split("JOBWATCH.forms = ", 1)[1].rstrip(";\n"))
    assert [f["dir"] for f in forms] == ["applications/acme_45524090"]
    day = json.loads((data / "2026-01-05.js").read_text().split('JOBWATCH["2026-01-05"] = ', 1)[1].rstrip(";\n"))
    cards = {c["id"]: c for c in day["jobs"]}
    assert cards["1"]["forms"] == {
        "dir": "applications/acme_45524090",
        "questions": "applications/acme_45524090/questions.md",
        "answers": "applications/acme_45524090/answers.md",
        "count": 2,
    }
    assert "forms" not in cards["2"]
