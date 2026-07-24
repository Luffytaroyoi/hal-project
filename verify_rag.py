import os
import sys
import django
import json

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'excel_rag_project.settings')
django.setup()

from django.test import Client
from chatbot.models import ExcelDocument, ChatMessage
from chatbot.services.excel_parser import parse_excel_file
from chatbot.services.rag_engine import RAGEngine

def test_full_rag_pipeline():
    print("=== STARTING E2E RAG INTEGRATION VERIFICATION ===")
    client = Client()
    
    sample_file_path = "sample_merged_headers.xlsx"
    if not os.path.exists(sample_file_path):
        print("Creating sample excel file...")
        from test_excel_parser import create_sample_excel
        sample_file_path = create_sample_excel()

    # 1. Test Upload API
    print("\n1. Testing File Upload API...")
    with open(sample_file_path, 'rb') as fp:
        response = client.post('/api/upload/', {'file': fp})
        
    assert response.status_code == 200, f"Upload failed: {response.content}"
    upload_data = response.json()
    print(f"Upload Response: {upload_data}")
    doc_id = upload_data['document']['id']
    
    # 2. Test Document Detail API (Merged Header Inspection)
    print("\n2. Testing Document Detail API...")
    res_detail = client.get(f'/api/document/{doc_id}/')
    assert res_detail.status_code == 200
    detail_data = res_detail.json()
    
    sheet_names = list(detail_data['sheets'].keys())
    print(f"Sheets Found ({len(sheet_names)}): {sheet_names}")
    for name, sdata in detail_data['sheets'].items():
        print(f"  - Sheet '{name}': Headers = {sdata['headers']}")
        
    assert "Financial_2024" in detail_data['sheets']
    assert "Product_Inventory" in detail_data['sheets']
    fin_headers = detail_data['sheets']['Financial_2024']['headers']
    assert any("Revenue" in h for h in fin_headers)

    # 3. Test RAG Context Retrieval across multiple sheets
    print("\n3. Testing RAG Retrieval across multiple sheets...")
    doc = ExcelDocument.objects.get(pk=doc_id)
    engine = RAGEngine()
    engine.build_index(doc.parsed_data)
    
    query = "Compare revenue in Q1 for North region with inventory stock for Laptop Pro 15"
    retrieved_chunks = engine.retrieve(query, top_k=5)
    print(f"Query: '{query}'")
    print(f"Retrieved {len(retrieved_chunks)} context chunks:")
    for i, c in enumerate(retrieved_chunks):
        print(f"  Chunk {i+1}: {c[:120]}...")

    chunk_text_all = " ".join(retrieved_chunks)
    assert "Financial_2024" in chunk_text_all or "North" in chunk_text_all or "Revenue" in chunk_text_all
    assert "Product_Inventory" in chunk_text_all or "Laptop" in chunk_text_all or "Stock" in chunk_text_all
    print("\nSUCCESS: MULTI-SHEET RETRIEVAL VERIFIED SUCCESSFULLY!")

    # 4. Test Chat API Endpoint
    print("\n4. Testing Chat API Endpoint...")
    chat_payload = {
        "document_id": doc_id,
        "query": "Summarize all worksheets in this workbook."
    }
    res_chat = client.post('/api/chat/', json.dumps(chat_payload), content_type='application/json')
    assert res_chat.status_code == 200
    chat_data = res_chat.json()
    safe_out = chat_data['bot_message']['content'].encode('ascii', errors='ignore').decode('ascii')
    print("Chat API Output:", safe_out[:250], "...")

    print("\n=== ALL E2E TESTS PASSED SUCCESSFULLY! ===")

if __name__ == '__main__':
    test_full_rag_pipeline()
