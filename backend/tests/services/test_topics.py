from pathlib import Path

import pytest

from blog_aggregator.services.topics import TopicFileError, load_topics, prompt_hash

TEMPLATE = 'instructions = "About {name}: {description}"\n'
AGENTS = '[[topic]]\nkey = "agents"\nname = "Agents"\ndescription = "building agents"\n'
EVALS = '[[topic]]\nkey = "evals"\nname = "Evals"\ndescription = "evaluating LLMs"\n'


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "relevance.toml"
    path.write_text(text)
    return path


def _hashes(path: Path) -> dict[str, str]:
    return {t.key: t.prompt_hash for t in load_topics(path)}


def test_renders_each_topic_into_its_own_instructions(tmp_path: Path) -> None:
    topics = load_topics(_write(tmp_path, TEMPLATE + AGENTS + EVALS))

    assert [(t.dimension, t.instructions) for t in topics] == [
        ("relevance:agents", "About Agents: building agents"),
        ("relevance:evals", "About Evals: evaluating LLMs"),
    ]


def test_editing_one_topic_changes_only_its_hash(tmp_path: Path) -> None:
    before = _hashes(_write(tmp_path, TEMPLATE + AGENTS + EVALS))
    after = _hashes(_write(tmp_path, TEMPLATE + AGENTS + EVALS.replace("evaluating", "judging")))

    assert after["agents"] == before["agents"]
    assert after["evals"] != before["evals"]


def test_editing_the_shared_template_changes_every_hash(tmp_path: Path) -> None:
    before = _hashes(_write(tmp_path, TEMPLATE + AGENTS + EVALS))
    after = _hashes(_write(tmp_path, TEMPLATE.replace("About", "Mainly about") + AGENTS + EVALS))

    assert all(after[k] != before[k] for k in before)


def test_hash_is_stable_and_short() -> None:
    assert prompt_hash("relevance:agents", "text") == prompt_hash("relevance:agents", "text")
    assert len(prompt_hash("relevance:agents", "text")) == 12
    assert prompt_hash("relevance:a", "text") != prompt_hash("relevance:b", "text")


def test_duplicate_topic_keys_fail_to_load(tmp_path: Path) -> None:
    with pytest.raises(TopicFileError):
        load_topics(_write(tmp_path, TEMPLATE + AGENTS + AGENTS))


def test_the_shipped_topics_file_loads() -> None:
    assert {t.key for t in load_topics()} == {"agent_building", "llm_evals", "agentic_sdlc"}
