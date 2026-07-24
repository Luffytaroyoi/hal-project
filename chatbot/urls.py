from django.urls import path
from . import views

urlpatterns = [
    path('', views.index_view, name='index'),
    path('api/upload/', views.upload_excel_api, name='api_upload'),
    path('api/chat/', views.chat_api, name='api_chat'),
    path('api/document/<int:doc_id>/', views.document_detail_api, name='api_document_detail'),
]
