"""Stage 1: floor plan image -> cleaned wall drawing, using an image model.

Input:  any floor plan image (furniture, labels, door swings and all).
Output: a redrawn image with only walls: black exterior, red interior,
        white everywhere else. The instructions are in prompts/clean.md.

This is the only stage that calls an AI model, and the only one that
costs money or needs an API key. Results are saved in a cache folder so
the same request is never paid for twice.

The model is reached through OpenRouter, a service that gives one API
for many models. To try a different model, add a line to MODELS.
"""
import base64
import hashlib
import io
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from PIL import Image

load_dotenv()  # reads OPENROUTER_API_KEY from a .env file if there is one

API_URL = "https://openrouter.ai/api/v1/chat/completions"
PROMPT_FILE = Path(__file__).parent.parent / "prompts" / "clean.md"
CACHE_DIR = Path(__file__).parent.parent / "cache"

# Short name -> OpenRouter model id.
MODELS = {
    "flash": "google/gemini-3.1-flash-image",
    "flash-lite": "google/gemini-3.1-flash-lite-image",
    "pro": "google/gemini-3-pro-image",
}
DEFAULT_MODEL = "flash"


class CleanError(Exception):
    """The image model could not be reached or did not return an image."""


def clean(image_bytes: bytes, model: str = DEFAULT_MODEL, prompt: str | None = None) -> Image.Image:
    """Return the cleaned wall drawing for a floor plan image.

    Looks in the cache first. Only calls the model if this exact image,
    model and prompt have not been seen before.
    """
    if model not in MODELS:
        raise CleanError(f"Unknown model '{model}'. Choose from: {', '.join(MODELS)}")
    prompt = prompt or PROMPT_FILE.read_text(encoding="utf-8")

    cache_file = CACHE_DIR / f"{cache_key(image_bytes, model, prompt)}.png"
    if cache_file.exists():
        return Image.open(cache_file)

    cleaned_bytes = call_model(image_bytes, MODELS[model], prompt)
    CACHE_DIR.mkdir(exist_ok=True)
    cache_file.write_bytes(cleaned_bytes)
    return Image.open(io.BytesIO(cleaned_bytes))


def cache_key(image_bytes: bytes, model: str, prompt: str) -> str:
    """A short fingerprint of the request.

    The same image, model and prompt always give the same key. Change any
    one of the three and the key changes, so results are never mixed up.
    """
    fingerprint = hashlib.sha256()
    fingerprint.update(image_bytes)
    fingerprint.update(model.encode())
    fingerprint.update(prompt.encode())
    return fingerprint.hexdigest()[:16]


def call_model(image_bytes: bytes, model_id: str, prompt: str) -> bytes:
    """Send the image and the prompt to the model; return the new image's bytes."""
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise CleanError("OPENROUTER_API_KEY is not set. Put it in a .env file.")

    # Images travel inside the JSON request as text, in base64.
    image_as_text = base64.b64encode(image_bytes).decode()
    kind = Image.open(io.BytesIO(image_bytes)).format.lower()  # "png" or "jpeg"
    request = {
        "model": model_id,
        "modalities": ["image", "text"],  # ask for an image back
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/{kind};base64,{image_as_text}"},
                    },
                ],
            }
        ],
    }

    try:
        response = httpx.post(
            API_URL,
            json=request,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=180,
        )
    except httpx.HTTPError as error:
        raise CleanError(f"Could not reach OpenRouter: {error}") from error

    if response.status_code != 200:
        raise CleanError(f"OpenRouter returned {response.status_code}: {response.text[:300]}")
    return image_from_response(response.json())


def image_from_response(body: dict) -> bytes:
    """Pull the generated image out of the model's reply."""
    try:
        url = body["choices"][0]["message"]["images"][0]["image_url"]["url"]
    except (KeyError, IndexError, TypeError):
        raise CleanError("The model replied without an image.") from None

    # The image comes back as "data:image/png;base64,<the image as text>".
    if not url.startswith("data:") or "," not in url:
        raise CleanError("The model returned a link instead of image data.")
    return base64.b64decode(url.split(",", 1)[1])
