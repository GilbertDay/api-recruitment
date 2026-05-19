from django.urls import path
from apps.rag_upload.views.rag_upload_controller import upload_pdf

urlpatterns = [
    path('upload', upload_pdf),
]