from django.urls import path
from apps.ai_chat.views.ai_controller import AIController

urlpatterns = [
    path('chat', AIController.as_view()),
]