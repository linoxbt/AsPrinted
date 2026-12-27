"""LibreOffice and poppler wrappers. Exit code 0 is not proof: every output file is checked."""
import os
import subprocess
import tempfile
from pathlib import Path


class RenderError(RuntimeError):
    pass


def soffice(src, kind, out_dir, timeout=90):
    src, out_dir = Path(src), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    want = out_dir / f"{src.stem}.{kind}"
    if want.resolve() != src.resolve():
        want.unlink(missing_ok=True)
    profile = Path(tempfile.gettempdir()) / f"lo-{os.getpid()}"
    try:
        subprocess.run(
            ["soffice", f"-env:UserInstallation=file://{profile}", "--headless",
             "--convert-to", kind, "--outdir", str(out_dir), str(src)],
            timeout=timeout, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    except subprocess.TimeoutExpired as e:
        raise RenderError(f"LibreOffice took longer than {timeout}s on {src.name}") from e
    if not want.exists() or want.stat().st_size == 0:
        raise RenderError(f"LibreOffice reported no error but wrote no {kind} for {src.name}")
    return want


def page_png(pdf, page=1, dpi=60):
    stem = Path(pdf).with_suffix("")
    out = Path(f"{stem}-p{page}-{dpi}")
    subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(page), "-l", str(page), "-png",
                    "-singlefile", str(pdf), str(out)], check=True)
    return Path(f"{out}.png")


def page_count(pdf):
    text = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=True).stdout
    return int(next(line.split()[-1] for line in text.splitlines() if line.startswith("Pages")))
