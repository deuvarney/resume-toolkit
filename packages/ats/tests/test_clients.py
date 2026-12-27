"""rtk-ats clients against canned feed responses (made-up companies)."""

import json

from rtk_ats import ashby_jobs, find_board, gh_job, gh_jobs, lever_jobs


class Http:
    def __init__(self, answers):
        self.answers, self.urls = answers, []

    def get(self, url, body=None, use_cache=True):
        self.urls.append(url)
        for key, (status, payload) in self.answers.items():
            if key in url:
                return status, payload if isinstance(payload, str) else json.dumps(payload)
        return 404, ""


def test_greenhouse_list_and_job():
    http = Http(
        {
            "/boards/acme/jobs/7": (
                200,
                {
                    "title": "Engineer",
                    "absolute_url": "https://a/7",
                    "content": "&lt;p&gt;Hi&lt;/p&gt;",
                    "location": {"name": "Remote"},
                    "offices": [{"name": "NYC", "location": "New York, NY"}, {"name": "Berlin"}],
                    "questions": [{"label": "Why us?", "required": True, "fields": [{"type": "textarea"}]}],
                },
            ),
            "/boards/acme/jobs": (200, {"jobs": [{"id": 7, "title": "Engineer", "location": {"name": "Remote"}}]}),
        }
    )
    assert gh_jobs(http, "acme")[0]["id"] == "7"
    job = gh_job(http, "acme", "7")
    assert job["lines"] == ["Hi"] and job["questions"][0]["type"] == "long text" and job["html"] == "<p>Hi</p>"
    assert job["locations"] == ["New York, NY", "Berlin"]  # the job's offices (#19)
    assert gh_jobs(http, "missing") is None


def test_ashby_and_lever_lists():
    http = Http(
        {
            "job-board/acme": (
                200,
                {
                    "jobs": [
                        {
                            "id": "a1",
                            "title": "Engineer",
                            "location": "NYC",
                            "isRemote": True,
                            "secondaryLocations": [{"location": "Toronto, Canada"}],
                        }
                    ]
                },
            ),
            "postings/acme": (
                200,
                [
                    {
                        "id": "l1",
                        "text": "Engineer",
                        "categories": {"location": "Remote", "allLocations": ["Remote", "London, UK"]},
                        "descriptionPlain": "Hi",
                        "lists": [],
                        "additionalPlain": "",
                    }
                ],
            ),
        }
    )
    assert ashby_jobs(http, "acme")[0]["location"] == "NYC (remote)"
    assert ashby_jobs(http, "acme")[0]["locations"] == ["NYC", "Toronto, Canada"]  # every place listed (#19)
    assert lever_jobs(http, "acme")[0]["title"] == "Engineer"
    assert lever_jobs(http, "acme")[0]["locations"] == ["Remote", "London, UK"]


def test_find_board_tries_platforms_and_slugs():
    http = Http({"postings/acme-widgets?": (200, [{"id": "l1", "text": "Engineer", "categories": {}, "lists": []}])})
    platform, slug, jobs = find_board(http, "Acme Widgets, Inc.")  # legal suffix dropped, then joined/hyphenated
    assert (platform, slug, len(jobs)) == ("lever", "acme-widgets", 1)
    assert any("greenhouse" in u for u in http.urls)


def test_posting_dates_come_from_first_publication():
    gh = {
        "id": 7,
        "title": "Engineer",
        "location": {"name": "Remote"},
        "first_published": "2026-01-02T10:00:00-05:00",
        "updated_at": "2026-01-20T10:00:00-05:00",  # an edit, not a new posting
    }
    edited_only = {"id": 8, "title": "Designer", "updated_at": "2026-01-21T09:00:00-05:00"}
    http = Http(
        {
            "/boards/acme/jobs": (200, {"jobs": [gh, edited_only]}),
            "job-board/acme": (
                200,
                {"jobs": [{"id": "a1", "title": "E", "publishedAt": "2026-01-03T20:55:28.312+00:00"}]},
            ),
            "postings/acme": (
                200,
                [{"id": "l1", "text": "E", "createdAt": 1767225600000, "lists": []}, {"id": "l2", "text": "F"}],
            ),
        }
    )
    assert [j["updated"] for j in gh_jobs(http, "acme")] == ["2026-01-02T10:00:00-05:00", "2026-01-21T09:00:00-05:00"]
    assert ashby_jobs(http, "acme")[0]["updated"] == "2026-01-03T20:55:28.312+00:00"
    assert [j["updated"] for j in lever_jobs(http, "acme")] == ["2026-01-01T00:00:00+00:00", ""]
