import threading

import streamlit as st

from translator import (
    LANGUAGES, MAX_CHARS, TranslationError, get_code, offline_translate,
    text_to_speech, translate_text,
)

st.set_page_config(page_title="Language Translation Tool", page_icon="🌍")


@st.cache_resource
def warm_up_offline_engine():
    """Load the English->French offline model in the background so the first translation is faster."""
    def load():
        try:
            offline_translate("Hello", "en", "fr")
        except Exception:
            pass  # offline engine not installed: that is fine
    threading.Thread(target=load, daemon=True).start()
    return True


warm_up_offline_engine()

st.title("🌍 Language Translation Tool")
st.caption("Translate text between languages. Uses Google Translate, with backup services and an offline engine.")

names = list(LANGUAGES)
col1, col2 = st.columns(2)
source_name = col1.selectbox("From", ["Auto-detect"] + names)
target_name = col2.selectbox("To", names, index=names.index("French"))

offline_only = st.checkbox("⚡ Offline mode (faster when the internet is slow)")

text = st.text_area("Enter text", height=150, max_chars=MAX_CHARS,
                    placeholder="Type or paste text here...")

if st.button("Translate", type="primary"):
    try:
        with st.spinner("Translating..."):
            result = translate_text(text, get_code(source_name), get_code(target_name),
                                    skip_google=offline_only)
        st.session_state["result"] = result
        st.session_state["target_code"] = get_code(target_name)
    except ValueError as err:
        st.warning(str(err))
    except TranslationError as err:
        st.error(str(err))

if "result" in st.session_state:
    st.subheader("Translation")
    st.code(st.session_state["result"], language=None, wrap_lines=True)  # has a built-in copy button
    if st.button("🔊 Read aloud"):
        try:
            audio = text_to_speech(st.session_state["result"], st.session_state["target_code"])
            st.audio(audio, format="audio/mp3")
        except TranslationError as err:
            st.error(str(err))