"""Results page (viewer.html) in headless Chrome, with made-up jobs. See conftest.py."""

import pytest

pytestmark = pytest.mark.slow

DAY = "2026-01-05"


def test_renders_cards_sorted_by_score(run_page, job):
    got = run_page(
        {
            DAY: [
                job(id="a", title="Frontend Engineer", score=50),
                job(id="b", title="Staff Engineer", company="Globex", score=80),
            ]
        },
        "return {ids: T.ids(), titles: T.texts('#main .card.job h3')};",
    )
    assert got["ids"] == ["b", "a"]
    assert got["titles"] == ["Staff Engineer", "Frontend Engineer"]


def test_keyboard_marks_applied_and_queues_a_log_row(run_page, job):
    got = run_page(
        {DAY: [job(id="a", title="Staff Engineer", salary_low=150000, salary_high=180000, salary="$150K-$180K")]},
        """
        T.key("j"); T.key("a");
        await T.wait(() => T.ls("jobwatch.marks") && T.ls("jobwatch.marks").a);
        return {mark: T.ls("jobwatch.marks").a.mark, count: T.text("#logcount")};
        """,
    )
    assert got == {"mark": "applied", "count": "1"}


def test_seeded_storage_is_read_before_the_page_starts(run_page, job):
    got = run_page(
        {DAY: [job(id="a"), job(id="b", title="Other")]},
        "return T.$$('#main .card.job.mark-skip').map(el => el.dataset.id);",
        before=f'localStorage.setItem("jobwatch.marks", JSON.stringify({{b: {{mark: "skip", day: "{DAY}"}}}}));',
    )
    assert got == ["b"]


def test_feed_text_cannot_start_a_spreadsheet_formula_in_the_log(run_page, job):
    got = run_page(
        {"2026-03-02": [job(id="a")]},
        "return csvRow({company: '=HYPERLINK(\"x\")', title: ' @SUM(1) Engineer', at: '2026-03-02'});",
    )
    assert got.startswith('"HYPERLINK(""x"")",SUM(1) Engineer,')
