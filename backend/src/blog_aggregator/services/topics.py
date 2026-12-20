import hashlib
import tomllib
from dataclasses import dataclass
from pathlib import Path

RELEVANCE_FILE = Path(__file__).resolve().parents[1] / "prompts" / "relevance.toml"


class TopicFileError(Exception):
    pass


@dataclass(frozen=True)
class Topic:
    key: str
    name: str
    instructions: str
    prompt_hash: str

    @property
    def dimension(self) -> str:
        return f"relevance:{self.key}"


def prompt_hash(name: str, template: str) -> str:
    return hashlib.sha256(f"{name}\n{template}".encode()).hexdigest()[:12]


def load_topics(path: Path = RELEVANCE_FILE) -> list[Topic]:
    """Topics from the relevance prompt file, each with the shared template rendered in.

    The hash covers the rendered text, so editing one topic versions only that topic.
    """
    data = tomllib.loads(path.read_text())
    topics: list[Topic] = []
    for entry in data["topic"]:
        instructions = data["instructions"].format(**entry)
        dimension = f"relevance:{entry['key']}"
        topics.append(
            Topic(entry["key"], entry["name"], instructions, prompt_hash(dimension, instructions))
        )
    keys = [t.key for t in topics]
    if len(set(keys)) != len(keys):
        raise TopicFileError(f"duplicate topic keys in {path}")
    return topics
