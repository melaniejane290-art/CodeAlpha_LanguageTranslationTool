# CodeAlpha_LanguageTranslationTool

A web-based language translation tool built with Python and Streamlit for the CodeAlpha AI internship (Task 1).

## Features
- Enter text, choose source (or auto-detect) and target languages
- Translation through Google Translate (via `deep-translator`), with an automatic MyMemory backup if Google rate-limits you
- Copy button on the output and text-to-speech (gTTS)
- Input validation and friendly error messages

## Setup (Windows)
```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Run the tests
```powershell
pytest -v
```

## Project structure
- `translator.py` – translation and text-to-speech logic
- `app.py` – Streamlit user interface
- `tests/test_translator.py` – unit tests (run offline using fakes)

## Offline backup (optional)
If Google and MyMemory are rate-limiting your network, the app can translate offline with
[Argos Translate](https://github.com/argosopentech/argos-translate).
```powershell
pip install -r requirements-offline.txt
py install_offline_languages.py fr es
```
The app tries Google first, then MyMemory, then the offline engine.
