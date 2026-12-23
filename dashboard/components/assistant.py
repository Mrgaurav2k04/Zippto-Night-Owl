import streamlit as st
import pandas as pd
import time
import os

from components.genai_engine import answer_with_genai
from components.ask_engine import answer_question


SUGGESTED_QUESTIONS = [

    "Which city has the worst night margin?",

    "Did free delivery increase demand?",

    "Forecast night demand for the next four weeks",

    "Which city is closest to break-even?",

    "What is the night repeat rate?",

    "Do night customers order more during the day?"

]


# ==========================================================
# CHAT MESSAGE RENDERER
# ==========================================================

def render_message(message, index):

    if message["role"] == "user":

        with st.chat_message(
            "user",
            avatar="👤"
        ):

            st.text(
                message["content"]
            )

        return

    with st.chat_message(
        "assistant",
        avatar="🦉"
    ):

        result = message["result"]

        st.markdown(
            result["answer"]
        )

        st.caption(

            f"Response mode: {result['mode']} | "

            f"Processed in "

            f"{message['elapsed']:.2f} seconds"

        )

        st.markdown(

            f"**Analysis scope:** {result['scope']}"

        )

        st.caption(

            f"Source: {result['source']}"

        )

        evidence = result["evidence"]

        if not evidence.empty:

            with st.expander(

                "View supporting evidence",

                expanded=False

            ):

                st.dataframe(

                    evidence.round(4),

                    hide_index=True,

                    width="stretch"

                )

                st.download_button(

                    "Download evidence CSV",

                    data=evidence.to_csv(
                        index=False
                    ),

                    file_name=(
                        f"nightowl_analysis_{index}.csv"
                    ),

                    mime="text/csv",

                    key=f"owl_download_{index}",

                    width="stretch"

                )

        with st.expander(

            "View interpreted analytical request",

            expanded=False

        ):

            st.json(

                result.get("request", {})

            )

def get_api_key():

    key = os.getenv(
        "GEMINI_API_KEY",
        ""
    )

    if not key:

        try:

            key = st.secrets.get(

                "GEMINI_API_KEY",

                ""

            )

        except Exception:

            key = ""

    return key
# ==========================================================
# MAIN CHATBOT COMPONENT
# ==========================================================

def render_ask(data_dir):

    # ------------------------------------------------------
    # Session management
    # ------------------------------------------------------

    if "nightowl_messages" not in st.session_state:

        st.session_state[
            "nightowl_messages"
        ] = []

    # ------------------------------------------------------
    # Custom header
    # ------------------------------------------------------

    st.html("""

        <div class="owl-ai-hero">

            <div class="owl-ai-mark">✦</div>

            <div>

                <div class="owl-ai-title">

                    NightOwl AI<span>.</span>

                </div>

                <div class="owl-ai-description">

                    Ask better questions. Make informed decisions.

                </div>

            </div>

        </div>

    """)
    api_key = get_api_key()

    available_modes = ["Local Analytics"]

    if api_key:

        available_modes.append("Gen AI")

    selected_mode = st.radio(

        "Intelligence mode",

        available_modes,

        horizontal=True,

        key="owl_intelligence_mode"

    )   

    if selected_mode == "Gen AI":

        st.success(

            "Gemini intelligence enabled • "

            "Locally calculated numerical results"

        )

    elif api_key:

        st.caption(

            "LOCAL ANALYTICS MODE • "

            "Gen AI available through the mode selector"

        )

    else:

        st.caption(

            "LOCAL ANALYTICS MODE • "

            "No API key configured"

        )

    

    col1, col2 = st.columns([4, 1])

    with col1:

        st.caption(

            "Explore all eight launch weeks and "

            "the complete four-city dataset."

        )

    with col2:

        if st.button(

            "Clear chat",

            key="owl_clear_chat",

            width="stretch"

        ):

            st.session_state[
                "nightowl_messages"
            ] = []

            st.rerun()

    # ------------------------------------------------------
    # Capability indicators
    # ------------------------------------------------------

    cols = st.columns(3)

    with cols[0]:

        st.markdown(
            "**Data-grounded answers**"
        )

        st.caption(
            "Calculated from the analytical dataset."
        )

    with cols[1]:

        st.markdown(
            "**Traceable evidence**"
        )

        st.caption(
            "Source files and supporting calculations."
        )

    with cols[2]:

        st.markdown(
            "**Read-only analysis**"
        )

        st.caption(
            "No modification of project records."
        )

    st.divider()

    # ------------------------------------------------------
    # Suggested questions
    # ------------------------------------------------------

    st.subheader("Start exploring")

    selected_question = None

    question_columns = st.columns(2)

    for i, question in enumerate(
        SUGGESTED_QUESTIONS
    ):

        with question_columns[i % 2]:

            if st.button(

                question,

                key=f"owl_suggestion_{i}",

                width="stretch"

            ):

                selected_question = question

    st.divider()

    # ------------------------------------------------------
    # Conversation
    # ------------------------------------------------------

    messages = st.session_state[
        "nightowl_messages"
    ]

    if not messages:

        with st.chat_message(

            "assistant",

            avatar="🦉"

        ):

            st.markdown(

                """

                **Hey, I'm NightOwl.**

                I can help you explore Zippto's night
                delivery performance, customer behaviour,
                experiment results and future demand.

                Select a suggested question above or
                type your own question below.

                """

            )

    for index, message in enumerate(messages):

        render_message(

            message,

            index

        )

    # ------------------------------------------------------
    # Chat input
    # ------------------------------------------------------

    typed_question = st.chat_input(

        "Ask a question about Zippto's data...",

        key="owl_chat_input",

        max_chars=400

    )

    question = typed_question or selected_question

    if question:

        question = question.strip()

        if not question:

            return

        user_message = {

            "role": "user",

            "content": question

        }

        messages.append(

            user_message

        )

        render_message(

            user_message,

            len(messages) - 1

        )

        start = time.perf_counter()

        with st.spinner(

            "Analysing the verified dataset..."

        ):

            try:
                if selected_mode == "Gen AI":

                    result = answer_with_genai(

                        data_dir,

                        question,

                        api_key

                        )

                else:

                    result = answer_question(

                        data_dir,

                        question

                        )
                

            except Exception:

                result = {

                    "answer": (

                        "I could not complete this analysis. "

                        "Please try a supported question or "

                        "check that the analytical data files "

                        "are available."

                    ),

                    "evidence": pd.DataFrame(),

                    "source": "Analysis unavailable",

                    "scope": "Request not completed",

                    "request": {},

                    "mode": "Local analytics"

                }

        elapsed = time.perf_counter() - start

        assistant_message = {

            "role": "assistant",

            "result": result,

            "elapsed": elapsed

        }

        messages.append(

            assistant_message

        )

        render_message(

            assistant_message,

            len(messages) - 1

        )

    # ------------------------------------------------------
    # Chatbot limitations
    # ------------------------------------------------------

    with st.expander(

        "About NightOwl and its limitations"

    ):

        st.markdown("""

        ### Methodology

        - NightOwl uses validated analytical files
          generated by the Zippto project.

        - Local Analytics mode uses rule-based
          question interpretation.

        - Gen AI mode uses Gemini to interpret
          natural-language questions into validated
          analytical requests.

        - All numerical calculations remain local.

        - Local Analytics remains available without
          an API key.

        ### Limitations

        - The language model may misunderstand requests,
          so users should verify the interpreted request
          and supporting evidence.

        - Unsupported analytical questions may not
          produce meaningful results.

        - Arbitrary conversational follow-up questions
          are not currently supported.

        - Forecasts and financial projections depend
          on modelling assumptions.

        - No raw customer records are sent to Gemini.

        - If the API is unavailable, the assistant
          automatically falls back to Local Analytics.

        """)