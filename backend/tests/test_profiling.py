from types import SimpleNamespace

from app.engine.skills import SKILLS
from app.profiling.base import ProfileInput
from app.profiling.keywords import KeywordProfiler
from app.profiling.llm import ClaudeProfiler

kw = KeywordProfiler()


def test_keywords_pick_up_skills_and_stats():
    p = kw.analyze(ProfileInput(bio="She hunts with a bow and arrows in the forest and is very quiet."))
    assert {"archery", "hunting", "camouflage", "foraging"} <= set(p.skills)
    assert p.stats["stealth"] >= 6 and p.stats["survival"] >= 6


def test_negation():
    p = kw.analyze(ProfileInput(bio="He can't swim and has never been in a fight."))
    assert "swimming" not in p.skills and "fighting" not in p.skills
    assert p.stats["strength"] <= 5


def test_age_matters():
    bio = "An ordinary person from the city."
    child = kw.analyze(ProfileInput(bio=bio, age=8)).stats
    adult = kw.analyze(ProfileInput(bio=bio, age=25)).stats
    elder = kw.analyze(ProfileInput(bio=bio, age=80)).stats
    assert child["strength"] < adult["strength"] and elder["agility"] < adult["agility"]


def test_same_bio_same_profile_and_bounds():
    bio = "Strong strong boxer, wrestler, soldier, army, MMA fighter, lifts weights at the gym."
    a, b = kw.analyze(ProfileInput(bio=bio)), kw.analyze(ProfileInput(bio=bio))
    assert a.stats == b.stats
    assert all(1 <= v <= 10 for v in a.stats.values())


class FakeClient:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls = result, error, []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return SimpleNamespace(content=[SimpleNamespace(type="tool_use", input=self.result)])


def test_llm_profiler_normalizes_output():
    fake = FakeClient(result={
        "stats": {"strength": 14, "agility": 7, "intelligence": 0, "charisma": 5, "survival": 6, "stealth": 4},
        "skills": ["swimming", "time_travel"],
        "notes": ["Плаває з дитинства"],
    })
    p = ClaudeProfiler(api_key="x", model="m", client=fake).analyze(ProfileInput(bio="Плавець", age=20))
    assert p.source == "claude" and p.stats["strength"] == 10 and p.stats["intelligence"] == 1
    assert p.skills == ["swimming"]  # unknown skill dropped
    call = fake.calls[0]
    assert call["tool_choice"] == {"type": "tool", "name": "save_profile"}
    assert set(call["tools"][0]["input_schema"]["properties"]["skills"]["items"]["enum"]) == set(SKILLS)


def test_llm_profiler_falls_back_on_error():
    fake = FakeClient(error=RuntimeError("API down"))
    p = ClaudeProfiler(api_key="x", model="m", client=fake).analyze(ProfileInput(bio="Expert archer"))
    assert p.source == "keywords" and "archery" in p.skills and "unavailable" in p.notes[0]
