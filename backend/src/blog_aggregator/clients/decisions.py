import openai
from openai import OpenAI


class DecisionError(Exception):
    pass


class DecisionClient:
    """Typed yes/no judgments via OpenAI's Decisions API."""

    def __init__(self, client: OpenAI, model: str) -> None:
        self._client = client
        self.model = model

    def predicates(self, text: str, questions: dict[str, str]) -> dict[str, float]:
        """Probability (0-1) that each question's statement holds for `text`, keyed by question name.

        A question the model refuses is left out; the others still count.
        """
        try:
            decision = self._client.decisions.create(
                model=self.model,
                input=text,
                questions=[
                    {"type": "predicate", "name": name, "instructions": instructions}
                    for name, instructions in questions.items()
                ],
            )
        except openai.OpenAIError as e:
            raise DecisionError(str(e)) from e
        return {
            a.name: a.probability
            for a in decision.answers
            if a.type == "predicate" and a.name is not None
        }

    def close(self) -> None:
        self._client.close()
