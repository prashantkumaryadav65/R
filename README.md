
Rummy AI — Pro (Screenshot Mode)
================================

This project includes:
- Auto-detection from screenshots using template-matching (OpenCV).
- Wild-joker-per-deal support (select a rank to treat as wilds).
- Printed JOKER support.
- ROI support and auto bottom-strip crop for hand detection.
- Streamlit UI to upload screenshot, tweak detection and get suggestions.

Quick start:
1. pip install -r requirements.txt
2. streamlit run app.py
3. Put card templates (AH.png, 10S.png, etc.) in the templates/ folder before detection.

Templates tips are in the Streamlit app and README.
