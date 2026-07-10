import tempfile

import pytesseract
from pypdf import PdfReader
from PIL import Image

def load(path : str) -> str:

    # Load the PDF file
    reader = PdfReader(path)
    texto_extraido = []
    
    for page in reader.pages:
        
        texto_extraido.extend(page.extract_text())

        for image_file_object in page.images:

            with tempfile.NamedTemporaryFile(mode="wb", delete=True) as temp_file:
                temp_file.write(image_file_object.data)
                
                imagem = Image.open(temp_file.name)

                texto_extraido.extend(pytesseract.image_to_string(imagem, lang="por+eng"))

    return "".join(texto_extraido)
