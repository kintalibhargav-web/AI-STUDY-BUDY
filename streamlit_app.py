import os
from pathlib import Path

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from study_buddy import (
    StudyBuddyError,
    ask_ai,
    load_cards,
    save_card,
    transcribe_audio,
)


DATA_FILE = Path(__file__).with_name("study_data.json")
LEVELS = ["Simple", "Middle school", "High school", "College"]
SUGGESTED_QUESTIONS = {
    "Explain photosynthesis": "Explain photosynthesis in simple words.",
    "Why is the sky blue?": "Why is the sky blue? Explain it simply.",
    "What is gravity?": "What is gravity? Explain it simply with an example.",
}


def get_api_key() -> str:
    # A key entered in the sidebar should override stale environment/secrets values.
    key = str(st.session_state.get("openai_api_key", "")).strip()
    if key:
        return key

    try:
        key = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
    except StreamlitSecretNotFoundError:
        key = ""
    if key:
        return key

    return os.environ.get("GEMINI_API_KEY", "").strip()


def queue_suggested_question(question: str) -> None:
    st.session_state["suggested_question"] = question


st.set_page_config(page_title="Study buddy", page_icon=":material/school:", layout="wide")
st.session_state.setdefault("messages", [])
st.session_state.setdefault("study_level", LEVELS[0])

with st.sidebar:
    st.title("Study space", anchor=False)
    st.caption("A friendly place to learn, practise, and remember.")
    st.selectbox("Explanation level", LEVELS, key="study_level")
    configured_key = get_api_key()
    if configured_key:
        st.badge("AI ready", icon=":material/check_circle:", color="green")
    else:
        st.badge("Connect an AI model", icon=":material/key:", color="orange")
    with st.expander("AI connection settings", expanded=not configured_key):
        st.text_input(
            "Gemini API key",
            type="password",
            key="openai_api_key_input",
            help="Saved only for this app session. It is not written to your study-card file.",
            on_change=lambda: st.session_state.update(
                openai_api_key=st.session_state.openai_api_key_input.strip()
            ),
        )
        st.caption("Use a valid Gemini API key. Questions are sent to Google Gemini to generate explanations.")
    with st.expander("About this app", icon=":material/info:"):
        st.write(
            "Your study buddy turns a topic into a simple explanation, then saves it "
            "so you can revisit it in the library or use it for quiz practice."
        )
        st.write(
            "Study cards stay in study_data.json on this computer. Questions sent for "
            "AI explanations go to Google Gemini. Voice transcription needs internet "
            "and uses SpeechRecognition."
        )

st.title("Learn something new today", icon=":material/auto_stories:")
st.html(
    """
    <style>
    @keyframes study-hero-enter {
        from { opacity: 0; transform: translateY(12px); }
        to { opacity: 1; transform: translateY(0); }
    }
    @keyframes study-hero-float {
        0%, 100% { transform: translateY(0); }
        50% { transform: translateY(-9px); }
    }
    .study-buddy-hero {
        position: relative;
        overflow: hidden;
        padding: 1.5rem 1.75rem;
        margin: 0.25rem 0 1.25rem;
        border: 1px solid rgba(102, 88, 211, 0.18);
        border-radius: 1.25rem;
        background: linear-gradient(115deg, #f0edff 0%, #fbfaff 55%, #e8f4ff 100%);
        animation: study-hero-enter 650ms ease-out both;
    }
    .study-buddy-hero::after {
        content: "";
        position: absolute;
        width: 9rem;
        height: 9rem;
        top: -2.25rem;
        right: 2rem;
        border-radius: 50%;
        background: radial-gradient(circle, rgba(125, 108, 230, 0.22), rgba(125, 108, 230, 0));
        animation: study-hero-float 5s ease-in-out infinite;
        pointer-events: none;
    }
    .study-buddy-hero h2 {
        position: relative;
        z-index: 1;
        margin: 0 0 0.4rem;
        color: #30285f;
        font-size: clamp(1.35rem, 3vw, 2rem);
    }
    .study-buddy-hero p {
        position: relative;
        z-index: 1;
        max-width: 42rem;
        margin: 0;
        color: #514d69;
        line-height: 1.6;
    }
    @media (prefers-reduced-motion: reduce) {
        .study-buddy-hero, .study-buddy-hero::after { animation: none; }
    }
    </style>
    <section class="study-buddy-hero">
        <h2>Study smarter, one question at a time</h2>
        <p>Your friendly AI tutor turns tricky topics into clear explanations you can revisit,
        practise, and remember.</p>
    </section>
    """
)
st.markdown(
    "A calm, no-judgment study space. Ask a question, understand the idea, "
    "and come back to it when you revise."
)

mode = st.segmented_control(
    "Your study mode",
    ["Study", "Quiz", "Library"],
    default="Study",
    key="app_mode",
)

try:
    cards = load_cards(DATA_FILE)
except (OSError, ValueError) as exc:
    st.error(f"Could not read your saved study cards: {exc}")
    st.stop()

metric_cards, metric_level, metric_voice = st.columns(3)
metric_cards.metric("Saved explanations", len(cards), icon=":material/bookmarks:")
metric_level.metric("Learning level", st.session_state.study_level, icon=":material/tune:")
metric_voice.metric("Ways to ask", "Text or voice", icon=":material/record_voice_over:")

if mode == "Study":
    st.subheader("What would you like to understand?")
    st.caption(
        "Type a question below, or use your microphone. Answers are automatically added "
        "to your library."
    )

    prompt = st.chat_input(
        "Ask about a topic or record your question",
        accept_audio=True,
        key="study_chat_input",
    )
    if not st.session_state.messages:
        st.caption("Need an idea? Pick a starter question.")
        starter_columns = st.columns(len(SUGGESTED_QUESTIONS))
        for column, (label, question_text) in zip(starter_columns, SUGGESTED_QUESTIONS.items()):
            column.button(
                label,
                key=f"starter_{label}",
                icon=":material/lightbulb:",
                width="stretch",
                on_click=queue_suggested_question,
                args=(question_text,),
            )

    question = (prompt.text or "").strip() if prompt else ""
    if prompt and not question and prompt.audio:
        try:
            question = transcribe_audio(prompt.audio.getvalue())
            st.toast("Voice question transcribed.")
        except StudyBuddyError as exc:
            st.error(str(exc))
    if not question:
        question = st.session_state.pop("suggested_question", "")

    if question:
        st.session_state.messages.append({"role": "user", "content": question})
        api_key = get_api_key()
        if not api_key:
            st.error(
                "Your question is ready, but GEMINI_API_KEY is missing. Configure it in "
                "the AI connection settings in the sidebar, or configure GEMINI_API_KEY "
                "in your environment or .streamlit/secrets.toml. Then submit your question again."
            )
        else:
            with st.spinner("Putting together a clear explanation..."):
                try:
                    answer = ask_ai(question, api_key, st.session_state.study_level)
                    st.session_state.messages.append(
                        {"role": "assistant", "content": answer}
                    )
                    try:
                        save_card(question, answer, DATA_FILE)
                        st.toast("Explanation saved to your library.")
                        st.balloons()
                    except OSError as exc:
                        st.error(f"Your explanation was generated but could not be saved: {exc}")
                except StudyBuddyError as exc:
                    st.error(str(exc))

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if not st.session_state.messages:
        tips, examples = st.columns(2)
        with tips:
            with st.container(border=True):
                st.subheader("How it works", icon=":material/route:")
                st.write("1. Pick a topic or ask a question.")
                st.write("2. Get an explanation at your chosen level.")
                st.write("3. Revisit it in your library or quiz yourself.")
        with examples:
            with st.container(border=True):
                st.subheader("Made for real revision", icon=":material/psychology:")
                st.write(
                    "Explanations use plain language and examples. Saved answers make "
                    "it easy to practise again instead of starting from scratch."
                )

elif mode == "Quiz":
    st.subheader("Quick recall practice", icon=":material/quiz:")
    st.caption("Try to explain the idea from memory before revealing the saved explanation.")
    if not cards:
        st.info("Save an explanation in Study mode first, and it will appear here.")
    else:
        card_ids = [card["id"] for card in cards]
        card_by_id = {card["id"]: card for card in cards}
        selected_id = st.selectbox(
            "Choose a saved question",
            card_ids,
            format_func=lambda card_id: card_by_id[card_id]["question"],
            key="quiz_card_id",
        )
        selected_card = card_by_id[selected_id]
        with st.container(border=True):
            st.markdown(f"**Question**\n\n{selected_card['question']}")
            with st.form("quiz_answer_form"):
                st.text_area("Write your answer", key="quiz_answer")
                submitted = st.form_submit_button("Check my answer", type="primary")

        if submitted:
            st.session_state.quiz_result_id = selected_id
            st.session_state.quiz_result_answer = st.session_state.quiz_answer.strip()

        if st.session_state.get("quiz_result_id") == selected_id:
            st.markdown("**Your answer**")
            st.write(st.session_state.get("quiz_result_answer") or "No answer entered.")
            st.markdown("**Saved explanation**")
            st.write(selected_card["answer"])
            st.caption("Compare your answer with the explanation, then try another question.")

elif mode == "Library":
    st.subheader("Your learning library", icon=":material/local_library:")
    st.caption("Every saved explanation is ready whenever you want to revise.")
    if not cards:
        st.info("Your library is empty. Ask a question in Study mode to get started.")
    else:
        st.download_button(
            "Download your study cards",
            data=Path(DATA_FILE).read_text(encoding="utf-8"),
            file_name="study_cards.json",
            mime="application/json",
            icon=":material/download:",
        )
        for card in reversed(cards):
            with st.expander(card["question"]):
                st.caption(f"Topic: {card['topic']} · Saved: {card['created_at']}")
                st.write(card["answer"])
