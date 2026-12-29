"""Telegram bot: send a file or message and get the app's assessment back.

It long-polls Telegram, so no public address is needed, and talks to the app's own API.
Run it with `docker compose ... --profile bot up -d bot`. TELEGRAM_BOT_TOKEN comes from .env.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from typing import Any

API_URL = os.environ.get("API_URL", "http://api:8000") + "/api/v1"
TELEGRAM = "https://api.telegram.org"
MAX_DOWNLOAD = 20 * 1024 * 1024  # Telegram bots cannot fetch anything larger
WAIT_SECONDS = 600

HELP = (
    "Parakh AI checks for signs that something was made by AI.\n\n"
    "Send me a voice note, audio file, photo, video, or a message of 50 words or more.\n"
    "/compare - check a voice against a known recording of the person\n"
    "/delete - delete the checks you made with me\n\n"
    "What you send passes through Telegram. Parakh deletes it within 24 hours."
)
LABELS = {
    "indicators_detected": "Signs of AI generation found",
    "no_strong_indicators": "No strong signs found",
    "inconclusive": "Inconclusive",
    "same_speaker": "Same speaker likely",
    "different_speaker": "Different speaker likely",
}
DETECTORS = {
    "audio_spoof": "Synthetic speech",
    "speaker_match": "Speaker match",
    "image": "Image",
    "face": "Face manipulation",
    "text": "AI-written text",
}
CAUTION = (
    "This is an automated estimate and can be wrong. It is not proof. "
    "If money is involved, call the person on a number you already know."
)


class Refused(Exception):
    """A reason that can be shown to the person in the chat."""


def extension_for(data: bytes, filename: str, fallback: str) -> str:
    """Trust the file's first bytes over its name, which messaging apps often get wrong."""
    if data[:4] == b"OggS":
        return "ogg"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    if data[:3] == b"ID3" or data[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "mp3"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    return filename.rsplit(".", 1)[-1].lower() if "." in filename else fallback


def attachment(message: dict[str, Any]) -> tuple[str, str, str] | None:
    """(kind, Telegram file id, file name) for whatever the message carries."""
    if "voice" in message:
        return "audio", message["voice"]["file_id"], "voice.ogg"
    if "audio" in message:
        audio = message["audio"]
        return "audio", audio["file_id"], audio.get("file_name", "audio.mp3")
    if "photo" in message:
        return "image", message["photo"][-1]["file_id"], "photo.jpg"
    for key in ("video", "video_note"):
        if key in message:
            return "video", message[key]["file_id"], message[key].get("file_name", "video.mp4")
    if "document" in message:
        document = message["document"]
        name = document.get("file_name", "file")
        mime = document.get("mime_type", "")
        kind = mime.split("/")[0]
        if kind in ("audio", "image", "video"):
            return kind, document["file_id"], name
    return None


def describe(result: dict[str, Any]) -> str:
    if result.get("status") != "complete":
        return "The check failed. Please try a different file."
    lines = [result["overall"]["summary"], ""]
    for finding in result["findings"]:
        name = DETECTORS.get(finding["detector"], finding["detector"])
        lines.append(f"{name}: {LABELS.get(finding['label'], finding['label'])}")
    return "\n".join([*lines, "", CAUTION])


def multipart(files: dict[str, tuple[str, bytes]]) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    body = b""
    for field, (name, data) in files.items():
        head = (
            f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; '
            f'filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n'
        )
        body += head.encode() + data + b"\r\n"
    return body + f"--{boundary}--\r\n".encode(), f"multipart/form-data; boundary={boundary}"


def call(url: str, data: bytes | None = None, headers: dict[str, str] | None = None,
         method: str | None = None, timeout: int = 90) -> bytes:  # fmt: skip
    request = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def api(path: str, data: bytes | None = None, content_type: str | None = None,
        token: str | None = None, method: str | None = None) -> Any:  # fmt: skip
    headers = {}
    if content_type:
        headers["Content-Type"] = content_type
    if token:
        headers["X-Analysis-Token"] = token
    try:
        reply = call(API_URL + path, data, headers, method)
    except urllib.error.HTTPError as error:
        try:
            raise Refused(json.loads(error.read())["error"]["message"]) from None
        except (ValueError, KeyError):
            raise Refused("The app could not handle that.") from None
    return json.loads(reply) if reply else None


class Bot:
    def __init__(self, token: str):
        self.token = token
        # Kept in memory only: a restart forgets them, and the app deletes files within a day.
        self.made: dict[int, list[tuple[str, str]]] = {}
        self.references: dict[int, tuple[str, bytes] | None] = {}

    def telegram(self, method: str, **fields: Any) -> Any:
        reply = call(
            f"{TELEGRAM}/bot{self.token}/{method}",
            json.dumps(fields).encode(),
            {"Content-Type": "application/json"},
        )
        return json.loads(reply)["result"]

    def say(self, chat: int, text: str) -> None:
        self.telegram("sendMessage", chat_id=chat, text=text)

    def download(self, file_id: str) -> bytes:
        info = self.telegram("getFile", file_id=file_id)
        if info.get("file_size", 0) > MAX_DOWNLOAD:
            raise Refused("Telegram only lets me fetch files up to 20 MB.")
        return call(f"{TELEGRAM}/file/bot{self.token}/{info['file_path']}")

    def check(self, chat: int, path: str, data: bytes, content_type: str) -> None:
        created = api(path, data, content_type)
        analysis, token = created["analysis_id"], created["access_token"]
        self.made.setdefault(chat, []).append((analysis, token))
        result = created.get("result")
        if not result:
            self.say(chat, "Checking. This can take a minute or two.")
        deadline = time.monotonic() + WAIT_SECONDS
        while not result and time.monotonic() < deadline:
            time.sleep(3)
            try:
                result = api(f"/analyses/{analysis}", token=token)
            except Refused:
                continue  # not ready yet
        self.say(chat, describe(result) if result else "This is taking too long. Try again later.")

    def handle(self, message: dict[str, Any]) -> None:
        chat = message["chat"]["id"]
        if message["chat"].get("type") != "private":
            return
        text = message.get("text", "")
        command = text.split()[0].split("@")[0] if text.startswith("/") else ""
        if command == "/compare":
            self.references[chat] = None
            self.say(chat, "Send a genuine recording of the person, at least 5 seconds long.")
        elif command == "/delete":
            removed = 0
            for analysis, token in self.made.pop(chat, []):
                try:
                    api(f"/analyses/{analysis}", token=token, method="DELETE")
                    removed += 1
                except Refused:
                    pass  # already expired
            self.references.pop(chat, None)
            self.say(chat, f"Deleted {removed} check(s).")
        elif command:
            self.say(chat, HELP)
        else:
            self.handle_content(chat, message, text)

    def handle_content(self, chat: int, message: dict[str, Any], text: str) -> None:
        found = attachment(message)
        if not found:
            if len(text.split()) < 50:
                self.say(chat, HELP)
                return
            body = json.dumps({"text": text}).encode()
            self.check(chat, "/analyze/text", body, "application/json")
            return
        kind, file_id, name = found
        data = self.download(file_id)
        extension = extension_for(data, name, {"audio": "ogg", "image": "jpg"}.get(kind, "mp4"))
        upload = (f"telegram.{extension}", data)
        if chat in self.references:
            if kind != "audio":
                raise Refused("Send a voice note or audio file, or /delete to stop comparing.")
            reference = self.references[chat]
            if reference is None:
                self.references[chat] = upload
                self.say(chat, "Got it. Now send the recording you are unsure about.")
                return
            del self.references[chat]
            body, content_type = multipart({"reference": reference, "suspicious": upload})
            self.check(chat, "/analyze/voice-check", body, content_type)
            return
        body, content_type = multipart({"file": upload})
        self.check(chat, f"/analyze/{kind}", body, content_type)

    def run(self) -> None:
        print("Telegram bot is running.", flush=True)
        offset = 0
        while True:
            try:
                updates = self.telegram(
                    "getUpdates", offset=offset, timeout=50, allowed_updates=["message"]
                )
            except Exception as error:  # noqa: BLE001 - never print the URL: it holds the token
                print(f"Could not reach Telegram ({type(error).__name__}).", flush=True)
                time.sleep(5)
                continue
            for update in updates:
                offset = update["update_id"] + 1
                if "message" in update:
                    self.answer(update["message"])

    def answer(self, message: dict[str, Any]) -> None:
        chat = message["chat"]["id"]
        try:
            self.handle(message)
        except Exception as error:  # noqa: BLE001 - one bad message must not stop the bot
            reason = str(error) if isinstance(error, Refused) else "Something went wrong."
            if not isinstance(error, Refused):
                print(f"Message failed ({type(error).__name__}).", flush=True)
            try:
                self.say(chat, reason)
            except Exception:  # noqa: BLE001
                print("Could not send a reply.", flush=True)


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        sys.exit("Put TELEGRAM_BOT_TOKEN in .env first.")
    Bot(token).run()


if __name__ == "__main__":
    main()
