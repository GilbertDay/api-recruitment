from django.urls import path
from apps.ai_chat.views.ai_controller import AIController
from apps.ai_chat.views.refine_cv_controller import RefineCVController
from apps.ai_chat.views.refine_cv_pdf_direct_controller import RefineCVPdfDirectController

urlpatterns = [
    path('chat', AIController.as_view()),
    path('refine-cv', RefineCVController.as_view()),
    path('refine-cv-pdf-direct', RefineCVPdfDirectController.as_view()),
]