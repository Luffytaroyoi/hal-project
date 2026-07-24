import os
import json
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .models import ExcelDocument, ChatMessage
from .services.excel_parser import parse_excel_file
from .services.rag_engine import RAGEngine

# Global in-memory cache for active document RAG engines
RAG_CACHE = {}

def get_rag_engine(document_id, parsed_data):
    if document_id not in RAG_CACHE:
        engine = RAGEngine()
        chunk_count = engine.build_index(parsed_data)
        RAG_CACHE[document_id] = (engine, chunk_count)
    return RAG_CACHE[document_id][0]

def index_view(request):
    documents = ExcelDocument.objects.all().order_by('-uploaded_at')
    active_doc = documents.first() if documents.exists() else None
    messages = []
    if active_doc:
        messages = active_doc.messages.all()
    return render(request, 'chatbot/index.html', {
        'documents': documents,
        'active_doc': active_doc,
        'messages': messages,
    })

@csrf_exempt
def upload_excel_api(request):
    if request.method != 'POST' or 'file' not in request.FILES:
        return JsonResponse({'error': 'No file uploaded.'}, status=400)
    
    uploaded_file = request.FILES['file']
    if not (uploaded_file.name.endswith('.xlsx') or uploaded_file.name.endswith('.xls')):
        return JsonResponse({'error': 'Only Excel files (.xlsx, .xls) are supported.'}, status=400)

    doc = ExcelDocument.objects.create(
        file=uploaded_file,
        original_name=uploaded_file.name
    )
    
    try:
        parsed_data = parse_excel_file(doc.file.path)
        doc.parsed_data = parsed_data
        doc.total_sheets = parsed_data.get('total_sheets', 0)
        doc.total_rows = parsed_data.get('total_rows', 0)
        
        # Build RAG engine
        engine = RAGEngine()
        chunk_count = engine.build_index(parsed_data)
        doc.chunk_count = chunk_count
        doc.save()
        
        RAG_CACHE[doc.id] = (engine, chunk_count)

        return JsonResponse({
            'success': True,
            'document': {
                'id': doc.id,
                'name': doc.original_name,
                'total_sheets': doc.total_sheets,
                'total_rows': doc.total_rows,
                'chunk_count': doc.chunk_count,
                'sheets': list(parsed_data.get('sheets', {}).keys())
            }
        })
    except Exception as e:
        doc.delete()
        return JsonResponse({'error': f'Failed to process Excel file: {str(e)}'}, status=500)

@csrf_exempt
def chat_api(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid request method.'}, status=405)

    try:
        body = json.loads(request.body.decode('utf-8'))
    except Exception:
        body = request.POST

    doc_id = body.get('document_id')
    query = body.get('query', '').strip()
    custom_api_key = body.get('api_key', '').strip()

    if not doc_id:
        return JsonResponse({'error': 'Document ID is required.'}, status=400)
    if not query:
        return JsonResponse({'error': 'Query string cannot be empty.'}, status=400)

    doc = get_object_or_404(ExcelDocument, pk=doc_id)
    
    # Save User message
    user_msg = ChatMessage.objects.create(
        document=doc,
        sender='user',
        content=query
    )

    # Get/Build RAG Engine
    engine = get_rag_engine(doc.id, doc.parsed_data)
    
    # Retrieve matching context chunks
    context_chunks = engine.retrieve(query, top_k=15)
    
    # Query Gemini API
    bot_response_text = engine.query_llm(query, context_chunks, custom_api_key=custom_api_key)

    # Save Assistant message
    assistant_msg = ChatMessage.objects.create(
        document=doc,
        sender='assistant',
        content=bot_response_text,
        context_used=context_chunks
    )

    return JsonResponse({
        'success': True,
        'user_message': {
            'id': user_msg.id,
            'content': user_msg.content,
            'created_at': user_msg.created_at.strftime('%H:%M:%S')
        },
        'bot_message': {
            'id': assistant_msg.id,
            'content': assistant_msg.content,
            'context_used': context_chunks,
            'created_at': assistant_msg.created_at.strftime('%H:%M:%S')
        }
    })

def document_detail_api(request, doc_id):
    doc = get_object_or_404(ExcelDocument, pk=doc_id)
    parsed = doc.parsed_data or {}
    sheets_summary = {}
    
    for sheet_name, sheet_data in parsed.get('sheets', {}).items():
        sheets_summary[sheet_name] = {
            'headers': sheet_data.get('headers', []),
            'sample_rows': sheet_data.get('rows', [])[:10],
            'total_rows': len(sheet_data.get('rows', [])),
            'summary': sheet_data.get('summary', '')
        }

    return JsonResponse({
        'id': doc.id,
        'name': doc.original_name,
        'total_sheets': doc.total_sheets,
        'total_rows': doc.total_rows,
        'chunk_count': doc.chunk_count,
        'uploaded_at': doc.uploaded_at.strftime('%Y-%m-%d %H:%M'),
        'sheets': sheets_summary
    })
