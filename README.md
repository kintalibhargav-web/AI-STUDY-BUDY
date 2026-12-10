# AI study buddy

A Streamlit app for asking study questions, saving plain-language explanations,
reviewing saved answers in quiz mode, and dictating questions by voice.

## Run locally

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:GEMINI_API_KEY = "your-gemini-api-key"
streamlit run streamlit_app.py
```

Alternatively, create `.streamlit/secrets.toml` with:

```toml
GEMINI_API_KEY = "your-gemini-api-key"
```

Do not commit the secrets file. The app uses the Google Gemini API and the
`gemini-2.0-flash` model. You can also enter a key in the app's sidebar; that
key remains in the current Streamlit session and is not saved with study cards.
The welcome banner animates gently, and saving an explanation triggers a
celebration. Voice transcription uses SpeechRecognition's Google recognizer, so
it requires an internet connection and microphone permission in the browser.

Study cards are stored in `study_data.json` beside the app. Keep a backup if you
want to preserve them when moving or removing the project.
