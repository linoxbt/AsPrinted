"""Read the text Publisher stored inside the file, to prove no words were lost."""
import re
import struct
import subprocess
from collections import Counter

import olefile

TOKEN = re.compile(r"[^\W_]+(?:[’'][^\W_]+)*")


def stored_text(path):
    """Text chunks from the Quill contents stream, or None when the stream is absent."""
    with olefile.OleFileIO(path) as ole:
        if not ole.exists("Quill/QuillSub/CONTENTS"):
            return None
        data = ole.openstream("Quill/QuillSub/CONTENTS").read()
    chunks = []
    for i in range(20):  # 20 directory slots of 24 bytes, starting at 0x20
        p = 0x20 + i * 24
        if data[p:p + 2] == b"\x18\x00" and data[p + 12:p + 16] == b"TEXT":
            start, size = struct.unpack("<II", data[p + 16:p + 24])
            chunks.append(data[start:start + size].decode("utf-16le", "replace"))
    return "\n".join(chunks) or None


def tokens(text):
    return Counter(w.lower().replace("’", "'") for w in TOKEN.findall(text))


def missing_words(stored, pdf):
    """Words the file holds more often than the PDF shows. Returns (count, total, sample)."""
    shown = tokens(subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=True).stdout)
    held = tokens(stored)
    gone = held - shown
    return sum(gone.values()), sum(held.values()), sorted(gone)[:12]
