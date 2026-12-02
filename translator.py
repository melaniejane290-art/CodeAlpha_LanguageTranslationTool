"""Core translation logic (kept separate from the UI so it is easy to test)."""
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from io import BytesIO

from deep_translator import GoogleTranslator, MyMemoryTranslator
from deep_translator.exceptions import TooManyRequests

MAX_CHARS = 5000
MYMEMORY_MAX = 500  # the backup service accepts shorter texts
GOOGLE_TIMEOUT = 10  # seconds to wait for Google before switching to a backup
GOOGLE_COOLDOWN = 300  # after Google fails, skip it for this many seconds
_google_blocked_until = 0.0
AUTO = "auto"

LANGUAGES = {
    "English": "en",
    "French": "fr",
    "Spanish": "es",
    "German": "de",
    "Italian": "it",
    "Portuguese": "pt",
    "Arabic": "ar",
    "Chinese (Simplified)": "zh-CN",
    "Japanese": "ja",
    "Korean": "ko",
    "Hindi": "hi",
    "Russian": "ru",
    "Turkish": "tr",
    "Swahili": "sw",
    "Dutch": "nl",
}


# Names the backup service (MyMemory) understands, keyed by our language codes.
MYMEMORY_NAMES = {
    "en": "english", "fr": "french", "es": "spanish", "de": "german",
    "it": "italian", "pt": "portuguese", "ar": "arabic",
    "zh-CN": "chinese simplified", "ja": "japanese", "ko": "korean",
    "hi": "hindi", "ru": "russian", "tr": "turkish", "sw": "swahili",
    "nl": "dutch",
}


# Codes the offline engine (Argos Translate) uses. Swahili is not available offline.
ARGOS_CODES = {
    "en": "en", "fr": "fr", "es": "es", "de": "de", "it": "it", "pt": "pt",
    "ar": "ar", "zh-CN": "zh", "ja": "ja", "ko": "ko", "hi": "hi",
    "ru": "ru", "tr": "tr", "nl": "nl",
}


class TranslationError(Exception):
    """Raised when the translation service fails."""


def get_code(language_name):
    """Return the language code for a display name ('Auto-detect' -> 'auto')."""
    if language_name == "Auto-detect":
        return AUTO
    try:
        return LANGUAGES[language_name]
    except KeyError:
        raise ValueError(f"Unsupported language: {language_name}")


@lru_cache(maxsize=16)
def _get_argos_translation(from_code, to_code):
    """Load the offline model once per language pair, then reuse it (much faster)."""
    import argostranslate.translate as argos  # imported here so the app still runs without it
    translation = argos.get_translation_from_codes(from_code, to_code)
    if translation is None:
        raise RuntimeError("language pack not installed")
    return translation


def offline_translate(text, source, target):
    """Translate on this computer with Argos Translate (needs the language packs installed)."""
    translation = _get_argos_translation(ARGOS_CODES[source], ARGOS_CODES[target])
    return translation.translate(text)


def _call_with_timeout(fn, timeout):
    """Run fn() but stop waiting after `timeout` seconds."""
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        return pool.submit(fn).result(timeout=timeout)
    finally:
        pool.shutdown(wait=False)


def _explain(error, backup_possible):
    """Turn a low-level error into a message a person can act on."""
    if isinstance(error, TooManyRequests):
        msg = "Google is temporarily limiting requests from your network. Wait a few minutes and try again."
        if not backup_possible:
            msg += (" Choosing a source language (not Auto-detect) and keeping the text"
                    f" under {MYMEMORY_MAX} characters lets the backup service help.")
        msg += " Tip: install the offline languages (see the README) so this always works."
        return msg
    return "Translation failed. Check your internet connection and try again."


def translate_text(text, source, target, translator_cls=GoogleTranslator,
                   fallback_cls=MyMemoryTranslator, offline_fn=offline_translate,
                   google_timeout=GOOGLE_TIMEOUT, skip_google=False):
    """Translate `text` from `source` to `target` (language codes).

    Order: Google -> offline Argos -> MyMemory. The first one that works wins.
    """
    if text is None or not text.strip():
        raise ValueError("Please enter some text to translate.")
    if len(text) > MAX_CHARS:
        raise ValueError(f"Text is too long (max {MAX_CHARS} characters).")
    if source == target:
        return text  # nothing to do, and avoids a pointless API call

    global _google_blocked_until
    google_cooling_down = (
        translator_cls is GoogleTranslator and time.time() < _google_blocked_until
    )
    primary_error = TranslationError("Google skipped")
    if not skip_google and not google_cooling_down:
        try:
            result = _call_with_timeout(
                lambda: translator_cls(source=source, target=target).translate(text),
                google_timeout,
            )
            if result:
                return result
            primary_error = TranslationError("empty result")
        except Exception as exc:
            primary_error = exc
            if translator_cls is GoogleTranslator:
                _google_blocked_until = time.time() + GOOGLE_COOLDOWN  # stop wasting time on it

    # Offline neural engine first: it gives consistent results. MyMemory is a database of
    # user-submitted translations and can return odd matches for short phrases.
    offline_possible = (
        offline_fn is not None and source in ARGOS_CODES and target in ARGOS_CODES
    )
    if offline_possible:
        try:
            result = offline_fn(text, source, target)
            if result and result.strip():
                return result
        except Exception:
            pass  # not installed, or this language pair is not downloaded

    online_backup = (
        not skip_google
        and fallback_cls is not None
        and source in MYMEMORY_NAMES
        and target in MYMEMORY_NAMES
        and len(text) <= MYMEMORY_MAX
    )
    if online_backup:
        try:
            result = fallback_cls(
                source=MYMEMORY_NAMES[source], target=MYMEMORY_NAMES[target]
            ).translate(text)
            if result:
                return result
        except Exception:
            pass

    if skip_google:
        raise TranslationError(
            "Offline translation failed. Choose a source language (not Auto-detect) and make "
            "sure the offline languages are installed (see the README)."
        )
    raise TranslationError(
        _explain(primary_error, online_backup or offline_possible)
    ) from primary_error


def text_to_speech(text, lang_code, tts_cls=None):
    """Return MP3 bytes of `text` spoken in `lang_code`."""
    if not text or not text.strip():
        raise ValueError("Nothing to read aloud.")
    if tts_cls is None:
        from gtts import gTTS
        tts_cls = gTTS
    try:
        buffer = BytesIO()
        tts_cls(text=text, lang=lang_code.split("-")[0] if lang_code != "zh-CN" else "zh-CN").write_to_fp(buffer)
        return buffer.getvalue()
    except Exception as exc:
        raise TranslationError("Text-to-speech is not available for this language.") from exc