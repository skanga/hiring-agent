import importlib
import json

import pytest

from models import (
    BonusPoints,
    CategoryScore,
    Deductions,
    EvaluationData,
    Scores,
)


def make_evaluation():
    return EvaluationData(
        scores=Scores(
            open_source=CategoryScore(score=40, max=35, evidence="os"),
            self_projects=CategoryScore(score=20, max=30, evidence="self"),
            production=CategoryScore(score=30, max=25, evidence="prod"),
            technical_skills=CategoryScore(score=9, max=10, evidence="tech"),
        ),
        bonus_points=BonusPoints(total=10, breakdown="bonus"),
        deductions=Deductions(total=4, reasons="deduct"),
        key_strengths=["strength"],
        areas_for_improvement=["improve"],
    )


def test_extract_json_from_response_accepts_common_llm_wrappers():
    from llm_utils import extract_json_from_response

    cases = [
        ('```JSON\n{"ok": true}\n```', {"ok": True}),
        ('prefix\n```json\n[{"ok": true}]\n```', [{"ok": True}]),
        ('<think>hidden</think>\n{"ok": true}\nextra', {"ok": True}),
    ]

    for raw, expected in cases:
        assert json.loads(extract_json_from_response(raw)) == expected


def test_provider_env_override_selects_gemini(monkeypatch):
    import llm_utils

    class FakeOllama:
        pass

    class FakeGemini:
        def __init__(self, api_key):
            self.api_key = api_key

    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setattr(llm_utils, "GEMINI_API_KEY", "key")
    monkeypatch.setattr(llm_utils, "OllamaProvider", FakeOllama)
    monkeypatch.setattr(llm_utils, "GeminiProvider", FakeGemini)

    provider = llm_utils.initialize_llm_provider("gemma3:4b")

    assert isinstance(provider, FakeGemini)
    assert provider.api_key == "key"


def test_csv_reads_nested_github_profile_and_uses_capped_total():
    from transform import transform_evaluation_response

    row = transform_evaluation_response(
        github_data={
            "profile": {
                "public_repos": 12,
                "followers": 3,
                "following": 4,
                "created_at": "2024-01-01",
                "bio": "builder",
            }
        },
        evaluation=make_evaluation(),
    )

    assert row["github_repos"] == 12
    assert row["github_followers"] == 3
    assert row["github_following"] == 4
    assert row["total_score"] == 95
    assert row["total_max"] == 100


def test_calculate_total_score_caps_categories_bonus_and_deductions():
    from transform import calculate_total_score

    assert calculate_total_score(make_evaluation()) == (95, 100)


def test_github_filters_low_commit_projects_before_llm(monkeypatch):
    import github

    called = False

    class FakeProvider:
        def chat(self, **kwargs):
            nonlocal called
            called = True
            return {"message": {"content": "[]"}}

    monkeypatch.setattr(github, "initialize_llm_provider", lambda model: FakeProvider())

    selected = github.generate_projects_json(
        [
            {"name": "tiny", "author_commit_count": 3},
            {"name": "zero", "author_commit_count": 0},
        ]
    )

    assert selected == []
    assert called is False


def test_github_username_parsing_strips_tabs_and_paths():
    from github import extract_github_username

    assert extract_github_username(" https://github.com/octocat?tab=repositories ") == "octocat"
    assert extract_github_username("@octocat") == "octocat"


def test_development_mode_defaults_off(monkeypatch):
    monkeypatch.delenv("DEVELOPMENT_MODE", raising=False)
    import config

    importlib.reload(config)

    assert config.DEVELOPMENT_MODE is False
