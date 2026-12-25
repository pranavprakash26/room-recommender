"""Room Furniture Recommender — Streamlit interface.

Run locally with:
    streamlit run app.py
"""

import uuid
from pathlib import Path

import streamlit as st

from analyze import analyze_photos
from feedback import log_feedback
from recommend import load_catalog, recommend

BASE_DIR = Path(__file__).parent
CATALOG_PATH = BASE_DIR / "data" / "catalog.csv"
FEEDBACK_PATH = BASE_DIR / "data" / "feedback.csv"
STYLES = [
    "modern",
    "minimalist",
    "scandinavian",
    "industrial",
    "bohemian",
    "traditional",
]


@st.cache_data
def get_catalog():
    return load_catalog(CATALOG_PATH)


def main() -> None:
    st.set_page_config(page_title="Room Furniture Recommender", page_icon="🛋️")
    st.title("Room Furniture Recommender")
    st.write(
        "Upload 2–4 photos of a bedroom or living room, add its size and "
        "your budget, and get furniture suggestions that actually fit."
    )

    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())

    uploaded_files = st.file_uploader(
        "Room photos (2–4)",
        type=["jpg", "jpeg", "png", "webp"],
        accept_multiple_files=True,
    )

    if uploaded_files:
        columns = st.columns(min(len(uploaded_files), 4))
        for column, uploaded_file in zip(columns, uploaded_files):
            column.image(uploaded_file, caption=uploaded_file.name)

    with st.form("room_details"):
        room_type_label = st.selectbox("Room type", ["Bedroom", "Living room"])
        length_col, width_col = st.columns(2)
        room_length_ft = length_col.number_input(
            "Room length (ft)", min_value=6.0, max_value=40.0, value=12.0, step=0.5
        )
        room_width_ft = width_col.number_input(
            "Room width (ft)", min_value=6.0, max_value=40.0, value=10.0, step=0.5
        )
        budget = st.number_input(
            "Total budget ($)", min_value=100.0, max_value=20000.0, value=1500.0, step=50.0
        )
        preferred_style = st.selectbox("Preferred style", STYLES)
        consent = st.checkbox(
            "Save my thumbs-up/down ratings (not my photos) to improve recommendations"
        )
        submitted = st.form_submit_button("Get recommendations")

    if submitted:
        if not uploaded_files or not (2 <= len(uploaded_files) <= 4):
            st.error("Please upload between 2 and 4 room photos.")
            return

        room_type = "bedroom" if room_type_label == "Bedroom" else "living_room"
        photo_bytes = [uploaded_file.getvalue() for uploaded_file in uploaded_files]
        analysis = analyze_photos(photo_bytes, preferred_style)
        recommendations = recommend(
            get_catalog(),
            room_type=room_type,
            room_length_ft=room_length_ft,
            room_width_ft=room_width_ft,
            budget=budget,
            preferred_style=preferred_style,
        )

        st.session_state.analysis = analysis
        st.session_state.recommendations = recommendations
        st.session_state.room_inputs = {
            "room_type": room_type,
            "room_length_ft": room_length_ft,
            "room_width_ft": room_width_ft,
            "budget": budget,
            "preferred_style": preferred_style,
            "consent": consent,
        }

    recommendations = st.session_state.get("recommendations")
    if recommendations is None:
        return

    st.subheader("Room analysis")
    st.json(st.session_state.analysis)

    st.subheader("Recommendations")
    if not recommendations:
        st.warning(
            "Nothing in the catalog fits that room and budget. "
            "Try a larger budget or check the room measurements."
        )
        return

    total = sum(rec.item.price for rec in recommendations)
    inputs = st.session_state.room_inputs
    st.write(
        f"**{len(recommendations)} suggestions · estimated total ${total:,.0f} "
        f"of ${inputs['budget']:,.0f} budget**"
    )

    for rank, rec in enumerate(recommendations, start=1):
        item = rec.item
        with st.container(border=True):
            st.markdown(f"### {rank}. {item.name}")
            st.write(rec.reason)
            st.write(
                f"**Size:** {item.width_ft:.1f} × {item.depth_ft:.1f} ft · "
                f"**Price:** ${item.price:,.0f} · **Style:** {item.style}"
            )

            up_col, down_col, _ = st.columns([1, 1, 4])
            rating = None
            if up_col.button("👍", key=f"up-{item.item_id}"):
                rating = 1
            if down_col.button("👎", key=f"down-{item.item_id}"):
                rating = -1

            if rating is not None:
                saved = log_feedback(
                    FEEDBACK_PATH,
                    consent=inputs["consent"],
                    session_id=st.session_state.session_id,
                    room_type=inputs["room_type"],
                    room_length_ft=inputs["room_length_ft"],
                    room_width_ft=inputs["room_width_ft"],
                    budget=inputs["budget"],
                    preferred_style=inputs["preferred_style"],
                    item=item,
                    rank=rank,
                    rating=rating,
                )
                if saved:
                    st.success("Thanks — rating saved for model training.")
                else:
                    st.info(
                        "Rating noted for this session only. Tick the consent "
                        "box before submitting to save ratings for training."
                    )


if __name__ == "__main__":
    main()
