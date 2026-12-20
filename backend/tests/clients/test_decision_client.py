import json
from typing import Any

import httpx2 as httpx
import pytest
from openai import OpenAI
from pydantic import SecretStr

from blog_aggregator.clients.decisions import DecisionClient, DecisionError, decision_client
from blog_aggregator.config import Settings

QUESTIONS = {"agents": "It is about agents.", "evals": "It is about evals."}


def _client(handler: httpx.MockTransport) -> DecisionClient:
    openai = OpenAI(api_key="test", http_client=httpx.Client(transport=handler), max_retries=0)
    return DecisionClient(openai, model="gpt-6-luna")


def _decision(*answers: dict[str, Any]) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "answers": list(answers),
            "model": "gpt-6-luna",
            "usage": {
                "input_tokens": 10,
                "input_tokens_details": {"cache_write_tokens": 0, "cached_tokens": 0},
                "output_tokens": 0,
                "output_tokens_details": {"reasoning_tokens": 0},
                "total_tokens": 10,
            },
        },
    )


def test_sends_one_predicate_per_question_and_maps_answers_by_name() -> None:
    sent: dict[str, Any] = {}

    def handle(request: httpx.Request) -> httpx.Response:
        sent.update(json.loads(request.content))
        return _decision(
            {"type": "predicate", "name": "agents", "probability": 0.9},
            {"type": "predicate", "name": "evals", "probability": 0.1},
        )

    result = _client(httpx.MockTransport(handle)).predicates("An article", QUESTIONS)

    assert result == {"agents": 0.9, "evals": 0.1}
    assert sent["model"] == "gpt-6-luna"
    assert sent["input"] == "An article"
    assert sent["questions"] == [
        {"type": "predicate", "name": "agents", "instructions": "It is about agents."},
        {"type": "predicate", "name": "evals", "instructions": "It is about evals."},
    ]


def test_a_refused_question_is_left_out() -> None:
    response = _decision(
        {"type": "refusal", "name": "agents"},
        {"type": "predicate", "name": "evals", "probability": 0.2},
    )

    result = _client(httpx.MockTransport(lambda _: response)).predicates("x", QUESTIONS)

    assert result == {"evals": 0.2}


def test_an_api_error_raises_decision_error() -> None:
    client = _client(httpx.MockTransport(lambda _: httpx.Response(500, json={"error": {}})))

    with pytest.raises(DecisionError):
        client.predicates("x", QUESTIONS)


def test_from_settings_is_none_without_a_key(settings: Settings) -> None:
    assert decision_client(settings.model_copy(update={"openai_api_key": None})) is None


def test_from_settings_uses_the_configured_model(settings: Settings) -> None:
    configured = settings.model_copy(
        update={"openai_api_key": SecretStr("sk-test"), "decision_model": "gpt-x"}
    )

    client = decision_client(configured)

    assert client is not None
    assert client.model == "gpt-x"
