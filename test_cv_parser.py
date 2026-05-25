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

    url = f"{BASE_URL}/upload/?include_raw=true"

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

