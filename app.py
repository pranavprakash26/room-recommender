"""Room Furniture Recommender — Streamlit interface.

Run locally with:
    streamlit run app.py
"""

import uuid

import streamlit as st

from analyze import analyze_photos
from config import load_settings
from feedback import log_feedback
from models import STYLES, RoomInputs
from recommend import load_catalog, recommend

# Typed, validated settings (paths, upload limits, input bounds) come
# from the environment / .env; see config.py and .env.example.
SETTINGS = load_settings()


@st.cache_data
def get_catalog(catalog_path):
    return load_catalog(catalog_path)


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
        f"Room photos ({SETTINGS.min_photos}–{SETTINGS.max_photos})",
        type=["jpg", "jpeg", "png", "webp"],
        accept_multiple_files=True,
    )

    if uploaded_files:
        columns = st.columns(min(len(uploaded_files), SETTINGS.max_photos))
        for column, uploaded_file in zip(columns, uploaded_files):
            column.image(uploaded_file, caption=uploaded_file.name)

    with st.form("room_details"):
        room_type_label = st.selectbox("Room type", ["Bedroom", "Living room"])
        length_col, width_col = st.columns(2)
        # Defaults are clamped so a narrower configured range cannot
        # put a widget's initial value outside its own bounds.
        room_length_ft = length_col.number_input(
            "Room length (ft)",
            min_value=SETTINGS.min_room_ft,
            max_value=SETTINGS.max_room_ft,
            value=min(max(12.0, SETTINGS.min_room_ft), SETTINGS.max_room_ft),
            step=0.5,
        )
        room_width_ft = width_col.number_input(
            "Room width (ft)",
            min_value=SETTINGS.min_room_ft,
            max_value=SETTINGS.max_room_ft,
            value=min(max(10.0, SETTINGS.min_room_ft), SETTINGS.max_room_ft),
            step=0.5,
        )
        budget = st.number_input(
            "Total budget ($)",
            min_value=SETTINGS.min_budget,
            max_value=SETTINGS.max_budget,
            value=min(max(1500.0, SETTINGS.min_budget), SETTINGS.max_budget),
            step=50.0,
        )
        preferred_style = st.selectbox("Preferred style", list(STYLES))
        consent = st.checkbox(
            "Save my thumbs-up/down ratings (not my photos) to improve recommendations"
        )
        submitted = st.form_submit_button("Get recommendations")

    if submitted:
        if not uploaded_files or not (
            SETTINGS.min_photos <= len(uploaded_files) <= SETTINGS.max_photos
        ):
            st.error(
                f"Please upload between {SETTINGS.min_photos} and "
                f"{SETTINGS.max_photos} room photos."
            )
            return

        # One validation point for room inputs (see models.py): the
        # widgets already constrain values, but the model also checks
        # them against the configured bounds, so a settings change can
        # never let an out-of-range room through.
        try:
            room_inputs = RoomInputs(
                room_type=room_type_label,
                room_length_ft=room_length_ft,
                room_width_ft=room_width_ft,
                budget=budget,
                preferred_style=preferred_style,
            ).check_bounds(SETTINGS)
        except ValueError as error:
            st.error(str(error))
            return

        photo_bytes = [uploaded_file.getvalue() for uploaded_file in uploaded_files]
        analysis = analyze_photos(photo_bytes, room_inputs.preferred_style)
        recommendations = recommend(
            get_catalog(SETTINGS.catalog_path),
            room_type=room_inputs.room_type,
            room_length_ft=room_inputs.room_length_ft,
            room_width_ft=room_inputs.room_width_ft,
            budget=room_inputs.budget,
            preferred_style=room_inputs.preferred_style,
            clearance_ft=SETTINGS.fit_clearance_ft,
        )

        st.session_state.analysis = analysis
        st.session_state.recommendations = recommendations
        st.session_state.room_inputs = {
            "room_type": room_inputs.room_type,
            "room_length_ft": room_inputs.room_length_ft,
            "room_width_ft": room_inputs.room_width_ft,
            "budget": room_inputs.budget,
            "preferred_style": room_inputs.preferred_style,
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
            with st.expander(f"Why this ranked here (score {rec.score:.1f})"):
                for line in rec.breakdown.explain():
                    st.write(line)

            up_col, down_col, _ = st.columns([1, 1, 4])
            rating = None
            if up_col.button("👍", key=f"up-{item.item_id}"):
                rating = 1
            if down_col.button("👎", key=f"down-{item.item_id}"):
                rating = -1

            if rating is not None:
                saved = log_feedback(
                    SETTINGS.feedback_path,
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
