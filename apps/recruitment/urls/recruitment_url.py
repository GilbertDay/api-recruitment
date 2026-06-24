from django.urls import path

from apps.recruitment.views.application_controller import ApplicationController
from apps.recruitment.views.knowledge_base_controller import KnowledgeBaseSyncController
from apps.recruitment.views.final_scoring_controller import FinalScoringController

urlpatterns = [
    path("applications", ApplicationController.as_view()),
    path("knowledge-base/sync", KnowledgeBaseSyncController.as_view()),
    path("final-scoring/<int:application_id>", FinalScoringController.as_view()),
]
