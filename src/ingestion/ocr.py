"""OCR local. Moteur choisi par OCR_ENGINE (tesseract par défaut ; easyocr pour le benchmark)."""
import io

from PIL import Image

_easy = None


def ocr_image(img: Image.Image, engine="tesseract", lang="fra") -> str:
    if engine == "tesseract":
        import pytesseract
        return pytesseract.image_to_string(img, lang=lang).strip()
    if engine == "easyocr":
        global _easy
        import easyocr, numpy as np
        _easy = _easy or easyocr.Reader(["fr"], gpu=False)
        return "\n".join(_easy.readtext(np.asarray(img.convert("RGB")), detail=0, paragraph=True)).strip()
    raise ValueError(engine)


def ocr_page(page, engine="tesseract", dpi=200) -> str:
    pix = page.get_pixmap(dpi=dpi)
    return ocr_image(Image.open(io.BytesIO(pix.tobytes("png"))), engine)
