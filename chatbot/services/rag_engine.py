import os
import re
import math
import time
from collections import Counter
from google import genai
from google.genai import types

class RAGEngine:
    def __init__(self, api_key=None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")
        self.chunks = [] # List of dicts: {"text": str, "metadata": dict, "tokens": set}
        self.client = None
        if self.api_key:
            try:
                self.client = genai.Client(api_key=self.api_key)
            except Exception as e:
                print(f"Warning initializing Gemini client: {e}")

    def build_index(self, workbook_data):
        """
        Converts parsed workbook data into searchable chunks with sheet & row context.
        """
        self.chunks = []
        
        # 1. Add Workbook Master Summary
        master_summary = f"Workbook Overview:\nTotal Sheets: {workbook_data['total_sheets']}\nTotal Data Rows: {workbook_data['total_rows']}\nSheets Available:\n"
        for sheet_name, sheet_data in workbook_data["sheets"].items():
            master_summary += f"- Sheet '{sheet_name}': {len(sheet_data['rows'])} rows, Headers: {', '.join(sheet_data['headers'])}\n"
            
        self.chunks.append({
            "text": master_summary,
            "metadata": {"type": "master_summary"},
            "tokens": self._tokenize(master_summary)
        })

        # 2. Add Sheet-level and Row-level Chunks
        for sheet_name, sheet_data in workbook_data["sheets"].items():
            headers = sheet_data["headers"]
            rows = sheet_data["rows"]
            
            # Sheet Summary Chunk
            sheet_chunk = f"Worksheet: '{sheet_name}'\nTotal Rows: {len(rows)}\nColumns/Headers:\n" + "\n".join([f"  - {h}" for h in headers])
            self.chunks.append({
                "text": sheet_chunk,
                "metadata": {"type": "sheet_summary", "sheet": sheet_name},
                "tokens": self._tokenize(sheet_chunk)
            })

            # Row Chunks
            for row in rows:
                row_num = row.get("_row_number", "N/A")
                fields = []
                for h in headers:
                    val = row.get(h)
                    if val is not None:
                        fields.append(f"{h}: {val}")
                        
                row_str = f"[Sheet: {sheet_name} | Row {row_num}] " + " | ".join(fields)
                self.chunks.append({
                    "text": row_str,
                    "metadata": {"type": "row", "sheet": sheet_name, "row_number": row_num},
                    "tokens": self._tokenize(row_str)
                })

        return len(self.chunks)

    def retrieve(self, query, top_k=15):
        """
        Hybrid TF-IDF & keyword relevance search over indexed chunks.
        Always includes master summary and relevant sheet summaries.
        """
        if not self.chunks:
            return []

        query_tokens = self._tokenize(query)
        if not query_tokens:
            return [c["text"] for c in self.chunks[:top_k]]

        scores = []
        for idx, chunk in enumerate(self.chunks):
            type_bonus = 0.0
            chunk_type = chunk["metadata"].get("type")
            sheet_name = chunk["metadata"].get("sheet", "").lower()
            
            if chunk_type == "master_summary" and ("sheet" in query.lower() or "summary" in query.lower() or "all" in query.lower()):
                type_bonus += 2.0
            if sheet_name and sheet_name in query.lower():
                type_bonus += 1.5

            intersection = query_tokens.intersection(chunk["tokens"])
            score = len(intersection) / max(1, math.sqrt(len(query_tokens) * len(chunk["tokens"]))) + type_bonus
            scores.append((score, idx))

        scores.sort(key=lambda x: x[0], reverse=True)
        top_indices = [idx for score, idx in scores[:top_k] if score > 0 or len(scores) <= top_k]
        
        if 0 not in top_indices and self.chunks:
            top_indices.insert(0, 0)

        retrieved_texts = [self.chunks[i]["text"] for i in top_indices]
        return retrieved_texts

    def query_llm(self, query, context_chunks, custom_api_key=None):
        """
        Sends query + retrieved Excel RAG context to Gemini LLM with robust error handling for free tier quotas.
        """
        api_key = custom_api_key or self.api_key
        if not api_key:
            return (
                "⚠️ **Gemini API Key Missing**\n\n"
                "Please enter your Gemini API Key in the settings input box or set the `GEMINI_API_KEY` environment variable."
            )

        try:
            client = genai.Client(api_key=api_key)
        except Exception as err_init:
            return f"Failed to initialize Gemini Client: {str(err_init)}"
        
        context_str = "\n\n".join([f"--- CHUNK {i+1} ---\n{c}" for i, c in enumerate(context_chunks)])

        prompt = f"""
You are an expert Data Analyst Chatbot for Excel spreadsheets. 
You are answering user questions based ONLY on the provided Excel workbook context below.

Key Guidelines:
1. Excel Column Headers may contain hierarchical/merged column paths (e.g. 'Revenue ($) -> Q1', 'Expenses ($) -> Q2', 'Stock Metrics -> Units in Stock').
2. Data may span MULTIPLE worksheets. Pay close attention to '[Sheet: <name>]' tags.
3. If user asks to compare or summarize data across multiple sheets or merged columns, synthesize the values accurately.
4. Always state clearly which Sheet name and Column headers you used to arrive at your answer.
5. If the required information is not found in the context, politely explain what data is present and what is missing.

=== EXCEL WORKBOOK CONTEXT ===
{context_str}

=== USER QUESTION ===
{query}
"""

        # Fast Flash models ideal for free tier quotas
        model_candidates = [
            'gemini-2.5-flash',
            'gemini-2.0-flash',
            'gemini-1.5-flash'
        ]

        last_error = None
        for model_name in model_candidates:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.2,
                    )
                )
                if response and response.text:
                    return response.text
            except Exception as e:
                err_str = str(e)
                if "RESOURCE_EXHAUSTED" in err_str or "429" in err_str:
                    return (
                        "⏳ **Gemini Free Tier Rate Limit Exceeded**\n\n"
                        "Google Gemini's free tier rate limit was reached (typically 15 requests per minute). "
                        "Please wait about **60 seconds** and send your prompt again!"
                    )
                last_error = e
                continue

        return f"Error contacting Gemini API: {str(last_error)}"

    def _tokenize(self, text):
        """Helper to tokenize text into lowercase alphanumeric words."""
        words = re.findall(r'\w+', text.lower())
        return set(words)
