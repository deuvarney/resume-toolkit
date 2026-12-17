"""rtk-apply: question categories map to the right answer-bank files."""

import pytest

from rtk_apply.cli import categorize, norm


@pytest.mark.parametrize(
    "label, cat, file",
    [
        ("Will you now or in the future require sponsorship?", "Sponsorship", "facts.md"),
        ("Are you legally authorized to work in the United States?", "Work authorization", "facts.md"),
        ("Why do you want to work at Acme?", "Why this company", "why-company.md"),
        ("What is your gender?", "Demographic / EEO (you answer)", None),
        # an empty regex alternative once filed everything here as a contact field
        ("Total years building and shipping production software", "Experience / skills check", "open-questions.md"),
        ("Years of hands-on TypeScript and React in production", "Experience / skills check", "open-questions.md"),
        ("Which retail data experience do you have?", "Experience / skills check", "open-questions.md"),
        ("Describe the largest system you have architected.", "Experience story (role-specific)", "proudest-work.md"),
        ("What is your favorite color?", "Uncategorized (new bank category?)", None),
        ("LinkedIn Profile", "Contact / profile fields", "facts.md"),
    ],
)
def test_categorize(label, cat, file):
    assert categorize(label) == (cat, file)


def test_demographic_section_always_you_answer():
    assert categorize("Anything", "demographic") == ("Demographic / EEO (you answer)", None)


def test_norm_hides_company_names():
    # case-insensitive, so "to work at Acme Corp" folds whole (what the question catalog is built on)
    assert norm("Why do you want to work at Acme Corp?") == "why do you want <company>"
