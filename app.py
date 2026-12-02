import io, re, subprocess, tempfile, zipfile
from pathlib import Path
import pymupdf as fitz  # PyMuPDF
import streamlit as st

st.title("Room Document Splitter")
building = st.selectbox("Building", ["CPN2", "CPN3"])
floor = st.selectbox("Floor", [1, 2, 3, 4])
upload = st.file_uploader("Document", type=["pdf", "doc", "docx"])

if upload and st.button("Split"):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / upload.name
        src.write_bytes(upload.getvalue())
        if src.suffix.lower() != ".pdf":  # convert Word -> PDF with LibreOffice
            subprocess.run(["soffice", "--headless", "--convert-to", "pdf",
                            "--outdir", tmp, str(src)], check=True)
            src = src.with_suffix(".pdf")
        pdf = fitz.open(src)

        # Walk the content top-to-bottom. Text starts a new room; images join the current room,
        # even when the room continues onto the next page or starts mid-page.
        groups = []  # [room_number, {page_index: [y_top, y_bottom]}]
        for i, page in enumerate(pdf):
            items = [(b[1], b[3], b[4].strip()) for b in page.get_text("blocks") if b[6] == 0 and b[4].strip()]
            items += [(im["bbox"][1], im["bbox"][3], None) for im in page.get_image_info()]
            for top, bottom, text in sorted(items, key=lambda x: x[0]):
                if text or not groups:
                    room = re.sub(r"[^\w-]+", "_", text.split("\n")[0]).strip("_") if text else "unknown"
                    groups.append([room, {}])
                span = groups[-1][1].setdefault(i, [top, bottom])
                span[0], span[1] = min(span[0], top), max(span[1], bottom)

        buf, used = io.BytesIO(), {}
        with zipfile.ZipFile(buf, "w") as z:
            for room, spans in groups:
                name = f"{building}-{floor}-{room}"
                used[name] = used.get(name, 0) + 1
                if used[name] > 1:
                    name += f"_{used[name]}"
                out = fitz.open()
                for p, (top, bottom) in spans.items():  # crop each page to this room's part
                    w = pdf[p].rect.width
                    clip = fitz.Rect(0, max(top - 10, 0), w, min(bottom + 10, pdf[p].rect.height))
                    out.new_page(width=w, height=clip.height).show_pdf_page(
                        fitz.Rect(0, 0, w, clip.height), pdf, p, clip=clip)
                z.writestr(name + ".pdf", out.tobytes())

    st.success(f"Created {len(groups)} documents")
    st.download_button("Download ZIP", buf.getvalue(), "rooms.zip", "application/zip")
