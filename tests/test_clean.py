"""These tests never call the real model. `call_model` is swapped for a fake."""
import base64
import io

import pytest
from PIL import Image

from tracer import clean as clean_module
from tracer.clean import CleanError, cache_key, clean, image_from_response


def png_bytes(colour: str = "white") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (4, 4), colour).save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture
def fake_model(monkeypatch, tmp_path):
    """Replace the real model call with one that just counts how often it runs."""
    calls = []

    def fake_call(image_bytes, model_id, prompt):
        calls.append((model_id, prompt))
        return png_bytes("black")

    monkeypatch.setattr(clean_module, "call_model", fake_call)
    monkeypatch.setattr(clean_module, "CACHE_DIR", tmp_path / "cache")
    return calls


# ---- cache ----

def test_same_request_twice_calls_the_model_once(fake_model):
    plan = png_bytes()
    clean(plan, prompt="p")
    clean(plan, prompt="p")
    assert len(fake_model) == 1


def test_changing_the_model_or_the_prompt_calls_the_model_again(fake_model):
    plan = png_bytes()
    clean(plan, model="flash", prompt="p")
    clean(plan, model="pro", prompt="p")
    clean(plan, model="flash", prompt="a different prompt")
    assert len(fake_model) == 3


def test_cache_key_changes_with_each_ingredient():
    base = cache_key(b"image", "flash", "prompt")
    assert base == cache_key(b"image", "flash", "prompt")
    assert base != cache_key(b"other image", "flash", "prompt")
    assert base != cache_key(b"image", "pro", "prompt")
    assert base != cache_key(b"image", "flash", "other prompt")


def test_cleaned_image_is_returned_as_an_image(fake_model):
    cleaned = clean(png_bytes(), prompt="p")
    assert cleaned.size == (4, 4)


def test_default_prompt_comes_from_the_prompt_file(fake_model):
    clean(png_bytes())
    _, prompt = fake_model[0]
    assert "black" in prompt.lower() and "red" in prompt.lower()


# ---- errors ----

def test_unknown_model_name_is_refused(fake_model):
    with pytest.raises(CleanError, match="Unknown model"):
        clean(png_bytes(), model="not-a-model")


def test_missing_api_key_gives_a_clear_error(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(CleanError, match="OPENROUTER_API_KEY"):
        clean_module.call_model(png_bytes(), "some/model", "p")


# ---- reading the model's reply ----

def reply_with(url) -> dict:
    return {"choices": [{"message": {"images": [{"image_url": {"url": url}}]}}]}


def test_image_is_decoded_from_the_reply():
    original = png_bytes("red")
    url = "data:image/png;base64," + base64.b64encode(original).decode()
    assert image_from_response(reply_with(url)) == original


def test_reply_without_an_image_is_an_error():
    with pytest.raises(CleanError, match="without an image"):
        image_from_response({"choices": [{"message": {"content": "Sorry"}}]})


def test_reply_with_a_link_instead_of_data_is_an_error():
    with pytest.raises(CleanError, match="link"):
        image_from_response(reply_with("https://example.com/image.png"))
