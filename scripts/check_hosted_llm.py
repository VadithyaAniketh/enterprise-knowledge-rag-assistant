"""One non-confidential generation check after the user confirms an unbilled project."""

import argparse
import json
import sys

import httpx

from src.core.config import LLMSettings
from src.core.exceptions import GenerationError
from src.generation.providers import get_llm_provider


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-free-project", action="store_true", required=True)
    parser.add_argument("--model", default="gemini-3.5-flash-lite")
    args = parser.parse_args()
    settings = LLMSettings(
        provider="gemini", model=args.model,
        api_base="https://generativelanguage.googleapis.com/v1beta/openai",
    )
    if not settings.api_key:
        print("Set LLM_API_KEY in the checkout's gitignored .env, then rerun.")
        return 1
    try:
        # Read-only model discovery. Never put credentials into a URL or output.
        with httpx.Client(timeout=settings.timeout_seconds) as client:
            response = client.get(
                settings.api_base + "/models",
                headers={"Authorization": "Bearer " + settings.api_key},
            )
        if response.status_code != 200:
            print("Model discovery failed (HTTP " + str(response.status_code) + "). Check the key and free-project API access.")
            return 1
        available = {model["id"].removeprefix("models/") for model in response.json().get("data", [])}
        if args.model not in available:
            print("The requested model was not returned for this project. No generation request was made.")
            return 1
        # Exactly one POST, no automatic retries, no documents or private inputs.
        answer = get_llm_provider(settings).generate(
            [{"role": "user", "content": "Reply with the single word READY."}],
            max_tokens=64,
        )
        print(json.dumps({"model": args.model, "answer": answer.replace(settings.api_key, "[redacted]"),
                          "generation_requests": 1,
                          "free_project_confirmed_by_user": True}))
        return 0
    except GenerationError as error:
        print(error.message)
    except httpx.TimeoutException:
        print("Model discovery timed out; no automatic retry was made.")
    except httpx.RequestError:
        print("Cannot reach Gemini. Check DNS, proxy, firewall and internet access.")
    except Exception:
        print("Gemini returned an unexpected response; raw details were suppressed.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
