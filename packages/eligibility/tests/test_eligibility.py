"""rtk-eligibility with a made-up profile (home states OR + NM, commute area around
Portland). The real profile in reference/ is private and never used here."""

import pytest

from rtk_eligibility import rules as el


@pytest.fixture(scope="module")
def profile(tmp_path_factory):
    p = tmp_path_factory.mktemp("profile") / "applicant-profile.toml"
    p.write_text(
        '[location]\nhome_states = ["OR", "NM"]\nwilling_to_relocate = false\n'
        'commute_area = ["Portland, OR", "Salem, OR", "Beaverton"]\n'
    )
    return el.load_profile(p)


def verdict(profile, line, workplace="", location="", title=""):
    r = el.check([line], profile, workplace, location, title)
    return r["verdict"], r["ok_states"]


@pytest.mark.parametrize(
    "line, expected",
    [
        # hiring lists
        ("We are currently only able to hire in California, Texas, and New York.", ("excluded", [])),
        ("We are able to hire in Oregon, New Mexico, Texas and Ohio.", ("ok", ["NM", "OR"])),
        # deny lists
        ("We can hire remote employees in all US states except Oregon.", ("limited", ["NM"])),
        # no limits
        ("This is a fully remote role within the United States.", ("none", ["NM", "OR"])),
        # legal notices list states for pay reasons, not hiring ones
        (
            "Pay transparency: the range for candidates in California, Colorado and New York is $150K-$200K.",
            ("none", ["NM", "OR"]),
        ),
        # office days
        ("This is a hybrid role requiring 3 days a week in our Austin, TX office.", ("excluded", ["NM", "OR"])),
        ("This is a hybrid role requiring 3 days a week in our Portland, OR office.", ("warn", ["NM", "OR"])),
    ],
)
def test_posting_sentences(profile, line, expected):
    assert verdict(profile, line) == expected


@pytest.mark.parametrize(
    "workplace, location, expected",
    [
        ("Hybrid", "Austin, TX, USA", "excluded"),
        ("Hybrid", "Portland, OR, USA", "warn"),  # in the commute area
        ("Remote", "Austin, TX, USA", "none"),
        ("In-Office or Remote", "Austin, TX, USA", "none"),
    ],
)
def test_built_in_workplace_field(profile, workplace, location, expected):
    assert verdict(profile, "Great team, interesting work.", workplace, location)[0] == expected


def test_local_only_title(profile):
    assert verdict(profile, "Great team.", title="Software Engineer (Austin local candidates only)")[0] == "excluded"


@pytest.mark.parametrize(
    "line, expected",
    [
        # "open to candidates in <states>" is a hiring list (fixed 2026-12-16)
        ("This role is open to remote candidates in Oregon, Texas and Washington.", ("limited", ["OR"])),
        ("This role is open to candidates in Texas and Ohio.", ("excluded", [])),
        # ...but not when it names no states, or says anywhere
        ("We are open to candidates in all time zones.", ("none", ["NM", "OR"])),
        ("This role is open to remote candidates anywhere in the US.", ("none", ["NM", "OR"])),
    ],
)
def test_open_to_candidates_in(profile, line, expected):
    assert verdict(profile, line) == expected


@pytest.mark.parametrize(
    "line, expected",
    [
        # A required home in another state rejects (the profile won't relocate)...
        ("You must be based in Texas.", ("excluded", [])),
        ("Candidates must reside in Texas or Ohio.", ("excluded", [])),
        ("You must be based in Oregon.", ("limited", ["OR"])),
        # ...a soft one only warns.
        ("This role is based in Austin, Texas.", ("warn", ["NM", "OR"])),
    ],
)
def test_required_vs_soft_based_in(profile, line, expected):
    assert verdict(profile, line) == expected


def test_classify_allow_and_deny():
    assert el.classify("We hire in Texas and Ohio, but not in Oregon.") == ({"OH", "TX"}, {"OR"})


def test_states_in_tells_dc_from_washington_state():
    assert [c for _, c in el.states_in("Washington, D.C. and Washington state, plus New Mexico")] == ["DC", "WA", "NM"]


def test_profile_rejects_unknown_state(tmp_path):
    p = tmp_path / "bad.toml"
    p.write_text('[location]\nhome_states = ["ZZ"]\n')
    with pytest.raises(SystemExit):
        el.load_profile(p)


# ------------------------------------------------------------------ the plugin
def test_plugin_rejects_and_warns(tmp_path, profile):
    from rtk_core.api import empty_check
    from rtk_core.testing import sandbox
    from rtk_eligibility import Eligibility

    ctx = sandbox(tmp_path)
    (ctx.paths.home / "reference").mkdir()
    (ctx.paths.home / "reference" / "applicant-profile.toml").write_text(
        '[location]\nhome_states = ["OR", "NM"]\ncommute_area = ["Portland, OR"]\n'
    )
    plug = Eligibility(ctx, {})
    job = {"title": "x", "workplace": "", "location": "", "check": empty_check()}
    plug.check(job, ["We are currently only able to hire in California, Texas, and New York."])
    assert job["check"]["blockers"][0][0] == ["Location"] and job["eligibility"]["verdict"] == "excluded"
    soft = {"title": "x", "workplace": "", "location": "", "check": empty_check()}
    Eligibility(ctx, {"reject_excluded": False}).check(soft, ["We are only able to hire in Texas."])
    assert soft["check"]["blockers"] == []


def test_plugin_without_profile_skips(tmp_path):
    from rtk_core.api import empty_check
    from rtk_core.testing import sandbox
    from rtk_eligibility import Eligibility

    job = {"title": "x", "check": empty_check()}
    Eligibility(sandbox(tmp_path), {}).check(job, ["We only hire in Texas."])
    assert job["check"] == empty_check() and "eligibility" not in job
