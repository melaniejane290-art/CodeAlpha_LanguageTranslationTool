import streamlit as st

from translator import (
    LANGUAGES, MAX_CHARS, TranslationError, get_code, text_to_speech, translate_text,
)

st.set_page_config(page_title="Language Translation Tool", page_icon="🌍")
st.title("🌍 Language Translation Tool")
st.caption("Translate text between languages. Uses Google Translate, with backup services and an offline engine.")

names = list(LANGUAGES)
col1, col2 = st.columns(2)
source_name = col1.selectbox("From", ["Auto-detect"] + names)
target_name = col2.selectbox("To", names, index=names.index("French"))

text = st.text_area("Enter text", height=150, max_chars=MAX_CHARS,
                    placeholder="Type or paste text here...")

if st.button("Translate", type="primary"):
    try:
        with st.spinner("Translating..."):
            result = translate_text(text, get_code(source_name), get_code(target_name))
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
