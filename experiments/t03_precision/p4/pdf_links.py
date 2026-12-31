"""Make Chromium's local PDF links portable within the repository."""

from io import BytesIO
import os
from pathlib import Path
from urllib.parse import unquote, urlsplit
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, TextStringObject

base = Path(__file__).resolve().parent
path = base / "output/pdf/T03-P4.pdf"
writer = PdfWriter(clone_from=PdfReader(BytesIO(path.read_bytes())))
links = destinations = 0
for page in writer.pages:
    for ref in page.get("/Annots", []):
        annot = ref.get_object()
        if "/Dest" in annot:
            assert str(annot["/Dest"]) in writer.named_destinations
            destinations += 1
            continue
        action = annot["/A"]
        url = urlsplit(action["/URI"])
        assert url.scheme == "file"
        source = Path(unquote(url.path)).resolve()
        assert source.is_relative_to(base.parent) and source.is_file()
        action[NameObject("/URI")] = TextStringObject(
            os.path.relpath(source, path.parent)
        )
        links += 1
assert destinations == 5 and links >= 18 and len(writer.pages) == 5
print(f"{links} source links and {destinations} named destinations")
writer.write(path)
