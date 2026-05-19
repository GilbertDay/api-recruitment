from django.urls import path
from apps.ai_chat.views.ai_controller import AIController, RefineCVController

urlpatterns = [
    path('chat', AIController.as_view()),
    path('refine-cv', RefineCVController.as_view()),
]