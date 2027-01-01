"""Extract numerical lane profiles from one specific public instructor PDF, without publishing the photo."""

import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "experiments/pcr/v1/guide34.csv"


def extract(pdf):
    kit = json.loads((ROOT / "library/assemblies/pcr-v1.json").read_text())
    if sha256(pdf.read_bytes()).hexdigest() != kit["pdf_sha256"]:
        raise ValueError("Expected the October 2025 v2.3 instructor PDF")
    with TemporaryDirectory() as directory:
        target = Path(directory) / "page"
        subprocess.run(
            [
                "pdftoppm",
                "-png",
                "-f",
                "34",
                "-l",
                "34",
                "-r",
                "115",
                "-singlefile",
                str(pdf.resolve()),
                str(target),
            ],
            check=True,
        )
        with Image.open(target.with_suffix(".png")) as image:
            if image.size != (978, 1265):
                raise ValueError("PDF raster size")
            pic = np.asarray(image.convert("RGB"), dtype=np.int16)
    # ROI covers the lower three resolved ladder marks in the 300–766 bp window.
    # Subtracting blue excludes white type. Do not use the answer table below the photo.
    values = pic[:, :, 1] - pic[:, :, 2]
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["row_px", "L", "A", "B", "H", "D"])
    for y in range(348, 411):
        writer.writerow(
            [
                y,
                *[
                    float(np.median(values[y, x - 23 : x + 23]))
                    for x in (240, 357, 475, 590, 706)
                ],
            ]
        )
    return buffer.getvalue().encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--check", action="store_true")
    opts = parser.parse_args()
    data = extract(opts.pdf)
    if opts.check:
        if DEST.read_bytes() != data:
            raise SystemExit("Different extraction")
    else:
        with DEST.open("xb") as f:
            f.write(data)
    print(sha256(data).hexdigest())
