from django.urls import path

from apps.recruitment.views.application_controller import ApplicationController
from apps.recruitment.views.cv_extract_controller import CvExtractController
from apps.recruitment.views.knowledge_base_controller import KnowledgeBaseContentController, KnowledgeBaseSyncController
from apps.recruitment.views.final_scoring_controller import FinalScoringController, FinalScoringByPositionController
from apps.recruitment.views.knowledge_base_chat_controller import KnowledgeBaseChatController

urlpatterns = [
    path("applicants/parse-cv", CvExtractController.as_view()),
    path("applicants", ApplicationController.as_view()),
    path("knowledge-base/content", KnowledgeBaseContentController.as_view()),
    path("knowledge-base/sync", KnowledgeBaseSyncController.as_view()),
    path("final-scoring/position/<uuid:position_id>", FinalScoringByPositionController.as_view()),
    path("final-scoring/<uuid:application_id>", FinalScoringController.as_view()),
    path("knowledge-base/chat", KnowledgeBaseChatController.as_view()),
]
