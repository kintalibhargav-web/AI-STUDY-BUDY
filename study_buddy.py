import io
import json
import os
import tempfile
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MODEL = "gemini-3.8-flash"


class StudyBuddyError(Exception):
    """An expected API or speech transcription failure."""


def load_cards(path: Path) -> list[dict[str, str]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path.name} is not valid JSON.") from exc

    if not isinstance(data, list):
        raise ValueError(f"{path.name} must contain a JSON list.")

    required_fields = {"id", "created_at", "topic", "question", "answer"}
    cards: list[dict[str, str]] = []
    for index, card in enumerate(data):
        if (
            not isinstance(card, dict)
            or not required_fields.issubset(card)
            or not all(isinstance(card[field], str) for field in required_fields)
        ):
            raise ValueError(f"Study card {index + 1} has an invalid format.")
        cards.append(card)
    return cards


def save_card(question: str, answer: str, path: Path) -> dict[str, str]:
    card = {
        "id": uuid.uuid4().hex,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "topic": question.splitlines()[0][:120],
        "question": question,
        "answer": answer,
    }
    cards = load_cards(path)
    cards.append(card)
    path.parent.mkdir(parents=True, exist_ok=True)

    temporary_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = temporary_file.name
            json.dump(cards, temporary_file, ensure_ascii=False, indent=2)
            temporary_file.write("\n")
        os.replace(temporary_path, path)
    finally:
        if temporary_path and os.path.exists(temporary_path):
            os.unlink(temporary_path)
    return card


def parse_ai_response(response: dict[str, Any]) -> str:
    try:
        answer = "".join(
            part["text"] for part in response["candidates"][0]["content"]["parts"]
            if isinstance(part.get("text"), str)
        )
    except (KeyError, IndexError, TypeError) as exc:
        raise StudyBuddyError("The AI returned an unexpected response. Please try again.") from exc
    if not isinstance(answer, str) or not answer.strip():
        raise StudyBuddyError("The AI returned an empty explanation. Please try again.")
    return answer.strip()


def ask_ai(question: str, api_key: str, level: str, model: str = MODEL) -> str:
    payload = {"system_instruction": {"parts": [{"text": (
        "You are a friendly study buddy. Explain concepts accurately in clear, "
        f"simple words for a {level} student. Define unfamiliar terms, use a short "
        "example when useful, and keep the answer focused."
    )}]}, "contents": [{"parts": [{"text": question}]}],
        "generationConfig": {"maxOutputTokens": 700, "temperature": 0.4}}
    request = urllib.request.Request(
        f"{API_URL.format(model=model)}?key={api_key}",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            error_payload = json.loads(exc.read().decode("utf-8"))
            detail = error_payload.get("error", {}).get("message", "The request was rejected.")
        except (json.JSONDecodeError, AttributeError, TypeError):
            detail = "The request was rejected."
        raise StudyBuddyError(f"AI API error ({exc.code}): {detail}") from exc
    except urllib.error.URLError as exc:
        raise StudyBuddyError(f"Could not reach the AI API: {exc.reason}") from exc
    except ConnectionError as exc:
        raise StudyBuddyError(
            "Gemini closed the connection before responding. Check your internet "
            "connection and try again. If it keeps happening, your network may be "
            "blocking the Gemini API."
        ) from exc
    except (TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise StudyBuddyError("The AI API timed out or returned invalid data. Please try again.") from exc

    if not isinstance(result, dict):
        raise StudyBuddyError("The AI returned an unexpected response. Please try again.")
    return parse_ai_response(result)


def transcribe_audio(audio_bytes: bytes) -> str:
    import speech_recognition as sr

    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(io.BytesIO(audio_bytes)) as audio_file:
            recording = recognizer.record(audio_file)
    except (ValueError, EOFError) as exc:
        raise StudyBuddyError("Could not read the recording. Please record it again.") from exc

    try:
        transcript = recognizer.recognize_google(recording)
    except sr.UnknownValueError as exc:
        raise StudyBuddyError("I could not understand that recording. Please try again.") from exc
    except sr.RequestError as exc:
        raise StudyBuddyError(
            f"Speech recognition is unavailable right now: {exc}"
        ) from exc

    if not transcript.strip():
        raise StudyBuddyError("No speech was detected. Please record your question again.")
    return transcript.strip()
