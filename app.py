
import streamlit as st
from detect import detect_cards_from_screenshot
from rummy_ai import suggest_discard, suggest_pickup, parse_hand
import json, os

st.set_page_config(page_title="Rummy AI — Pro", page_icon="🃏", layout="wide")
st.title("🃏 Rummy AI — Pro (Screenshot Auto Mode + Wild Joker + ROI)")

st.markdown("""
Upload a game screenshot and get discard/pickup suggestions.
**Instructions**:
- Put card templates in `templates/` (AH.png, 10S.png, QD.png, 7C.png, JOKER.png).
- If detection fails, crop the hand area manually using ROI inputs or fine-tune threshold.
""")

col1, col2 = st.columns([2,1])
with col1:
    uploaded = st.file_uploader("Upload screenshot", type=["png","jpg","jpeg"])
    threshold = st.slider("Template match threshold", 0.70, 0.99, 0.86, 0.01)
    scales_opt = st.multiselect("Template scales to try (relative)", [0.85,0.9,1.0,1.1,1.15], default=[0.9,1.0,1.1])
    roi_input = st.text_input("ROI (optional) as x,y,w,h", value="") 
    auto_crop_ratio = st.slider("Auto-crop bottom strip ratio", 0.10, 0.5, 0.28, 0.01)
with col2:
    wild_rank = st.selectbox("Wild Joker rank (per-deal). Choose blank if none", [""] + ["A","2","3","4","5","6","7","8","9","10","J","Q","K"])
    top_card = st.text_input("Top of discard pile (optional)", value="")
    run_btn = st.button("Detect & Suggest")

st.markdown("---")
st.write("Templates folder path: `templates/` — upload your card templates there before running the detector.")

if run_btn and uploaded:
    # save uploaded image
    img_path = "/mnt/data/_rummy_upload.png"
    with open(img_path, "wb") as f:
        f.write(uploaded.read())
    st.image(img_path, caption="Uploaded screenshot", use_column_width=True)
    # parse ROI
    roi = None
    if roi_input.strip():
        try:
            parts = [int(p.strip()) for p in roi_input.split(",")]
            if len(parts)==4:
                roi = tuple(parts)
        except:
            st.warning("Invalid ROI. Using auto-crop.")
    try:
        with st.spinner("Detecting cards..."):
            cards = detect_cards_from_screenshot(img_path, templates_dir="templates", threshold=threshold, scales=tuple(scales_opt), roi=roi)
    except Exception as e:
        st.error(f"Detection error: {e}")
        cards = []
    if not cards:
        st.warning("No cards detected. Try lowering threshold, providing ROI, or adding templates.")
    else:
        st.success(f"Detected cards: {cards}")
        hand_text = ", ".join(cards)
        wild = wild_rank.strip().upper() if wild_rank else None
        res = suggest_discard(hand_text, wild)
        st.subheader("AI Suggestions")
        if 'error' in res:
            st.error(res['error'])
        else:
            st.write(f"**Suggested discard:** {res.get('suggest_discard')}")
            st.write(f"**Deadwood points (approx):** {res.get('deadwood_points','N/A')}")
            st.write(f"**Spare printed jokers:** {res.get('spare_jokers',0)}    **Spare wilds:** {res.get('spare_wilds',0)}")
            with st.expander("Detected melds (tentative)"):
                for g in res.get('groups',[]):
                    st.write(f"- {g.get('type','group')}: {g.get('cards')}  (used_jokers={g.get('used_jokers',0)} used_wilds={g.get('used_wilds',0)})")
        if top_card.strip():
            pick = suggest_pickup(hand_text, top_card, wild)
            if pick['pickup']:
                st.success(f"Pick {pick['top']} ✅ — {pick['reason']}")
            else:
                st.info(f"Skip {pick.get('top', top_card)} ❌ — {pick['reason']}")
else:
    if not uploaded:
        st.info("Upload a screenshot to begin.")

st.markdown("---")
st.markdown("## How to create templates quickly")
st.markdown("""
1. Take a clean screenshot of your hand. Crop tightly around the **rank+suit** corner of a card (e.g., top-left corner of the card area).
2. Save as `AH.png`, `10S.png`, `QD.png`, etc. Put them inside `templates/`.
3. If cards appear at multiple sizes, add a couple of scaled template images for the same card (e.g., `7C_90.png`, `7C_110.png`) — the detector will try multiple scales.
""")

