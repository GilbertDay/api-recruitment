from django.urls import path
from apps.pdf_parser.views import PDFParserController

urlpatterns = [
    path(
        'upload/',
        PDFParserController.as_view(),
        {'action': 'upload'},
        name='pdf_parser_upload',
    ),
    path(
        'parse-text/',
        PDFParserController.as_view(),
        {'action': 'parse-text'},
        name='pdf_parser_parse_text',
    ),
]
