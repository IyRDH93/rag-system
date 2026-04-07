/* ============================================================
   RAG System — Frontend Application
   ============================================================ */

const API = {
  settings:       () => fetch('/api/settings/').then(r => r.json()),
  models:         () => fetch('/api/settings/models').then(r => r.json()),
  setModel:       (m) => fetch('/api/settings/model', { method: 'PUT', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ model_name: m }) }).then(r => r.json()),
  documents:      () => fetch('/api/documents/list').then(r => r.json()),
  stats:          () => fetch('/api/documents/stats').then(r => r.json()),
  deleteDoc:      (id) => fetch(`/api/documents/${id}`, { method: 'DELETE' }).then(r => r.json()),
  supportedTypes: () => fetch('/api/documents/supported-types').then(r => r.json()),
  processFolder:  (body) => fetch('/api/documents/process-folder', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body) }).then(r => r.json()),
  chat:           (body) => fetch('/api/chat/query', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body) }).then(r => r.json()),
  chatStream:     (body) => fetch('/api/chat/stream', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body) }),
};

// ---- State ----
let currentModel = '';
let currentCollections = new Set(['all']);
let isStreaming = false;

// ---- DOM refs ----
const $ = id => document.getElementById(id);
const modelSelect      = $('modelSelect');
const collectionSelect = $('collectionSelect');
const ollamaDot        = $('ollamaStatusDot');
const ollamaText       = $('ollamaStatusText');
const uploadArea       = $('uploadArea');
const fileInput        = $('fileInput');
const uploadQueue      = $('uploadQueue');
const documentsList    = $('documentsList');
const docCount         = $('docCount');
const statChunks       = $('statChunks');
const statStorage      = $('statStorage');
const chatContainer    = $('chatContainer');
const messages         = $('messages');
const welcomeScreen    = $('welcomeScreen');
const questionInput    = $('questionInput');
const sendBtn          = $('sendBtn');
const topBarSubtitle   = $('topBarSubtitle');
const folderPathInput  = $('folderPathInput');
const processFolderBtn = $('processFolderBtn');

// ============================================================
// Init
// ============================================================

async function init() {
  await Promise.all([loadSettings(), loadDocuments()]);
  loadSupportedTypes();
  setInterval(checkOllamaStatus, 15000);
}

async function loadSettings() {
  ollamaDot.className = 'status-dot checking';
  ollamaText.textContent = 'Checking...';
  try {
    const data = await API.settings();
    renderModels(data.available_models, data.current_model, data.ollama_connected);
    renderStats({ total_chunks: 0, storage_size_mb: 0 });
    updateSettingsModal(data);
  } catch (e) {
    setOllamaStatus(false);
  }
}

function renderModels(models, current, connected) {
  currentModel = current;
  modelSelect.innerHTML = '';
  if (!connected) {
    setOllamaStatus(false);
    modelSelect.innerHTML = '<option value="">LM Studio offline</option>';
    return;
  }
  setOllamaStatus(true);
  if (models.length === 0) {
    modelSelect.innerHTML = '<option value="">No models found — add a model in LM Studio</option>';
    return;
  }
  models.forEach(m => {
    const opt = document.createElement('option');
    opt.value = m.name;
    opt.textContent = m.size ? `${m.name}  (${m.size})` : m.name;
    if (m.name === current) opt.selected = true;
    modelSelect.appendChild(opt);
  });
}

function setOllamaStatus(online) {
  ollamaDot.className = 'status-dot ' + (online ? 'online' : 'offline');
  ollamaText.textContent = online ? 'LM Studio connected' : 'LM Studio offline';
}

async function checkOllamaStatus() {
  try {
    const d = await fetch('/api/settings/health').then(r => r.json());
    setOllamaStatus(d.ollama_connected);
    if (d.ollama_connected && modelSelect.options.length <= 1) loadSettings();
  } catch { setOllamaStatus(false); }
}

// ============================================================
// Documents
// ============================================================

async function loadDocuments() {
  try {
    const [docData, statsData] = await Promise.all([API.documents(), API.stats()]);
    renderDocuments(docData.documents);
    renderStats(statsData);
    updateCollectionFilter(docData.documents);
  } catch (e) {
    documentsList.innerHTML = '<div class="empty-state-small text-error">Failed to load documents</div>';
  }
}

function renderDocuments(docs) {
  docCount.textContent = docs.length;
  if (docs.length === 0) {
    documentsList.innerHTML = '<div class="empty-state-small">No documents yet</div>';
    return;
  }
  documentsList.innerHTML = '';
  docs.sort((a, b) => new Date(b.uploaded_at) - new Date(a.uploaded_at)).forEach(doc => {
    documentsList.appendChild(createDocCard(doc));
  });
}

function createDocCard(doc) {
  const card = document.createElement('div');
  card.className = 'doc-card';
  card.dataset.id = doc.id;

  const typeClass = doc.data_type.replace('_', '-');
  const ext = doc.filename.split('.').pop().toUpperCase();
  const size = formatBytes(doc.size_bytes);
  const date = new Date(doc.uploaded_at).toLocaleDateString();

  card.innerHTML = `
    <div class="doc-type-badge ${typeClass}">${ext}</div>
    <div class="doc-info">
      <div class="doc-name" title="${escHtml(doc.filename)}">${escHtml(doc.filename)}</div>
      <div class="doc-meta">${doc.chunk_count} chunks · ${size} · ${date}</div>
    </div>
    <button class="doc-delete" onclick="deleteDocument('${doc.id}', event)" title="Delete">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <polyline points="3 6 5 6 21 6"/><path d="m19 6-.867 12.142A2 2 0 0 1 16.138 20H7.862a2 2 0 0 1-1.995-1.858L5 6m5 0V4a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1v2"/>
      </svg>
    </button>
  `;
  return card;
}

function updateCollectionFilter(docs) {
  const collections = ['all', ...new Set(docs.map(d => d.collection_name))];
  const current = collectionSelect.value;
  collectionSelect.innerHTML = '';
  collections.forEach(c => {
    const opt = document.createElement('option');
    opt.value = c;
    opt.textContent = c === 'all' ? 'All Collections' : c;
    if (c === current) opt.selected = true;
    collectionSelect.appendChild(opt);
  });
}

function renderStats(stats) {
  statChunks.textContent = `${stats.total_chunks || 0} chunks`;
  statStorage.textContent = `${(stats.storage_size_mb || 0).toFixed(1)} MB`;
}

async function deleteDocument(id, e) {
  e.stopPropagation();
  if (!confirm('Delete this document from the vector store?')) return;
  try {
    await API.deleteDoc(id);
    await loadDocuments();
  } catch (err) {
    alert('Failed to delete document');
  }
}

// ============================================================
// File Upload
// ============================================================

uploadArea.addEventListener('click', () => fileInput.click());
uploadArea.addEventListener('dragover', e => { e.preventDefault(); uploadArea.classList.add('drag-over'); });
uploadArea.addEventListener('dragleave', () => uploadArea.classList.remove('drag-over'));
uploadArea.addEventListener('drop', e => {
  e.preventDefault();
  uploadArea.classList.remove('drag-over');
  handleFiles([...e.dataTransfer.files]);
});
fileInput.addEventListener('change', () => handleFiles([...fileInput.files]));

async function handleFiles(files) {
  if (!files.length) return;
  for (const file of files) {
    await uploadFile(file);
  }
  fileInput.value = '';
  await loadDocuments();
}

async function uploadFile(file) {
  const item = addUploadItem(file.name);
  const formData = new FormData();
  formData.append('file', file);
  const colName = $('collectionNameInput').value.trim();
  if (colName) formData.append('collection_name', colName);

  try {
    const resp = await fetch('/api/documents/upload', { method: 'POST', body: formData });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || 'Upload failed');
    setUploadItemStatus(item, 'done', `${data.chunk_count} chunks`);
  } catch (err) {
    setUploadItemStatus(item, 'error', err.message.substring(0, 40));
  }
}

function addUploadItem(name) {
  const item = document.createElement('div');
  item.className = 'upload-item';
  item.innerHTML = `
    <span class="upload-item-name" title="${escHtml(name)}">${escHtml(name)}</span>
    <span class="upload-item-status processing">Uploading...</span>
  `;
  uploadQueue.appendChild(item);
  return item;
}

function setUploadItemStatus(item, status, text) {
  const badge = item.querySelector('.upload-item-status');
  badge.className = `upload-item-status ${status}`;
  badge.textContent = text;
  if (status !== 'processing') {
    setTimeout(() => item.remove(), 4000);
  }
}

// ============================================================
// Folder Ingestion
// ============================================================

processFolderBtn.addEventListener('click', async () => {
  const path = folderPathInput.value.trim();
  if (!path) {
    alert('Please enter an absolute folder path');
    return;
  }

  processFolderBtn.disabled = true;
  processFolderBtn.innerHTML = `
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="spin">
      <path d="M21 12a9 9 0 1 1-6.219-8.56"/>
    </svg>
    &nbsp;Processing...
  `;

  try {
    const colName = $('collectionNameInput').value.trim();
    const result = await API.processFolder({
      folder_path: path,
      collection_name: colName || null,
      recursive: true
    });

    if (result.success) {
      alert(result.message);
      folderPathInput.value = '';
      await loadDocuments();
    } else {
      alert(`Error: ${result.message}`);
    }
  } catch (err) {
    alert(`Failed to process folder: ${err.message}`);
  } finally {
    processFolderBtn.disabled = false;
    processFolderBtn.textContent = 'Process Folder';
  }
});

// ============================================================
// Chat
// ============================================================

function setQuestion(q) {
  questionInput.value = q;
  questionInput.dispatchEvent(new Event('input'));
  questionInput.focus();
}

questionInput.addEventListener('input', () => {
  questionInput.style.height = 'auto';
  questionInput.style.height = Math.min(questionInput.scrollHeight, 160) + 'px';
});

questionInput.addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
});

sendBtn.addEventListener('click', sendMessage);

async function sendMessage() {
  const q = questionInput.value.trim();
  if (!q || isStreaming) return;

  welcomeScreen.classList.add('hidden');
  isStreaming = true;
  sendBtn.disabled = true;
  questionInput.value = '';
  questionInput.style.height = 'auto';

  appendMessage('user', q);

  const model = modelSelect.value || currentModel;
  const collection = collectionSelect.value || 'all';
  const topK = parseInt($('topKInput').value) || 5;
  const temp = parseFloat($('tempInput').value) || 0.7;

  const typingEl = appendTypingIndicator();

  try {
    await streamAnswer({
      question: q,
      model: model || undefined,
      collection_name: collection === 'all' ? null : collection,
      top_k_docs: topK,
      temperature: temp,
    }, typingEl);
  } catch (err) {
    if (typingEl && typingEl.parentNode) typingEl.remove();
    appendMessage('assistant', `Error: ${err.message}`, [], model);
  }

  isStreaming = false;
  sendBtn.disabled = false;
  scrollToBottom();
}

async function streamAnswer(payload, typingEl) {
  const resp = await API.chatStream(payload);
  if (!resp.ok) {
    const err = await resp.json();
    throw new Error(err.detail || 'Stream failed');
  }

  let msgEl = null;
  let textEl = null;
  let modelTag = null;
  let sourcesData = [];
  let fullText = '';
  let firstTokenReceived = false;

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const lines = buffer.split('\n\n');
    buffer = lines.pop();

    for (const line of lines) {
      if (!line.startsWith('data: ')) continue;
      try {
        const data = JSON.parse(line.slice(6));
        
        if (data.type === 'sources') {
          sourcesData = data.sources || [];
        } else if (data.type === 'token') {
          if (!firstTokenReceived) {
            firstTokenReceived = true;
            if (typingEl && typingEl.parentNode) typingEl.remove();
            msgEl = createAssistantMessage();
            msgEl.classList.add('streaming');
            messages.appendChild(msgEl);
            textEl = msgEl.querySelector('.message-text');
            modelTag = msgEl.querySelector('.message-model-tag span');
            scrollToBottom();
          }
          
          fullText += data.content;
          // Use a small delay for the 'burst' effect if needed, 
          // but for now let's just render as fast as possible
          textEl.innerHTML = renderMarkdown(fullText);
          scrollToBottom();
        } else if (data.type === 'error') {
          if (typingEl && typingEl.parentNode) typingEl.remove();
          if (!msgEl) {
            msgEl = createAssistantMessage();
            messages.appendChild(msgEl);
            textEl = msgEl.querySelector('.message-text');
          }
          textEl.innerHTML = `<span class="text-error">⚠ ${escHtml(data.message)}</span>`;
          renderSources(msgEl, sourcesData);
          return;
        } else if (data.type === 'done') {
          if (typingEl && typingEl.parentNode) typingEl.remove();
          if (!msgEl) {
             // Handle case where it's done but no tokens were sent (e.g. empty response)
             msgEl = createAssistantMessage();
             messages.appendChild(msgEl);
             textEl = msgEl.querySelector('.message-text');
             modelTag = msgEl.querySelector('.message-model-tag span');
          }
          msgEl.classList.remove('streaming');
          if (data.model && modelTag) modelTag.textContent = data.model;
          renderSources(msgEl, sourcesData);
        }
      } catch (e) { console.error("Parse error", e); }
    }
  }

  if (!fullText && !msgEl) {
    if (typingEl && typingEl.parentNode) typingEl.remove();
    appendMessage('assistant', '⚠ No response received from the model.', [], payload.model);
  } else if (msgEl) {
    msgEl.classList.remove('streaming');
  }
}

function createAssistantMessage() {
  const msgEl = document.createElement('div');
  msgEl.className = 'message assistant';
  msgEl.innerHTML = `
    <div class="message-role">Assistant</div>
    <div class="message-content">
      <div class="message-model-tag">
        <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <circle cx="12" cy="12" r="3"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14M4.93 4.93a10 10 0 0 0 0 14.14"/>
        </svg>
        <span>${modelSelect.value || currentModel || 'local model'}</span>
      </div>
      <div class="message-text"></div>
    </div>
    <div class="sources-section" style="display:none;"></div>
  `;
  return msgEl;
}

function appendMessage(role, content, sources = [], model = '') {
  const msgEl = document.createElement('div');
  msgEl.className = `message ${role}`;
  if (role === 'user') {
    msgEl.innerHTML = `
      <div class="message-role">You</div>
      <div class="message-content">${escHtml(content)}</div>
    `;
  } else {
    msgEl.innerHTML = `
      <div class="message-role">Assistant</div>
      <div class="message-content">
        ${model ? `<div class="message-model-tag"><span>${escHtml(model)}</span></div>` : ''}
        <div class="message-text">${renderMarkdown(content)}</div>
      </div>
      <div class="sources-section" style="display:none;"></div>
    `;
    if (sources.length) renderSources(msgEl, sources);
  }
  messages.appendChild(msgEl);
  scrollToBottom();
  return msgEl;
}

function renderSources(msgEl, sources) {
  if (!sources || sources.length === 0) return;
  const section = msgEl.querySelector('.sources-section');
  section.style.display = 'block';
  section.innerHTML = `
    <button class="sources-toggle" onclick="toggleSources(this)">
      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>
      </svg>
      ${sources.length} source${sources.length > 1 ? 's' : ''} — click to view
    </button>
    <div class="sources-list" style="display:none;">
      ${sources.map((s, i) => `
        <div class="source-card">
          <div class="source-header">
            <span class="source-name">Source ${i + 1}: ${escHtml(s.source || 'Unknown')}</span>
            <span class="source-score">${(s.score * 100).toFixed(0)}% match</span>
          </div>
          <div class="source-content">${escHtml(s.content || '')}</div>
        </div>
      `).join('')}
    </div>
  `;
}

function toggleSources(btn) {
  const list = btn.nextElementSibling;
  const visible = list.style.display !== 'none';
  list.style.display = visible ? 'none' : 'flex';
  btn.querySelector('svg').style.transform = visible ? '' : 'rotate(90deg)';
}

function appendTypingIndicator() {
  const el = document.createElement('div');
  el.className = 'message assistant';
  el.innerHTML = `
    <div class="message-role">Assistant</div>
    <div class="typing-indicator">
      <div class="typing-dot"></div>
      <div class="typing-dot"></div>
      <div class="typing-dot"></div>
    </div>
  `;
  messages.appendChild(el);
  scrollToBottom();
  return el;
}

function scrollToBottom() {
  chatContainer.scrollTop = chatContainer.scrollHeight;
}

// ---- Clear Chat ----

$('clearChatBtn').addEventListener('click', () => {
  messages.innerHTML = '';
  welcomeScreen.classList.remove('hidden');
});

// ---- Model Change ----

modelSelect.addEventListener('change', async () => {
  const m = modelSelect.value;
  if (!m) return;
  await API.setModel(m);
  currentModel = m;
  topBarSubtitle.textContent = `Model: ${m}`;
});

// ---- Settings Modal ----

$('settingsBtn').addEventListener('click', () => {
  $('settingsModal').style.display = 'flex';
  loadSettingsModal();
});
$('closeSettingsBtn').addEventListener('click', () => $('settingsModal').style.display = 'none');
$('settingsModal').addEventListener('click', e => {
  if (e.target === $('settingsModal')) $('settingsModal').style.display = 'none';
});

async function loadSettingsModal() {
  try {
    const data = await API.settings();
    updateSettingsModal(data);
  } catch {}
}

function updateSettingsModal(data) {
  $('activeModelInfo').textContent = data.current_model || '—';
  $('chunkSizeInfo').textContent = data.chunk_size || '—';
  $('chunkOverlapInfo').textContent = data.chunk_overlap || '—';
}

async function loadSupportedTypes() {
  try {
    const data = await API.supportedTypes();
    const grid = $('typesGrid');
    grid.innerHTML = '';
    Object.entries(data.supported_types).forEach(([cat, exts]) => {
      exts.forEach(ext => {
        const chip = document.createElement('span');
        chip.className = `type-chip ${cat.replace('_','-')}`;
        chip.textContent = ext;
        chip.title = cat;
        grid.appendChild(chip);
      });
    });
  } catch {}
}

// ---- Sidebar Toggle ----

function toggleSidebar() {
  $('sidebar').classList.toggle('collapsed');
}

$('sidebarToggle').addEventListener('click', toggleSidebar);
$('sidebarToggleMain').addEventListener('click', toggleSidebar);
$('mobileMenuBtn').addEventListener('click', () => {
  $('sidebar').classList.toggle('mobile-open');
});

// ============================================================
// Utilities
// ============================================================

function escHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function formatBytes(b) {
  if (!b) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB'];
  let i = 0;
  while (b >= 1024 && i < units.length - 1) { b /= 1024; i++; }
  return `${b.toFixed(1)} ${units[i]}`;
}

function renderMarkdown(text) {
  // Simple markdown renderer
  return text
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    // Code blocks
    .replace(/```(\w*)\n?([\s\S]*?)```/g, '<pre><code>$2</code></pre>')
    // Inline code
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    // Bold
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    // Italic
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    // H3
    .replace(/^### (.+)$/gm, '<h3>$1</h3>')
    // H2
    .replace(/^## (.+)$/gm, '<h2>$1</h2>')
    // H1
    .replace(/^# (.+)$/gm, '<h1>$1</h1>')
    // Blockquote
    .replace(/^> (.+)$/gm, '<blockquote>$1</blockquote>')
    // Unordered list
    .replace(/^\s*[-*+] (.+)$/gm, '<li>$1</li>')
    .replace(/(<li>.*<\/li>\n?)+/g, '<ul>$&</ul>')
    // Ordered list
    .replace(/^\d+\. (.+)$/gm, '<li>$1</li>')
    // Paragraphs (double newline)
    .replace(/\n\n(?!<)/g, '</p><p>')
    .replace(/^(?!<)(.+)$/gm, (m) => m.trim() ? m : '')
    // Single newline → br (outside tags)
    .replace(/\n/g, '<br/>');
}

// ============================================================
// Start
// ============================================================

document.addEventListener('DOMContentLoaded', init);
