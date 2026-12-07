"""Render PDF pages and medical images into numpy arrays for EasyOCR."""

from pathlib import Path
from typing import List, Tuple

import fitz  # PyMuPDF
import numpy as np
from PIL import Image


def load_document_pages_as_images(file_path: Path, dpi: int = 200) -> Tuple[List[np.ndarray], str]:
    """Load a PDF or image file into a list of RGB numpy arrays."""
    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        images: List[np.ndarray] = []
        with fitz.open(str(file_path)) as doc:
            zoom = dpi / 72.0
            matrix = fitz.Matrix(zoom, zoom)
            for page in doc:
                pix = page.get_pixmap(matrix=matrix, alpha=False)
                img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
                if pix.n == 4:
                    img = img[:, :, :3]
                images.append(img.copy())
        return images, "pdf"

    with Image.open(file_path) as pil_img:
        rgb_img = pil_img.convert("RGB")
        return [np.array(rgb_img)], "image"
