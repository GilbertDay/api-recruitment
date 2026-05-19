import os
import uuid

from django.conf import settings
from django.core.files.storage import default_storage

from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from apps.rag_upload.services.pdf_service import extract_pdf_text
from apps.rag_upload.services.embedding_service import get_embedding
from apps.rag_upload.services.qdrant_service import (
    create_collection,
    insert_points
)


@api_view(['GET'])
def index(request):
    return Response({
        'message': 'oke'
    })

@api_view(['POST'])
def upload_pdf(request):

    uploaded_file = request.FILES.get('file')

    if not uploaded_file:
        return Response({
            'error': 'File wajib diupload'
        }, status=status.HTTP_400_BAD_REQUEST)

    # simpan file
    file_path = default_storage.save(
        f"documents/{uploaded_file.name}",
        uploaded_file
    )

    full_path = os.path.join(settings.MEDIA_ROOT, file_path)

    # extract text
    text = extract_pdf_text(full_path)

    if not text:
        return Response({
            'error': 'Gagal membaca PDF'
        }, status=status.HTTP_400_BAD_REQUEST)

    # chunking
    chunks = chunk_text(text)

    # create collection
    create_collection()

    points = []

    for index, chunk in enumerate(chunks):

        embedding = get_embedding(chunk)

        if not embedding:
            continue

        points.append({
            "id": str(uuid.uuid4()),
            "vector": embedding,
            "payload": {
                "text": chunk,
                "source": uploaded_file.name,
                "chunk_index": index
            }
        })

    if not points:
        return Response({
            'error': 'Tidak ada embedding valid'
        }, status=status.HTTP_400_BAD_REQUEST)

    response = insert_points(points)

    if response.status_code not in [200, 201]:
        return Response({
            'error': 'Gagal insert ke Qdrant',
            'detail': response.text
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return Response({
        'message': 'PDF berhasil diproses',
        'chunks': len(points)
    })


def chunk_text(text, size=500):
    return [
        text[i:i + size]
        for i in range(0, len(text), size)
    ]