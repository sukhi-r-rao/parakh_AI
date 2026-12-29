from bot.adapters.telegram import Bot, attachment, describe, extension_for


def test_the_file_bytes_decide_the_extension():
    assert extension_for(b"OggS....", "note.mpeg", "ogg") == "ogg"
    assert extension_for(b"????", "clip.M4A", "ogg") == "m4a"


def test_attachments_are_recognised():
    assert attachment({"voice": {"file_id": "a"}}) == ("audio", "a", "voice.ogg")
    assert attachment({"photo": [{"file_id": "s"}, {"file_id": "l"}]})[1] == "l"
    assert attachment({"document": {"file_id": "d", "mime_type": "application/zip"}}) is None


def test_reply_names_each_finding_and_warns():
    reply = describe(
        {
            "status": "complete",
            "overall": {"summary": "Summary."},
            "findings": [{"detector": "audio_spoof", "label": "indicators_detected"}],
        }
    )
    assert "Synthetic speech: Signs of AI generation found" in reply
    assert "not proof" in reply


def test_compare_sends_both_recordings_together():
    bot = Bot("unused")
    sent, checked = [], []
    bot.say = lambda chat, text: sent.append(text)
    bot.download = lambda file_id: b"OggS" + file_id.encode()
    bot.check = lambda chat, path, data, kind: checked.append((path, data))
    chat = {"id": 1, "type": "private"}
    bot.answer({"chat": chat, "text": "/compare"})
    bot.answer({"chat": chat, "voice": {"file_id": "first"}})
    bot.answer({"chat": chat, "voice": {"file_id": "second"}})
    path, body = checked[0]
    assert path == "/analyze/voice-check"
    assert b"OggSfirst" in body and b"OggSsecond" in body
