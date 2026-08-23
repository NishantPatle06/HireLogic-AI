import PyPDF2

def extract_text_from_pdf(file_path):
    text = ""
    try:
        with open(file_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)
            for page in reader.pages:
                extracted = page.extract_text()
                if extracted:
                    text += extracted + "\n"
    except Exception as e:
        raise ValueError(f"Failed to read PDF: {str(e)}")
    
    if not text.strip():
        raise ValueError("PDF contains no readable text.")
        
    return text.strip()
