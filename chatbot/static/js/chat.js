let activeDocumentId = null;
let currentDocumentSheets = {};

document.addEventListener('DOMContentLoaded', () => {
    // 1. Restore saved API key
    const savedKey = localStorage.getItem('gemini_api_key') || '';
    if (savedKey) {
        document.getElementById('apiKeyInput').value = savedKey;
    }

    document.getElementById('saveKeyBtn').addEventListener('click', () => {
        const val = document.getElementById('apiKeyInput').value.trim();
        localStorage.setItem('gemini_api_key', val);
        alert('API key saved locally!');
    });

    // 2. Setup Dropzone listeners
    const dropzone = document.getElementById('dropzone');
    const fileInput = document.getElementById('fileInput');

    dropzone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropzone.classList.add('dragover');
    });

    dropzone.addEventListener('dragleave', () => {
        dropzone.classList.remove('dragover');
    });

    dropzone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropzone.classList.remove('dragover');
        if (e.dataTransfer.files.length > 0) {
            handleFileUpload(e.dataTransfer.files[0]);
        }
    });

    fileInput.addEventListener('change', (e) => {
        if (fileInput.files.length > 0) {
            handleFileUpload(fileInput.files[0]);
        }
    });

    // 3. Initialize active doc from server script tag
    try {
        const docData = JSON.parse(document.getElementById('initialDocData').textContent);
        if (docData && docData.id) {
            activeDocumentId = docData.id;
            loadDocumentDetails(activeDocumentId);
        }
    } catch (e) {}

    // 4. Render markdown for initial server-rendered messages
    document.querySelectorAll('.markdown-body').forEach(el => {
        const raw = el.getAttribute('data-raw');
        if (raw && typeof marked !== 'undefined') {
            el.innerHTML = marked.parse(raw);
        }
    });
});

function handleFileUpload(file) {
    if (!file.name.match(/\.(xlsx|xls)$/i)) {
        alert('Please upload a valid Excel file (.xlsx or .xls)');
        return;
    }

    const formData = new FormData();
    formData.append('file', file);

    const progressBar = document.getElementById('uploadProgress');
    progressBar.classList.remove('hidden');

    fetch('/api/upload/', {
        method: 'POST',
        body: formData
    })
    .then(res => res.json())
    .then(data => {
        progressBar.classList.add('hidden');
        if (data.error) {
            alert('Upload Error: ' + data.error);
            return;
        }

        // Add document to list and set as active
        addDocumentToList(data.document);
        switchDocument(data.document.id);
    })
    .catch(err => {
        progressBar.classList.add('hidden');
        alert('Network error during file upload: ' + err);
    });
}

function addDocumentToList(doc) {
    const list = document.getElementById('docList');
    const emptyMsg = list.querySelector('.empty-doc-msg');
    if (emptyMsg) emptyMsg.remove();

    const li = document.createElement('li');
    li.className = 'doc-item active';
    li.setAttribute('data-id', doc.id);
    li.setAttribute('onclick', `switchDocument(${doc.id})`);
    li.innerHTML = `
        <div class="doc-icon">📈</div>
        <div class="doc-info">
            <span class="doc-title" title="${doc.name}">${doc.name}</span>
            <span class="doc-meta">${doc.total_sheets} Sheet(s) • ${doc.total_rows} Rows • ${doc.chunk_count} Chunks</span>
        </div>
    `;

    // Remove active from others
    list.querySelectorAll('.doc-item').forEach(item => item.classList.remove('active'));
    list.prepend(li);

    const countEl = document.getElementById('docCount');
    countEl.textContent = parseInt(countEl.textContent || '0') + 1;
}

function switchDocument(docId) {
    activeDocumentId = docId;
    document.querySelectorAll('.doc-item').forEach(item => {
        if (parseInt(item.getAttribute('data-id')) === docId) {
            item.classList.add('active');
        } else {
            item.classList.remove('active');
        }
    });

    loadDocumentDetails(docId);
}

function loadDocumentDetails(docId) {
    fetch(`/api/document/${docId}/`)
    .then(res => res.json())
    .then(data => {
        // Update Chat Header
        const chatHeader = document.getElementById('chatHeader');
        chatHeader.innerHTML = `
            <div class="active-doc-badge">
                <span>Current File: <strong>${data.name}</strong></span>
                <span class="pill">${data.total_sheets} Sheets</span>
                <span class="pill">${data.total_rows} Rows Indexed</span>
            </div>
        `;

        currentDocumentSheets = data.sheets;
        renderSheetExplorer(data.sheets);
    });
}

function handleSendChat(e) {
    e.preventDefault();
    if (!activeDocumentId) {
        alert('Please upload or select an Excel document first!');
        return;
    }

    const input = document.getElementById('chatInput');
    const query = input.value.trim();
    if (!query) return;

    const apiKey = localStorage.getItem('gemini_api_key') || document.getElementById('apiKeyInput').value.trim();

    // Render User Message
    appendMessage('user', query);
    input.value = '';

    // Render Thinking Indicator
    const thinkingId = 'thinking_' + Date.now();
    appendThinkingMessage(thinkingId);

    fetch('/api/chat/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            document_id: activeDocumentId,
            query: query,
            api_key: apiKey
        })
    })
    .then(res => res.json())
    .then(data => {
        removeMessage(thinkingId);
        if (data.error) {
            appendMessage('assistant', '⚠️ Error: ' + data.error);
            return;
        }
        appendMessage('assistant', data.bot_message.content, data.bot_message.context_used, data.bot_message.id);
    })
    .catch(err => {
        removeMessage(thinkingId);
        appendMessage('assistant', '⚠️ Network error communicating with RAG server.');
    });
}

function appendMessage(sender, content, contextUsed = [], msgId = null) {
    const container = document.getElementById('chatMessages');
    const welcome = document.getElementById('welcomeCard');
    if (welcome) welcome.remove();

    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${sender}`;
    const initial = sender === 'user' ? 'U' : 'B';
    const label = sender === 'user' ? 'You' : 'Excel RAG Bot';
    
    let htmlContent = content;
    if (typeof marked !== 'undefined') {
        htmlContent = marked.parse(content);
    }

    let citationBtn = '';
    if (contextUsed && contextUsed.length > 0) {
        citationBtn = `<button class="btn-citation" onclick="openContextModal(${JSON.stringify(contextUsed).replace(/"/g, '&quot;')})">🔍 Inspect RAG Context (${contextUsed.length} Chunks)</button>`;
    }

    msgDiv.innerHTML = `
        <div class="avatar">${initial}</div>
        <div class="message-content">
            <div class="sender-label">${label}</div>
            <div class="text markdown-body">${htmlContent}</div>
            ${citationBtn}
        </div>
    `;

    container.appendChild(msgDiv);
    container.scrollTop = container.scrollHeight;
}

function appendThinkingMessage(id) {
    const container = document.getElementById('chatMessages');
    const msgDiv = document.createElement('div');
    msgDiv.className = 'message assistant';
    msgDiv.id = id;
    msgDiv.innerHTML = `
        <div class="avatar">B</div>
        <div class="message-content">
            <div class="sender-label">Excel RAG Bot</div>
            <div class="text"><em>Analyzing workbook sheets & computing RAG answer...</em></div>
        </div>
    `;
    container.appendChild(msgDiv);
    container.scrollTop = container.scrollHeight;
}

function removeMessage(id) {
    const el = document.getElementById(id);
    if (el) el.remove();
}

function switchTab(tabId) {
    document.querySelectorAll('.tab-btn').forEach(btn => {
        if (btn.getAttribute('data-tab') === tabId) {
            btn.classList.add('active');
        } else {
            btn.classList.remove('active');
        }
    });

    document.querySelectorAll('.tab-content').forEach(content => {
        if (content.id === tabId) {
            content.classList.add('active');
        } else {
            content.classList.remove('active');
        }
    });
}

function useSamplePrompt(promptText) {
    document.getElementById('chatInput').value = promptText;
    document.getElementById('chatInput').focus();
}

function renderSheetExplorer(sheets) {
    const sheetTabsContainer = document.getElementById('sheetTabs');
    const sheetBody = document.getElementById('sheetBody');

    sheetTabsContainer.innerHTML = '';
    sheetBody.innerHTML = '';

    const sheetNames = Object.keys(sheets);
    if (sheetNames.length === 0) {
        sheetBody.innerHTML = '<div class="placeholder-text">No sheet data available.</div>';
        return;
    }

    sheetNames.forEach((sheetName, index) => {
        const btn = document.createElement('button');
        btn.className = `sheet-tab-btn ${index === 0 ? 'active' : ''}`;
        btn.textContent = `📋 ${sheetName}`;
        btn.onclick = () => selectExplorerSheet(sheetName);
        sheetTabsContainer.appendChild(btn);
    });

    selectExplorerSheet(sheetNames[0]);
}

function selectExplorerSheet(sheetName) {
    document.querySelectorAll('.sheet-tab-btn').forEach(btn => {
        if (btn.textContent.includes(sheetName)) {
            btn.classList.add('active');
        } else {
            btn.classList.remove('active');
        }
    });

    const sheetData = currentDocumentSheets[sheetName];
    if (!sheetData) return;

    const sheetBody = document.getElementById('sheetBody');
    
    // Headers badges
    let badgesHtml = '<div class="headers-badge-container">';
    sheetData.headers.forEach(h => {
        badgesHtml += `<span class="header-badge" title="Resolved header">${h}</span>`;
    });
    badgesHtml += '</div>';

    // Sample data table
    let tableHtml = '<div class="data-table-container"><table class="excel-table"><thead><tr>';
    tableHtml += '<th># Row</th>';
    sheetData.headers.forEach(h => {
        tableHtml += `<th>${h}</th>`;
    });
    tableHtml += '</tr></thead><tbody>';

    sheetData.sample_rows.forEach(row => {
        tableHtml += `<tr><td>Row ${row._row_number || '-'}</td>`;
        sheetData.headers.forEach(h => {
            const val = row[h] !== null && row[h] !== undefined ? row[h] : '';
            tableHtml += `<td>${val}</td>`;
        });
        tableHtml += '</tr>';
    });

    tableHtml += '</tbody></table></div>';

    sheetBody.innerHTML = `
        <div class="sheet-info-summary">
            <h3>Sheet: <code>${sheetName}</code></h3>
            <p>${sheetData.summary}</p>
        </div>
        <h4>Resolved Column Headers (Unrolled Merged Cells):</h4>
        ${badgesHtml}
        <h4>Sample Data Preview (First ${sheetData.sample_rows.length} rows):</h4>
        ${tableHtml}
    `;
}

function openContextModal(chunks) {
    const modal = document.getElementById('citationModal');
    const content = document.getElementById('modalContent');
    
    let html = '';
    chunks.forEach((chunk, i) => {
        html += `
            <div class="chunk-card">
                <strong>[Chunk ${i+1}]</strong><br>
                ${chunk.replace(/\n/g, '<br>')}
            </div>
        `;
    });

    content.innerHTML = html;
    modal.classList.remove('hidden');
}

function closeCitationModal() {
    document.getElementById('citationModal').classList.add('hidden');
}
