"""Read the small page-one picture that Publisher saved inside a .pub file."""
import io
import struct

import olefile
from PIL import Image

THUMBNAIL = 17  # PIDSI_THUMBNAIL in the summary information property set
DIB_OFFSET = {0x0F43: 22, 0x0B41: 20, 0x0940: 16}  # StretchDIBits, DIBStretchBlt, DIBBitBlt


def hidden_picture(path):
    """Return the picture as an RGB image, or None when the file has none."""
    if not olefile.isOleFile(path):
        return None
    with olefile.OleFileIO(path) as ole:
        if not ole.exists("\x05SummaryInformation"):
            return None
        data = ole.getproperties("\x05SummaryInformation").get(THUMBNAIL)
    if not isinstance(data, bytes) or len(data) < 40 or struct.unpack("<iI", data[:8]) != (-1, 3):
        return None  # 3 = Windows metafile, the only kind seen in .pub samples so far
    wmf, p = data[16:], 18
    while p + 6 <= len(wmf):
        words, record = struct.unpack("<IH", wmf[p:p + 6])
        if words < 3:
            break
        if record in DIB_OFFSET:
            dib = wmf[p + 6 + DIB_OFFSET[record]:p + words * 2]
            head, _, _, _, bpp = struct.unpack("<IiiHH", dib[:16])
            used = struct.unpack("<I", dib[32:36])[0]
            palette = (used or (1 << bpp)) * 4 if bpp <= 8 else 0
            bmp = b"BM" + struct.pack("<IHHI", 14 + len(dib), 0, 0, 14 + head + palette) + dib
            im = Image.open(io.BytesIO(bmp)).convert("RGB")
            return im.crop((3, 3, im.width - 4, im.height - 4))  # drop Publisher's black frame
        p += words * 2
    return None
