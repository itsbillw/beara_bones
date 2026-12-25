"""PDF thumbnail generation using pypdfium2."""

import io
import logging

logger = logging.getLogger(__name__)

# In pixels. A page can say it is any size, and drawing a huge one would take more memory than the Pi has.
LONGEST_SIDE = 1000


def generate_pdf_thumbnail(pdf_bytes: bytes, scale: float = 0.5) -> bytes | None:
    """Render the first page of a PDF to PNG bytes."""
    try:
        import pypdfium2 as pdfium
    except ImportError:
        logger.warning("pypdfium2 not installed; skipping thumbnail generation")
        return None

    try:
        pdf = pdfium.PdfDocument(pdf_bytes)
        if len(pdf) == 0:
            return None
        page = pdf[0]
        bitmap = page.render(scale=min(scale, LONGEST_SIDE / max(page.get_size())))
        pil_image = bitmap.to_pil()
        buffer = io.BytesIO()
        pil_image.save(buffer, format="PNG")
        return buffer.getvalue()
    except Exception as exc:
        logger.warning("Failed to generate PDF thumbnail: %s", exc)
        return None
