"""
Script untuk testing API PDF Parser CV.

Cara pakai:
    python test_cv_parser.py <path_to_cv.pdf>

Contoh:
    python test_cv_parser.py ./sample_cv.pdf
"""
import sys
import json
import requests

BASE_URL = "http://127.0.0.1:8000/api/pdf-parser"


def test_upload_pdf(file_path: str):
    """Test upload PDF dan lihat hasil parsing."""
    print(f"\n{'='*60}")
    print(f"📄 Testing PDF Upload: {file_path}")
    print(f"{'='*60}\n")

    url = f"{BASE_URL}/upload/?include_raw=false"

    try:
        with open(file_path, 'rb') as f:
            files = {'file': (file_path.split('/')[-1], f, 'application/pdf')}
            response = requests.post(url, files=files)

        print(f"Status Code: {response.status_code}")
        data = response.json()
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return data

    except FileNotFoundError:
        print(f"❌ File tidak ditemukan: {file_path}")
    except requests.ConnectionError:
        print("❌ Tidak bisa terhubung ke server. Pastikan `python manage.py runserver` sudah berjalan.")
    except Exception as e:
        print(f"❌ Error: {e}")


def test_parse_text():
    """Test parsing raw text CV (tanpa PDF)."""
    print(f"\n{'='*60}")
    print("📝 Testing Parse Raw Text")
    print(f"{'='*60}\n")

    url = f"{BASE_URL}/parse-text/"

    sample_cv_text = """
John Doe
john.doe@email.com
+62 812-3456-7890
Jakarta, Indonesia
linkedin.com/in/johndoe
github.com/johndoe

Summary
Experienced Full Stack Developer with 5+ years of experience in web development.
Passionate about building scalable applications and mentoring junior developers.

Experience
Senior Full Stack Developer
PT Technology Indonesia
January 2022 - Present
- Led development of microservices architecture serving 1M+ users
- Mentored team of 5 junior developers
- Implemented CI/CD pipeline reducing deployment time by 60%

Full Stack Developer
PT Startup Digital
March 2019 - December 2021
- Developed RESTful APIs using Django and FastAPI
- Built responsive front-end with React and TypeScript
- Optimized database queries resulting in 40% performance improvement

Education
Universitas Indonesia
S1 Teknik Informatika
2015 - 2019
- GPA: 3.85/4.00
- Best Graduate Award

Skills
Programming: Python, JavaScript, TypeScript, Go
Framework: Django, FastAPI, React, Next.js
Database: PostgreSQL, MongoDB, Redis
DevOps: Docker, Kubernetes, AWS, GCP

Certifications
- AWS Certified Solutions Architect
- Google Cloud Professional Data Engineer

Languages
- Bahasa Indonesia (Native)
- English (Professional)
- Japanese (Conversational)

Projects
E-Commerce Platform
- Built full-stack e-commerce with Django + React
- Integrated payment gateway (Midtrans, Xendit)
- Handled 10K+ concurrent users

AI Chatbot
- Developed RAG-based chatbot using LangChain
- Integrated with Qdrant vector database
"""

    try:
        response = requests.post(
            url,
            json={'text': sample_cv_text},
            headers={'Content-Type': 'application/json'}
        )

        print(f"Status Code: {response.status_code}")
        data = response.json()
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return data

    except requests.ConnectionError:
        print("❌ Tidak bisa terhubung ke server. Pastikan `python manage.py runserver` sudah berjalan.")
    except Exception as e:
        print(f"❌ Error: {e}")


if __name__ == '__main__':
    if len(sys.argv) > 1:
        # Test dengan file PDF
        test_upload_pdf(sys.argv[1])
    else:
        # Test dengan raw text
        print("💡 Tidak ada file PDF yang diberikan, testing dengan raw text...")
        print("   Untuk test PDF: python test_cv_parser.py <path_to_cv.pdf>")
        test_parse_text()
