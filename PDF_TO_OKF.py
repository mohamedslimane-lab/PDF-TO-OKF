import streamlit as st
import base64
import io
import re
from datetime import datetime, timezone
from pathlib import Path

import pdfplumber
from okflib import Bundle
from okflib.trust import Source, Stamp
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
# PDF TO OKF CONVERSION
# ==========================================

FUNCTION = re.compile(r"^Verified, SKZ \d+, CCU - \[SKZ (\d+)\] (.+)$")
VARIANT = re.compile(r"^Verified, CCU - \[SKZ (\d+)\] (.+)$")
PARAMETER = re.compile(r"^(\w+) = (.+)$")
HEADING = re.compile(r"^\d+(\.\d+)+ \S")


def read_lines(pdf_file, warnings, keep_covered=False):
    """Yield (page, line). Skips page margins and text hidden under FreeText boxes."""
    with pdfplumber.open(pdf_file) as pdf:
        for number, page in enumerate(pdf.pages, 1):
            boxes = [] if keep_covered else [
                a for a in (page.annots or [])
                if getattr(a["data"].get("Subtype"), "name", "") == "FreeText"
            ]

            def visible(obj):
                if obj.get("object_type") != "char":
                    return True
                x = (obj["x0"] + obj["x1"]) / 2
                y = (obj["top"] + obj["bottom"]) / 2
                if not 75 < y < page.height - 65:  # header and footer
                    return False
                return not any(b["x0"] <= x <= b["x1"] and b["top"] <= y <= b["bottom"] for b in boxes)

            if boxes:
                warnings.append(f"Page {number}: skipping text under {len(boxes)} box(es). Please check.")
            for line in (page.filter(visible).extract_text() or "").splitlines():
                yield number, line.strip()


def parse(lines, warnings):
    """Group lines into protection functions and their parameter variants."""
    functions, current, variant, chapter = [], None, None, ""
    for page, line in lines:
        if HEADING.match(line):
            chapter, current, variant = line, None, None
        elif m := FUNCTION.match(line):
            current = {"skz": m[1], "title": m[2], "chapter": chapter, "page": page,
                       "body": [], "modules": "", "variants": []}
            functions.append(current)
            variant = None
        elif current is None:
            if line:
                warnings.append(f"Page {page}: not assigned to a function: {line!r}")
        elif (m := VARIANT.match(line)) and m[1] == current["skz"]:
            variant = {"name": m[2], "params": {}, "modules": ""}
            current["variants"].append(variant)
        elif line.startswith("Equipment modules"):
            (variant or current)["modules"] = line.removeprefix("Equipment modules").strip()
        elif variant and (m := PARAMETER.match(line)):
            variant["params"][m[1]] = m[2]
        elif variant:
            warnings.append(f"Page {page}: not recognised in variant {variant['name']}: {line!r}")
        else:
            current["body"].append(line)
    return functions


def body_markdown(function):
    out, section = [], "description"
    text = []
    for line in function["body"]:
        if line in ("Criterion:", "Protective reaction:"):
            section = line[:-1]
            out += ["", f"# {section}", ""]
        elif section == "description":
            text.append(line)
        else:
            out.append(f"- {line}")
    out = [" ".join(text)] + out

    if function["variants"]:
        names = list(dict.fromkeys(k for v in function["variants"] for k in v["params"]))
        header = ["Variant", *names, "Equipment modules"]
        out += ["", "# Parameters", "", "| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
        for v in function["variants"]:
            row = [v["name"], *(v["params"].get(k, "") for k in names), v["modules"] or "not stated"]
            out.append("| " + " | ".join(row) + " |")
    return "\n".join(out) + "\n"


def convert_pdf_to_okf(pdf_bytes, file_name):
    """Return (OKF text, number of functions, warnings)."""
    warnings = []
    functions = parse(read_lines(io.BytesIO(pdf_bytes), warnings), warnings)
    if not functions:
        raise ValueError("No protection functions found. Check that the layout matches.")

    parts, chapter = [], None
    for f in functions:
        if f["chapter"] != chapter:
            chapter = f["chapter"]
            parts.append(f"# {chapter or 'Protection functions'}")
        body = re.sub(r"(?m)^# ", "### ", body_markdown(f))
        parts.append(f"## {f['title']} (SKZ {f['skz']})\n\n"
                     f"Equipment modules: {f['modules'] or 'not stated'}\n\n{body.strip()}")

    concept = Bundle().create(
        Path(file_name).stem,
        type="Protection Function Collection",
        title=Path(file_name).stem,
        description=f"Protection functions extracted from {file_name}.",
        body="\n\n".join(parts) + "\n",
        status="stable",
        sources=[Source(id="source-pdf", resource=file_name)],
        generated=Stamp(by="process:pdf_to_okf", at=datetime.now(timezone.utc).replace(microsecond=0)),
        **{"x-siemens-polarion-status": "Verified"},
    )
    return concept.to_text(), len(functions), warnings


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
# PDF TO OKF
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
            try:
                st.session_state["result"] = (
                    uploaded_file.file_id,
                    convert_pdf_to_okf(uploaded_file.getvalue(), uploaded_file.name)
                )
            except Exception as error:
                st.session_state.pop("result", None)
                st.error(f"Conversion failed: {error}")

    # The result is kept in the session, so it stays visible after a download
    result = st.session_state.get("result")

    if result and result[0] == uploaded_file.file_id:

        okf_text, count, warnings = result[1]

        st.success(f"Your PDF has been converted successfully! {count} function(s) found.")

        if warnings:
            with st.expander(f"⚠ Please check: {len(warnings)} warning(s)", expanded=True):
                st.text("\n".join(warnings))

        left, center, right = st.columns([1, 1, 1])

        with center:
            st.download_button(
                label="⬇ Download OKF",
                data=okf_text.encode("utf-8"),
                file_name=f"{Path(uploaded_file.name).stem}.md",
                mime="text/markdown",
                use_container_width=True
            )

else:

    st.markdown(
        '<p style="text-align:center; color:rgba(255,255,255,0.65); font-size:13px; margin-top:15px;">'
        'Upload a PDF to get started.</p>',
        unsafe_allow_html=True
    )