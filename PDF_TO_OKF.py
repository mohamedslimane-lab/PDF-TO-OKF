import streamlit as st
import base64
import io

from PIL import Image  # Pillow is already installed together with Streamlit

# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="PDF to OKF Converter",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ==========================================
# LOAD IMAGES
# ==========================================

def image_to_base64(path):
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def clean_logo_to_base64(path, threshold=185, tolerance=20):
    """
    Removes the white / light-grey (checkerboard) background from the logo,
    makes it transparent and crops away the empty border.
    """
    img = Image.open(path).convert("RGBA")
    pixels = img.load()
    width, height = img.size

    for y in range(height):
        for x in range(width):
            r, g, b, a = pixels[x, y]
            is_light = r > threshold and g > threshold and b > threshold
            is_grey = max(r, g, b) - min(r, g, b) < tolerance
            if is_light and is_grey:
                pixels[x, y] = (r, g, b, 0)

    bbox = img.getbbox()  # bounding box of the non-transparent pixels
    if bbox:
        img = img.crop(bbox)

    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode()


background = image_to_base64("image_1.jpg")
logo = clean_logo_to_base64("image_2.png")

# ==========================================
# CUSTOM CSS
# ==========================================

st.markdown(f"""
<style>

/* Hide Streamlit elements */

#MainMenu {{
    visibility: hidden;
}}

footer {{
    visibility: hidden;
}}

header {{
    visibility: hidden;
}}

[data-testid="stSidebar"] {{
    display: none;
}}

/* ==========================================
   BACKGROUND IMAGE
========================================== */

.stApp {{
    background:
        linear-gradient(
            rgba(5, 10, 25, 0.35),
            rgba(5, 10, 25, 0.55)
        ),
        url("data:image/jpeg;base64,{background}");

    background-size: cover;
    background-position: center;
    background-repeat: no-repeat;
    background-attachment: fixed;
}}

.block-container {{
    padding-top: 1rem;
    padding-bottom: 2rem;
    max-width: 100%;
}}

/* ==========================================
   LOGO
========================================== */

.logo-container {{
    position: fixed;
    top: 25px;
    left: 35px;
    z-index: 9999;

    background: transparent !important;
    border: none;
    box-shadow: none;
    padding: 0;
}}

.logo-container img {{
    width: 190px;          /* bigger logo */
    height: auto;          /* keep the aspect ratio, no cut-off text */
    max-width: none;
    display: block;

    background: transparent !important;
    border: none;
    box-shadow: none;

    /* subtle shadow so the logo stays readable on the photo */
    filter: drop-shadow(0 2px 6px rgba(0,0,0,0.45));
}}

/* ==========================================
   MAIN CONTENT
========================================== */

.main-content {{
    max-width: 650px;
    margin: 145px auto 0 auto;
    padding: 45px;

    text-align: center;

    background: rgba(255,255,255,0.10);
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);

    border: 1px solid rgba(255,255,255,0.22);
    border-radius: 25px;

    box-shadow: 0 15px 50px rgba(0,0,0,0.25);
}}

/* ==========================================
   TITLE
========================================== */

.main-title {{
    color: white;
    font-size: 40px;
    font-weight: 800;
    margin-bottom: 12px;
}}

.main-subtitle {{
    color: rgba(255,255,255,0.85);
    font-size: 16px;
    margin-bottom: 20px;
}}

/* ==========================================
   FILE UPLOADER
========================================== */

[data-testid="stFileUploader"] {{
    max-width: 580px;
    margin: 15px auto 0 auto;

    background: rgba(255,255,255,0.10);
    border: 1px dashed rgba(255,255,255,0.55);
    border-radius: 15px;
    padding: 20px;
}}

[data-testid="stFileUploader"] label {{
    color: white !important;
}}

[data-testid="stFileUploader"] section {{
    background: transparent !important;
}}

[data-testid="stFileUploader"] button {{
    background: rgba(255,255,255,0.15);
    color: white;
    border: 1px solid rgba(255,255,255,0.4);
    border-radius: 10px;
}}

/* ==========================================
   CONVERT BUTTON (Siemens teal)
========================================== */

.stButton > button {{
    width: 100%;
    height: 52px;

    background: linear-gradient(
        90deg,
        #009999,
        #00c1b6
    );

    color: white;
    border: none;
    border-radius: 12px;

    font-size: 17px;
    font-weight: 700;

    box-shadow: 0 6px 20px rgba(0,153,153,0.35);
    transition: all 0.3s ease;
}}

.stButton > button:hover {{
    transform: translateY(-3px);

    box-shadow: 0 8px 25px rgba(0,193,182,0.50);

    background: linear-gradient(
        90deg,
        #007a7a,
        #009999
    );

    color: white;
    border: none;
}}

.stButton > button:focus,
.stButton > button:active {{
    color: white !important;
    border: none !important;
    outline: none !important;
}}

/* ==========================================
   DOWNLOAD BUTTON
========================================== */

.stDownloadButton > button {{
    width: 100%;
    height: 52px;

    background: white;
    color: #007a7a;

    border: 2px solid #009999;
    border-radius: 12px;

    font-size: 17px;
    font-weight: 700;
}}

.stDownloadButton > button:hover {{
    background: #009999;
    color: white;
    border: 2px solid #009999;
}}

/* ==========================================
   MOBILE RESPONSIVENESS
========================================== */

@media (max-width: 768px) {{

    .main-content {{
        margin: 110px 15px 0 15px;
        padding: 25px 18px;
    }}

    .main-title {{
        font-size: 29px;
    }}

    .logo-container {{
        top: 15px;
        left: 15px;
    }}

    .logo-container img {{
        width: 130px;
    }}

}}

</style>
""", unsafe_allow_html=True)

# ==========================================
# LOGO
# ==========================================
# HTML is written without indentation: in Markdown, lines indented
# by 4 spaces are shown as a code block instead of being rendered.

st.markdown(
    f'<div class="logo-container"><img src="data:image/png;base64,{logo}" alt="Logo"></div>',
    unsafe_allow_html=True
)

# ==========================================
# MAIN HEADER
# ==========================================

st.markdown("""
<div class="main-content">
<div class="main-title">PDF to OKF</div>
<div class="main-subtitle">Convert your PDF documents into Open Knowledge Format files in seconds.</div>
</div>
""", unsafe_allow_html=True)

# ==========================================
# FILE UPLOAD
# ==========================================

uploaded_file = st.file_uploader(
    "Upload your PDF file",
    type=["pdf"],
    label_visibility="collapsed"
)

# ==========================================
# PDF TO OKF (FRONTEND ONLY)
# ==========================================

if uploaded_file:

    st.markdown(
        '<p style="text-align:center; color:white; font-size:14px;">✓ PDF uploaded successfully</p>',
        unsafe_allow_html=True
    )

    # Middle column keeps the buttons centered under the upload box
    left, center, right = st.columns([1, 1, 1])

    with center:
        convert_clicked = st.button(
            "Convert to OKF",
            use_container_width=True
        )

    if convert_clicked:

        with st.spinner("Converting your PDF..."):

            # ------------------------------------------
            # TODO: your PDF -> OKF conversion goes here
            #
            # Input:  uploaded_file.getvalue()  (PDF bytes)
            #         uploaded_file.name        (file name)
            # Output: set okf_data to the bytes to download
            # ------------------------------------------

            okf_data = None

        if okf_data:

            st.success(
                "Your PDF has been converted successfully!"
            )

            left, center, right = st.columns([1, 1, 1])

            with center:
                st.download_button(
                    label="⬇ Download OKF",
                    data=okf_data,
                    file_name="converted_document.okf",
                    mime="application/octet-stream",
                    use_container_width=True
                )

        else:

            st.info("Conversion is not implemented yet.")

else:

    st.markdown(
        '<p style="text-align:center; color:rgba(255,255,255,0.65); font-size:13px; margin-top:15px;">'
        'Upload a PDF to get started.</p>',
        unsafe_allow_html=True
    )