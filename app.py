import io, re, subprocess, tempfile, zipfile
from pathlib import Path
import fitz  # PyMuPDF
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

        # A page with text starts a new room; pages with only images join the previous room.
        groups = []  # [room_number, [page indexes]]
        for i, page in enumerate(pdf):
            text = page.get_text().strip()
            if text or not groups:
                room = re.sub(r"[^\w-]+", "_", text.split("\n")[0]) if text else "unknown"
                groups.append([room, [i]])
            else:
                groups[-1][1].append(i)

        buf, used = io.BytesIO(), {}
        with zipfile.ZipFile(buf, "w") as z:
            for room, pages in groups:
                name = f"{building}-{floor}-{room}"
                used[name] = used.get(name, 0) + 1
                if used[name] > 1:
                    name += f"_{used[name]}"
                out = fitz.open()
                for p in pages:
                    out.insert_pdf(pdf, from_page=p, to_page=p)
                z.writestr(name + ".pdf", out.tobytes())

    st.success(f"Created {len(groups)} documents")
    st.download_button("Download ZIP", buf.getvalue(), "rooms.zip", "application/zip")
