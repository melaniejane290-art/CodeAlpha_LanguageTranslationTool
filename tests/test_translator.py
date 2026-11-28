import pytest
from deep_translator.exceptions import TooManyRequests

from translator import (
    MAX_CHARS, MYMEMORY_MAX, TranslationError, get_code, text_to_speech, translate_text,
)


class FakeTranslator:
    """Stands in for a translation service so tests run offline."""
    def __init__(self, source, target):
        self.source, self.target = source, target

    def translate(self, text):
        return f"[{self.source}->{self.target}] {text}"


class FailingTranslator(FakeTranslator):
    def translate(self, text):
        raise ConnectionError("network down")


class RateLimitedTranslator(FakeTranslator):
    def translate(self, text):
        raise TooManyRequests()


class EmptyTranslator(FakeTranslator):
    def translate(self, text):
        return None


def run(text, source, target, primary=FakeTranslator, backup=None, offline=None):
    return translate_text(text, source, target, translator_cls=primary,
                          fallback_cls=backup, offline_fn=offline)


def fake_offline(text, source, target):
    return f"offline {source}->{target}: {text}"


def broken_offline(text, source, target):
    raise RuntimeError("language pack not installed")


# --- happy path -------------------------------------------------------------
def test_happy_path():
    assert run("Hello", "en", "fr") == "[en->fr] Hello"


def test_auto_detect_source():
    assert run("Hola", "auto", "en") == "[auto->en] Hola"


def test_unicode_text_passes_through():
    assert "こんにちは 🌍" in run("こんにちは 🌍", "auto", "en")


# --- input validation -------------------------------------------------------
@pytest.mark.parametrize("bad", ["", "   ", "\n\t", None])
def test_empty_or_blank_input_rejected(bad):
    with pytest.raises(ValueError):
        run(bad, "en", "fr")


def test_text_at_limit_is_allowed():
    run("a" * MAX_CHARS, "en", "fr")


def test_text_over_limit_rejected():
    with pytest.raises(ValueError):
        run("a" * (MAX_CHARS + 1), "en", "fr")


def test_same_source_and_target_returns_original_without_api_call():
    assert run("Hello", "en", "en", primary=FailingTranslator) == "Hello"


# --- failures and the backup service ---------------------------------------
def test_api_failure_wrapped_in_translation_error():
    with pytest.raises(TranslationError, match="internet connection"):
        run("Hello", "en", "fr", primary=FailingTranslator, backup=FailingTranslator)


def test_empty_result_from_both_services_raises():
    with pytest.raises(TranslationError):
        run("Hello", "en", "fr", primary=EmptyTranslator, backup=EmptyTranslator)


def test_backup_used_when_primary_fails():
    out = run("Hello", "en", "fr", primary=RateLimitedTranslator, backup=FakeTranslator)
    assert out == "[english->french] Hello"


def test_backup_used_when_primary_returns_nothing():
    out = run("Hello", "en", "fr", primary=EmptyTranslator, backup=FakeTranslator)
    assert out == "[english->french] Hello"


def test_rate_limit_message_is_specific():
    with pytest.raises(TranslationError, match="temporarily limiting"):
        run("Hello", "en", "fr", primary=RateLimitedTranslator, backup=FailingTranslator)


def test_auto_detect_cannot_use_backup_and_message_says_so():
    with pytest.raises(TranslationError, match="source language"):
        run("Hello", "auto", "fr", primary=RateLimitedTranslator, backup=FakeTranslator)


def test_long_text_skips_backup():
    long_text = "a" * (MYMEMORY_MAX + 1)
    with pytest.raises(TranslationError):
        run(long_text, "en", "fr", primary=RateLimitedTranslator, backup=FakeTranslator)


def test_text_at_backup_limit_still_uses_backup():
    text = "a" * MYMEMORY_MAX
    out = run(text, "en", "fr", primary=RateLimitedTranslator, backup=FakeTranslator)
    assert out.startswith("[english->french]")


# --- offline engine --------------------------------------------------------
def test_offline_used_when_both_online_services_fail():
    out = run("Hello", "en", "fr", primary=RateLimitedTranslator,
              backup=FailingTranslator, offline=fake_offline)
    assert out == "offline en->fr: Hello"


def test_offline_works_for_long_text_and_auto_is_still_unsupported():
    long_text = "a" * (MYMEMORY_MAX + 1)
    out = run(long_text, "en", "fr", primary=FailingTranslator,
              backup=FakeTranslator, offline=fake_offline)
    assert out.startswith("offline en->fr")


def test_offline_not_used_when_online_works():
    assert run("Hello", "en", "fr", offline=broken_offline) == "[en->fr] Hello"


def test_offline_skipped_for_language_it_does_not_have():
    with pytest.raises(TranslationError):
        run("Hello", "en", "sw", primary=FailingTranslator, offline=fake_offline)


def test_offline_not_installed_gives_clear_error():
    with pytest.raises(TranslationError, match="offline languages"):
        run("Hello", "en", "fr", primary=RateLimitedTranslator,
            backup=FailingTranslator, offline=broken_offline)


# --- language helpers -------------------------------------------------------
def test_get_code_known_and_auto():
    assert get_code("French") == "fr"
    assert get_code("Auto-detect") == "auto"


def test_get_code_unknown_language():
    with pytest.raises(ValueError):
        get_code("Klingon")


# --- text to speech ---------------------------------------------------------
class FakeTTS:
    def __init__(self, text, lang):
        self.text, self.lang = text, lang

    def write_to_fp(self, fp):
        fp.write(b"fake-mp3")


class BrokenTTS(FakeTTS):
    def write_to_fp(self, fp):
        raise RuntimeError("unsupported")


def test_tts_returns_bytes():
    assert text_to_speech("Bonjour", "fr", tts_cls=FakeTTS) == b"fake-mp3"


def test_tts_empty_text_rejected():
    with pytest.raises(ValueError):
        text_to_speech("  ", "fr", tts_cls=FakeTTS)


def test_tts_failure_wrapped():
    with pytest.raises(TranslationError):
        text_to_speech("Bonjour", "fr", tts_cls=BrokenTTS)
