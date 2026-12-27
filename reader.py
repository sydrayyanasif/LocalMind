import json, os, shutil, sys, subprocess, tempfile
from pathlib import Path

LEGACY = {".doc":".docx", ".xls":".xlsx", ".ppt":".pptx"}
SUPPORTED = {".pdf", *LEGACY, *LEGACY.values()}
MISSING_LIBRARY = 20
PASSWORD_REQUIRED = 21
TEXT_LIMIT = 22
OCR_REQUIRED = 23
PACKAGES = {".pdf": "pypdf", ".docx": "python-docx", ".pptx": "python-pptx", ".xlsx": "openpyxl"}


class PasswordRequired(Exception):
    pass


class OCRRequired(Exception):
    pass


def ocr_command():
    command = shutil.which("tesseract")
    if command:
        return command
    for root in (os.environ.get("LOCALAPPDATA"), os.environ.get("ProgramFiles")):
        if root:
            candidate = Path(root) / "Tesseract-OCR" / "tesseract.exe"
            if candidate.is_file():
                return str(candidate)
    candidate = Path(__file__).resolve().parent / "ocr-engine" / "tesseract.exe"
    return str(candidate) if candidate.is_file() else None


def ocr_page(document, page_number, command):
    page = document[page_number]
    try:
        width, height = page.get_size()
        if width * height * 4 > 25000000:
            raise ValueError("Scanned page is too large for OCR")
        bitmap = page.render(scale=2)
        try:
            with tempfile.TemporaryDirectory() as folder:
                image = Path(folder) / "page.png"
                bitmap.to_pil().save(image)
                try:
                    result = subprocess.run([command, str(image), "stdout", "-l", "eng"],
                                            capture_output=True, timeout=45, check=True,
                                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
                    raise OCRRequired from exc
                return result.stdout.decode("utf-8", errors="replace").strip()
        finally:
            bitmap.close()
    finally:
        page.close()


def office_command():
    for name in ("soffice", "libreoffice"):
        command = shutil.which(name)
        if command:
            return command
    for root in ("ProgramFiles", "ProgramFiles(x86)"):
        if os.environ.get(root):
            path = Path(os.environ[root]) / "LibreOffice/program/soffice.exe"
            if path.is_file():
                return str(path)
    mac = Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")
    if mac.is_file():
        return str(mac)
    raise FileNotFoundError("Install LibreOffice to import legacy formats")


def extract(p):
    ext = p.suffix.lower()
    if ext in LEGACY:
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / p.with_suffix(LEGACY[ext]).name
            profile = (Path(temp).resolve() / "profile").as_uri()
            subprocess.run([office_command(), f"-env:UserInstallation={profile}",
                            "--headless", "--convert-to", LEGACY[ext][1:],
                            "--outdir", temp, str(p.resolve())],
                           check=True, timeout=60, capture_output=True)
            if not dest.is_file():
                raise ValueError("LibreOffice did not produce a converted file")
            yield from extract(dest)
    elif ext == ".pdf":
        from pypdf import PdfReader
        pdf = PdfReader(p)
        if pdf.is_encrypted and not pdf.decrypt(""):
            raise PasswordRequired
        scanned = 0
        rendered = None
        try:
            for i,page in enumerate(pdf.pages,1):
                text = page.extract_text() or ""
                if not text.strip() and len(page.images):
                    scanned += 1
                    command = ocr_command()
                    if not command or scanned > 30:
                        raise OCRRequired
                    if rendered is None:
                        import pypdfium2
                        rendered = pypdfium2.PdfDocument(p)
                    text = ocr_page(rendered, i-1, command)
                    if not text:
                        raise OCRRequired
                    yield f"page {i} (OCR)", text
                else:
                    yield f"page {i}", text
        finally:
            if rendered is not None:
                rendered.close()
    elif ext == ".docx":
        from docx import Document
        doc = Document(p)
        yield "body", "\n".join(x.text for x in doc.paragraphs)
        for i,t in enumerate(doc.tables,1):
            yield f"table {i}", "\n".join(" | ".join(c.text for c in r.cells) for r in t.rows)
    elif ext == ".pptx":
        from pptx import Presentation
        def lines(shapes):
            for s in shapes:
                if s.has_text_frame:
                    yield s.text
                if s.has_table:
                    for row in s.table.rows:
                        yield " | ".join(c.text for c in row.cells)
                if hasattr(s,"shapes"):
                    yield from lines(s.shapes)
        for i,slide in enumerate(Presentation(p).slides,1):
            yield f"slide {i}", "\n".join(lines(slide.shapes))
    elif ext == ".xlsx":
        from openpyxl import load_workbook
        book = load_workbook(p,read_only=True,data_only=True,keep_links=False)
        try:
            for sheet in book:
                header = None
                for i,row in enumerate(sheet.values,1):
                    if not any(v is not None for v in row):
                        continue
                    if header is None:
                        header = row
                        yield f"{sheet.title} row {i}", " | ".join(str(v) for v in row if v is not None)
                    else:
                        yield f"{sheet.title} row {i}", " | ".join(f"{h or j}: {v}" for j,(h,v) in enumerate(zip(header,row),1) if v is not None)
        finally:
            book.close()
    else:
        raise ValueError("Unsupported file")

def main():
    sections = []
    size = 0
    for label,body in extract(Path(sys.argv[1])):
        if body.strip():
            size += len(body)
            if size > 3000000 or len(sections)>=30000:
                sys.exit(TEXT_LIMIT)
            sections.append((label,body))
    print(json.dumps(sections,ensure_ascii=True))


if __name__ == "__main__":
    try:
        main()
    except ImportError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(MISSING_LIBRARY)
    except PasswordRequired:
        sys.exit(PASSWORD_REQUIRED)
    except OCRRequired:
        sys.exit(OCR_REQUIRED)
