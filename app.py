import io

import streamlit as st
from PIL import Image


def save_as_jpeg(image, buffer, quality):
    """Save a JPEG with a safe fallback if optimizer support is unavailable."""
    try:
        image.save(buffer, format="JPEG", quality=quality, optimize=True)
    except OSError:
        image.save(buffer, format="JPEG", quality=quality)


def compress_image_in_memory(uploaded_file, target_size_kb, tolerance_percent=5):
    """
    Compress an image to a target size entirely in memory for web usage.
    Returns a BytesIO object of the compressed image and an info string.
    """
    target_size_bytes = target_size_kb * 1024
    min_acceptable_size = target_size_bytes * (1 - (tolerance_percent / 100))

    try:
        img = Image.open(io.BytesIO(uploaded_file.getvalue()))
    except Exception as exc:
        return None, f"Error opening image: {exc}"

    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")

    # Stage 1: binary search JPEG quality before resizing dimensions.
    min_quality, max_quality = 1, 100
    best_quality = -1
    best_buffer = None

    while min_quality <= max_quality:
        current_quality = (min_quality + max_quality) // 2
        buffer = io.BytesIO()
        save_as_jpeg(img, buffer, current_quality)
        current_size = len(buffer.getvalue())

        if current_size > target_size_bytes:
            max_quality = current_quality - 1
        elif current_size < min_acceptable_size:
            min_quality = current_quality + 1
            best_quality = current_quality
            best_buffer = buffer
        else:
            best_quality = current_quality
            best_buffer = buffer
            break

    if best_buffer is not None and max_quality >= 1:
        best_buffer.seek(0)
        final_size_kb = len(best_buffer.getvalue()) / 1024
        msg = (
            f"Success! Reached {final_size_kb:.2f} KB via quality reduction "
            f"(Quality: {best_quality})."
        )
        return best_buffer, msg

    # Stage 2: resize image dimensions if quality changes alone are not enough.
    min_scale, max_scale = 0.01, 1.0
    best_scale = -1
    baseline_quality = 60

    while (max_scale - min_scale) > 0.01:
        current_scale = (min_scale + max_scale) / 2
        new_width = int(img.width * current_scale)
        new_height = int(img.height * current_scale)

        if new_width == 0 or new_height == 0:
            max_scale = current_scale - 0.01
            continue

        resized_img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        save_as_jpeg(resized_img, buffer, baseline_quality)
        current_size = len(buffer.getvalue())

        if current_size > target_size_bytes:
            max_scale = current_scale
        elif current_size < min_acceptable_size:
            min_scale = current_scale
            best_scale = current_scale
            best_buffer = buffer
        else:
            best_scale = current_scale
            best_buffer = buffer
            break

    if best_buffer is not None:
        best_buffer.seek(0)
        final_size_kb = len(best_buffer.getvalue()) / 1024
        msg = (
            f"Success! Reached {final_size_kb:.2f} KB by scaling to "
            f"{best_scale * 100:.1f}% (Quality: {baseline_quality})."
        )
        return best_buffer, msg

    return None, "Failed: The target size is too small even at 1% scale."


st.set_page_config(
    page_title="Gareeb Ka Image Compressor",
    page_icon=":frame_with_picture:",
)

st.title("Gareeb ka Image Compressor")
st.write(
    "Upload an image and set your exact desired file size. The algorithm will "
    "reduce quality and dimensions to get as close as possible to your target."
)

uploaded_file = st.file_uploader("Choose an image (JPG, PNG)", type=["jpg", "jpeg", "png"])

col1, col2 = st.columns(2)
with col1:
    target_size = st.number_input(
        "Target Size (in KB):",
        min_value=10,
        max_value=10000,
        value=500,
        step=50,
    )
with col2:
    tolerance = st.slider("Tolerance (% under target):", min_value=1, max_value=20, value=5)

if uploaded_file is not None:
    original_size_kb = uploaded_file.size / 1024
    st.info(f"Original File Size: **{original_size_kb:.2f} KB**")

    if st.button("Compress Image", type="primary"):
        with st.spinner("Calculating optimal compression..."):
            result_buffer, message = compress_image_in_memory(
                uploaded_file,
                target_size,
                tolerance,
            )

            if result_buffer:
                st.success(message)
                st.write("### Preview")

                preview_col1, preview_col2 = st.columns(2)
                with preview_col1:
                    st.image(
                        uploaded_file,
                        caption="Original Image",
                        use_container_width=True,
                    )
                with preview_col2:
                    st.image(
                        result_buffer.getvalue(),
                        caption="Compressed Image",
                        use_container_width=True,
                    )

                st.download_button(
                    label="Download Compressed Image",
                    data=result_buffer.getvalue(),
                    file_name=f"compressed_{target_size}kb.jpg",
                    mime="image/jpeg",
                )
            else:
                st.error(message)
