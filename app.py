r"""Streamlit UI for the topic -> YouTube Short pipeline.

Run with:
    .\.venv\Scripts\streamlit.exe run app.py
"""
from __future__ import annotations
import traceback

import streamlit as st

import config
from main import run

st.set_page_config(
    page_title="Tech Shorts Generator",
    page_icon="🎬",
    layout="centered",
)

st.title("Tech Shorts Generator")
st.caption("Type a technical topic. Get a vertical Short with captions, diagrams, and a YouTube link.")

with st.form("topic_form", clear_on_submit=False):
    topic = st.text_input(
        "Topic",
        placeholder="e.g. How HTTPS works",
        help="A specific technical concept works best. 4-7 words is the sweet spot.",
    )
    col1, col2 = st.columns([1, 1])
    with col1:
        do_upload = st.checkbox("Upload to YouTube", value=True)
    with col2:
        privacy = st.selectbox("Privacy", ["unlisted", "public", "private"], index=0)
    submitted = st.form_submit_button("Generate + Upload", type="primary", use_container_width=True)

if submitted:
    if not topic.strip():
        st.error("Please enter a topic.")
        st.stop()

    progress_bar = st.progress(0.0, text="Starting...")
    log = st.empty()
    stages: list[str] = []

    def on_progress(stage: str, frac: float) -> None:
        stages.append(stage)
        progress_bar.progress(min(max(frac, 0.0), 1.0), text=stage)
        log.markdown("**Progress**\n\n" + "\n".join(f"- {s}" for s in stages))

    try:
        with st.spinner("Working — this takes ~1-3 minutes per topic..."):
            result = run(
                topic.strip(),
                do_upload=do_upload,
                privacy=privacy,
                on_progress=on_progress,
            )
    except Exception as e:
        progress_bar.empty()
        st.error(f"Pipeline failed: {e}")
        with st.expander("Traceback"):
            st.code(traceback.format_exc())
        st.stop()

    progress_bar.progress(1.0, text="Done")
    st.success("Done")

    video_path = result["video_path"]
    script = result["script"]

    st.subheader(script["title"])
    st.video(str(video_path))

    if result["url"]:
        st.markdown(f"### YouTube\n[{result['url']}]({result['url']})")
    else:
        st.info(f"Saved locally: `{video_path}`")

    with st.expander("Script"):
        st.write(f"**Hook:** {script['hook']}")
        for i, sc in enumerate(script["scenes"], start=1):
            st.write(f"**Scene {i} ({sc['type']}):** {sc['narration']}")
        st.write(f"**CTA:** {script['cta']}")
        st.write(f"**Tags:** {', '.join(script.get('tags', []))}")

    with st.expander("Files"):
        st.text(f"video:   {video_path}")
        st.text(f"audio:   {result['audio_path']}")
        st.text(f"scripts: {config.SCRIPT_DIR}")
        st.text(f"frames:  {result['assets']['scenes'][0]['png'].parent}")
