"""All local model discovery and inference use the Ollama HTTP API."""

import re
import requests
from pydantic import ValidationError

DEFAULT_OLLAMA_URL = "http://localhost:11434/api/chat"
DEFAULT_MODEL_NAME = "tinyllama:latest"


class AIUnavailable(RuntimeError):
    pass


class OllamaProvider:
    model_name = DEFAULT_MODEL_NAME

    def status(self):
        try:
            response = requests.get(
                DEFAULT_OLLAMA_URL.replace("/chat", "/tags"), timeout=(2, 4)
            )
            response.raise_for_status()
            present = any(
                m.get("name") == self.model_name for m in response.json()["models"]
            )
            return (
                True,
                present,
                None if present else f"Model {self.model_name} is missing.",
            )
        except (requests.RequestException, ValueError, KeyError) as exc:
            return False, False, f"Ollama discovery failed: {exc}"

    def generate_chat(self, messages, schema=None, validate=None):
        payload = {
            "model": self.model_name,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": 0.1,
                "seed": 42,
                "num_ctx": 2048,
                "num_predict": 1100 if schema else 200,
            },
        }
        if schema:
            payload["format"] = schema.model_json_schema()
        for attempt in range(2 if schema or validate else 1):
            try:
                response = requests.post(
                    DEFAULT_OLLAMA_URL, json=payload, timeout=(3, 80)
                )
                response.raise_for_status()
                content = response.json()["message"]["content"].strip()
            except (
                requests.RequestException,
                ValueError,
                AttributeError,
                KeyError,
            ) as exc:
                raise AIUnavailable(f"Ollama {self.model_name}: {exc}") from exc
            try:
                if not schema:
                    if not content:
                        raise AIUnavailable("Ollama returned an empty answer.")
                    if validate:
                        validate(content)
                    return content
                result = schema.model_validate_json(content)
                if re.search(
                    r"\b(?:clean compilation|clean build|\d+(?:\.\d+)?\s*(?:%|bytes?\b))",
                    content,
                    re.I,
                ):
                    raise ValueError("Unmeasured quantitative or compilation claim")
                if validate:
                    validate(result)
                return result
            except (ValidationError, ValueError) as exc:
                if attempt:
                    raise AIUnavailable(
                        "TinyLlama returned invalid evidence after two attempts."
                    ) from exc
                payload["messages"] = messages + [
                    {
                        "role": "user",
                        "content": "Revise your answer using the supplied evidence. Validation feedback: "
                        + str(exc)[:240],
                    }
                ]
