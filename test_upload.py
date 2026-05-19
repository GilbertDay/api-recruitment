import requests
from reportlab.pdfgen import canvas

c = canvas.Canvas("test.pdf")
c.drawString(100, 750, "Hello World this is a test PDF for RAG embedding.")
c.save()

with open("test.pdf", "rb") as f:
    resp = requests.post("http://localhost:8000/api/rag/upload", files={"file": f})
    print(resp.status_code)
    print(resp.text)
