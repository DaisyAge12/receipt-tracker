from pathlib import Path
from io import BytesIO
import pymupdf
from PIL import Image, ImageOps, ImageEnhance
import pytesseract

def read_image(image):
    image = ImageOps.exif_transpose(image)
    image.thumbnail((2600, 6000))
    image = ImageEnhance.Contrast(ImageOps.grayscale(image)).enhance(1.6)
    return pytesseract.image_to_string(image, lang='eng', config='--psm 6', timeout=30)
def extract_file(receipt_id):
    matches = [p for p in Path('/data/uploads').glob(f'{receipt_id}.*') if p.suffix in ('.pdf','.jpg','.png')]
    if not matches: raise FileNotFoundError('Uploaded scan missing')
    path = matches[0]
    if path.suffix == '.pdf':
        with pymupdf.open(path) as doc:
            if doc.page_count > 5: raise ValueError('PDF exceeds five-page limit')
            output = []
            for page in doc:
                native = page.get_text('text')
                if len(native.strip()) > 120: output.append(native)
                else:
                    pix = page.get_pixmap(matrix=pymupdf.Matrix(2,2), alpha=False)
                    with Image.open(BytesIO(pix.tobytes('png'))) as image:
                        output.append(read_image(image))
            return '\n'.join(output)
    with Image.open(path) as image: return read_image(image)
