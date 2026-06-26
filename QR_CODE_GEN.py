import io
import re
from urllib.parse import urlparse

import segno
import streamlit as st
from PIL import Image, ImageDraw, ImageFilter

st.set_page_config(
    page_title="QR Code Generator",
    page_icon="🔳",
    layout="centered",
)

st.title("🔳 QR Code Generator")
st.caption("Generate clean, branded QR codes locally with an optional circular logo badge.")

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
        max-width: 820px;
    }
    .stButton button, .stDownloadButton button {
        border-radius: 12px;
        font-weight: 600;
    }
    .small-muted {
        color: rgba(127, 127, 127, 0.9);
        font-size: 0.92rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

URL_TYPES = {
    "Website": ("Website URL", "https://example.com"),
    "PDF": ("PDF URL", "https://example.com/file.pdf"),
    "Images": ("Image gallery URL", "https://example.com/gallery"),
    "Video": ("Video URL", "https://example.com/video"),
    "Menu": ("Menu URL", "https://example.com/menu"),
    "Business": ("Business URL", "https://example.com/business"),
    "MP3": ("Audio URL", "https://example.com/audio.mp3"),
    "Apps": ("App URL", "https://example.com/app"),
    "List of Links": ("Links page URL", "https://example.com/links"),
    "Coupon": ("Coupon URL", "https://example.com/coupon"),
    "Text": ("Text / URL", "Hello world"),
}

QR_TYPES = list(URL_TYPES.keys()) + ["WiFi", "vCard"]


def clean_text(value: str) -> str:
    return (value or "").strip()


def slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "qr-code"


def is_valid_http_url(value: str) -> bool:
    try:
        parsed = urlparse(clean_text(value))
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
    except Exception:
        return False


def escape_wifi(value: str) -> str:
    value = clean_text(value)
    return (
        value.replace("\\", "\\\\")
        .replace(";", r"\;")
        .replace(",", r"\,")
        .replace(":", r"\:")
    )


def escape_vcard(value: str) -> str:
    value = clean_text(value)
    return (
        value.replace("\\", "\\\\")
        .replace(";", r"\;")
        .replace(",", r"\,")
        .replace("\n", r"\n")
    )


def build_wifi_payload(values: dict) -> str:
    ssid = escape_wifi(values["ssid"])
    password = escape_wifi(values["password"])
    security = values["security"]
    hidden = values["hidden"]

    parts = [
        f"T:{security}",
        f"S:{ssid}",
    ]
    if security != "nopass":
        parts.append(f"P:{password}")
    if hidden:
        parts.append("H:true")

    return "WIFI:" + ";".join(parts) + ";;"


def build_vcard_payload(values: dict) -> str:
    name = escape_vcard(values["name"])
    phone = escape_vcard(values["phone"])
    email = escape_vcard(values["email"])
    org = escape_vcard(values["org"])
    title = escape_vcard(values["title"])
    url = clean_text(values["url"])

    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"N:{name};;;;" if name else "N:;;;;",
        f"FN:{name}" if name else "FN:",
    ]

    if org:
        lines.append(f"ORG:{org}")
    if title:
        lines.append(f"TITLE:{title}")
    if phone:
        lines.append(f"TEL:{phone}")
    if email:
        lines.append(f"EMAIL:{email}")
    if url:
        lines.append(f"URL:{escape_vcard(url)}")

    lines.append("END:VCARD")
    return "\n".join(lines)


def open_uploaded_logo(uploaded_file):
    if uploaded_file is None:
        return None
    return Image.open(io.BytesIO(uploaded_file.getvalue())).convert("RGBA")


def add_logo_badge(
    qr_img: Image.Image,
    logo_img: Image.Image,
    badge_ratio: float = 0.24,
) -> Image.Image:
    qr_img = qr_img.convert("RGBA")
    canvas = qr_img.copy()

    qr_w, qr_h = canvas.size
    badge_diameter = max(56, int(min(qr_w, qr_h) * badge_ratio))
    
    # Draw a solid white circle background to act as a mask
    x0 = (qr_w - badge_diameter) // 2
    y0 = (qr_h - badge_diameter) // 2
    x1 = x0 + badge_diameter
    y1 = y0 + badge_diameter
    
    badge_draw = ImageDraw.Draw(canvas)
    badge_draw.ellipse((x0, y0, x1, y1), fill=(255, 255, 255, 255))

    # Scale the logo to fit nicely inside the white circle
    inner_logo_ratio = 0.8
    logo_w = max(28, int(badge_diameter * inner_logo_ratio))

    logo = logo_img.copy()
    logo.thumbnail((logo_w, logo_w), Image.Resampling.LANCZOS)
    
    lw, lh = logo.size
    lx = (qr_w - lw) // 2
    ly = (qr_h - lh) // 2
    
    if logo.mode == "RGBA":
        canvas.alpha_composite(logo, (lx, ly))
    else:
        canvas.paste(logo, (lx, ly))

    return canvas


def generate_qr_image(
    payload: str,
    dark: str = "#000000",
    light: str | None = "#FFFFFF",
    scale: int = 10,
    border: int = 4,
    logo_img: Image.Image | None = None,
    logo_size_percent: int = 24,
):
    qr = segno.make(payload, error="h")

    # Ensure minimum 1500px resolution
    w, h = qr.symbol_size(border=border)
    if scale * w < 1500:
        scale = max(scale, int(1500 // w) + 1)

    out = io.BytesIO()
    qr.save(
        out,
        kind="png",
        scale=scale,
        border=border,
        dark=dark,
        light=light,
    )
    out.seek(0)
    img = Image.open(out).convert("RGBA")

    # Generate SVG
    svg_out = io.BytesIO()
    qr.save(svg_out, kind="svg", scale=scale, border=border, dark=dark, light=light)
    svg_bytes = svg_out.getvalue()

    # Generate EPS
    eps_out = io.StringIO()
    qr.save(eps_out, kind="eps", scale=scale, border=border, dark=dark, light=light)
    eps_bytes = eps_out.getvalue().encode("utf-8")

    if logo_img is not None:
        badge_ratio = max(0.18, min(0.30, logo_size_percent / 100))
        img = add_logo_badge(img, logo_img, badge_ratio=badge_ratio)
        
        # Embed logo into SVG
        import base64
        img_w, img_h = img.size
        
        # We also need the white circle mask in the SVG
        badge_diameter = max(56, int(min(img_w, img_h) * badge_ratio))
        inner_logo_ratio = 0.8
        logo_w = max(28, int(badge_diameter * inner_logo_ratio))
        
        logo_copy = logo_img.copy()
        logo_copy.thumbnail((logo_w, logo_w), Image.Resampling.LANCZOS)
        lw, lh = logo_copy.size
        lx = (img_w - lw) // 2
        ly = (img_h - lh) // 2
        
        buf = io.BytesIO()
        logo_copy.save(buf, format="PNG")
        b64_logo = base64.b64encode(buf.getvalue()).decode("utf-8")
        
        cx = img_w // 2
        cy = img_h // 2
        r = badge_diameter // 2
        circle_tag = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="white" />'
        image_tag = f'<image x="{lx}" y="{ly}" width="{lw}" height="{lh}" href="data:image/png;base64,{b64_logo}" />'
        
        svg_str = svg_bytes.decode("utf-8")
        svg_str = svg_str.replace("</svg>", f"{circle_tag}{image_tag}</svg>")
        svg_bytes = svg_str.encode("utf-8")

    return img, svg_bytes, eps_bytes


def image_to_png_bytes(img: Image.Image) -> bytes:
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def validate_form(qr_type_name: str, values: dict) -> list[str]:
    errors = []

    if qr_type_name in URL_TYPES:
        content = clean_text(values.get("content", ""))
        if not content:
            errors.append("Please enter a value.")
        elif qr_type_name != "Text" and not is_valid_http_url(content):
            errors.append("Please enter a valid http:// or https:// URL.")

    elif qr_type_name == "WiFi":
        if not clean_text(values.get("ssid", "")):
            errors.append("SSID is required.")
        if values.get("security") != "nopass" and not clean_text(values.get("password", "")):
            errors.append("Password is required unless security is set to 'nopass'.")

    elif qr_type_name == "vCard":
        if not clean_text(values.get("name", "")):
            errors.append("Full name is required for a vCard.")
        email = clean_text(values.get("email", ""))
        if email and "@" not in email:
            errors.append("Please enter a valid email address.")

        url = clean_text(values.get("url", ""))
        if url and not is_valid_http_url(url):
            errors.append("vCard website must be a valid http:// or https:// URL.")

    return errors


with st.form("qr_form", clear_on_submit=False):
    qr_type_name = st.selectbox("Choose a QR type", QR_TYPES)

    values = {}

    if qr_type_name in URL_TYPES:
        label, placeholder = URL_TYPES[qr_type_name]
        values["content"] = st.text_input(label, value=placeholder)

    elif qr_type_name == "WiFi":
        c1, c2 = st.columns(2)
        values["ssid"] = c1.text_input("SSID", value="MyWiFi")
        values["password"] = c2.text_input("Password", value="", type="password")
        values["security"] = c1.selectbox("Security", ["WPA", "WEP", "nopass"], index=0)
        values["hidden"] = c2.checkbox("Hidden network", value=False)

    elif qr_type_name == "vCard":
        c1, c2 = st.columns(2)
        values["name"] = c1.text_input("Full name", value="John Doe")
        values["phone"] = c2.text_input("Phone", value="+123456789")
        values["email"] = c1.text_input("Email", value="john@example.com")
        values["org"] = c2.text_input("Organization", value="ACME Inc.")
        values["title"] = c1.text_input("Job title", value="")
        values["url"] = c2.text_input("Website", value="https://example.com")

    with st.expander("Branding & appearance", expanded=True):
        logo_file = st.file_uploader(
            "Upload a logo (optional)",
            type=["png", "jpg", "jpeg", "webp"],
            help="The logo will be placed in the center of the QR code.",
        )

        col1, col2 = st.columns(2)
        dark_color = col1.color_picker("Dark modules", value="#000000")
        transparent_bg = col2.checkbox("Transparent background", value=False)

        light_color = st.color_picker(
            "Light background",
            value="#FFFFFF",
            disabled=transparent_bg,
        )

        col3, col4, col5 = st.columns(3)
        scale = col3.slider("Scale", min_value=6, max_value=20, value=10, step=1)
        border = col4.slider("Border", min_value=2, max_value=8, value=4, step=1)
        logo_size = col5.slider("Logo badge size (%)", min_value=18, max_value=30, value=24, step=1)

        if logo_file is not None:
            try:
                preview_logo = open_uploaded_logo(logo_file)
                st.image(preview_logo, caption="Uploaded logo preview", width=140)
            except Exception:
                st.warning("Logo preview could not be loaded, but you can still try generating the QR.")

    submitted = st.form_submit_button("✨ Generate QR Code", type="primary")

if submitted:
    errors = validate_form(qr_type_name, values)

    if errors:
        for err in errors:
            st.error(err)
    else:
        try:
            if qr_type_name in URL_TYPES:
                payload = clean_text(values["content"])
            elif qr_type_name == "WiFi":
                payload = build_wifi_payload(values)
            else:
                payload = build_vcard_payload(values)

            logo_image = open_uploaded_logo(logo_file)
            bg_color = None if transparent_bg else light_color

            qr_image, svg_bytes, eps_bytes = generate_qr_image(
                payload=payload,
                dark=dark_color,
                light=bg_color,
                scale=scale,
                border=border,
                logo_img=logo_image,
                logo_size_percent=logo_size,
            )

            png_bytes = image_to_png_bytes(qr_image)

            st.success("QR code generated successfully.")
            st.image(qr_image, caption="QR preview", width="stretch")

            colA, colB, colC = st.columns(3)
            with colA:
                st.download_button(
                    label="⬇️ Download PNG",
                    data=png_bytes,
                    file_name=f"{slugify(qr_type_name)}-qr.png",
                    mime="image/png",
                )
            
            with colB:
                st.download_button(
                    label="⬇️ Download SVG",
                    data=svg_bytes,
                    file_name=f"{slugify(qr_type_name)}-qr.svg",
                    mime="image/svg+xml",
                )
                
            with colC:
                st.download_button(
                    label="⬇️ Download EPS",
                    data=eps_bytes,
                    file_name=f"{slugify(qr_type_name)}-qr.eps",
                    mime="application/postscript",
                )

        except Exception as e:
            st.error(f"Error generating QR code: {e}")

st.caption("All QR codes are generated locally in-app — no redirects, no third-party QR service, no paywall.")