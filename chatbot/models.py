import os
from django.db import models

class ExcelDocument(models.Model):
    file = models.FileField(upload_to='excel_files/')
    original_name = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    parsed_data = models.JSONField(default=dict, blank=True)
    total_sheets = models.IntegerField(default=0)
    total_rows = models.IntegerField(default=0)
    chunk_count = models.IntegerField(default=0)

    def __str__(self):
        return self.original_name

class ChatMessage(models.Model):
    SENDER_CHOICES = (
        ('user', 'User'),
        ('assistant', 'Assistant'),
    )
    document = models.ForeignKey(ExcelDocument, on_delete=models.CASCADE, related_name='messages', null=True, blank=True)
    sender = models.CharField(max_length=10, choices=SENDER_CHOICES)
    content = models.TextField()
    context_used = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.sender}: {self.content[:50]}"
