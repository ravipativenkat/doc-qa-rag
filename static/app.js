const dropzone = document.getElementById('dropzone');
const fileInput = document.getElementById('fileInput');
const uploadStatus = document.getElementById('uploadStatus');
const docList = document.getElementById('docList');
const chatLog = document.getElementById('chatLog');
const askForm = document.getElementById('askForm');
const questionInput = document.getElementById('questionInput');
const askBtn = document.getElementById('askBtn');

let currentDocId = null;

// --- Drag & drop wiring ---
['dragenter', 'dragover'].forEach(evt =>
  dropzone.addEventListener(evt, e => {
    e.preventDefault();
    dropzone.classList.add('drag-over');
  })
);
['dragleave', 'drop'].forEach(evt =>
  dropzone.addEventListener(evt, e => {
    e.preventDefault();
    dropzone.classList.remove('drag-over');
  })
);
dropzone.addEventListener('drop', e => {
  const file = e.dataTransfer.files[0];
  if (file) uploadFile(file);
});
fileInput.addEventListener('change', () => {
  if (fileInput.files[0]) uploadFile(fileInput.files[0]);
});

function setStatus(text, kind) {
  uploadStatus.textContent = text;
  uploadStatus.className = 'status' + (kind ? ' ' + kind : '');
}

async function uploadFile(file) {
  setStatus(`Reading ${file.name} …`);
  const formData = new FormData();
  formData.append('file', file);

  try {
    const res = await fetch('/api/upload', { method: 'POST', body: formData });
    const data = await res.json();

    if (!res.ok) {
      setStatus(data.error || 'Upload failed', 'error');
      return;
    }

    currentDocId = data.doc_id;
    setStatus(`Indexed ${data.num_chunks} chunks from ${data.filename}`, 'ok');
    addDocToList(data.filename, data.num_chunks);

    questionInput.disabled = false;
    askBtn.disabled = false;
    chatLog.innerHTML = '';
    addMessage('a', `Loaded "${data.filename}". Ask away.`);
  } catch (err) {
    setStatus('Network error — is the server running?', 'error');
  }
}

function addDocToList(name, chunks) {
  const li = document.createElement('li');
  li.innerHTML = `<span class="doc-name">${name}</span><span class="doc-meta">${chunks} chunks</span>`;
  docList.prepend(li);
}

function addMessage(role, text) {
  const el = document.createElement('div');
  el.className = `msg ${role}`;
  el.textContent = text;
  chatLog.appendChild(el);
  chatLog.scrollTop = chatLog.scrollHeight;
  return el;
}

askForm.addEventListener('submit', async e => {
  e.preventDefault();
  const question = questionInput.value.trim();
  if (!question || !currentDocId) return;

  addMessage('q', question);
  questionInput.value = '';
  askBtn.disabled = true;

  const loadingEl = addMessage('a', 'Searching the document …');
  loadingEl.classList.add('loading');

  try {
    const res = await fetch('/api/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ doc_id: currentDocId, question }),
    });
    const data = await res.json();

    loadingEl.classList.remove('loading');
    if (!res.ok) {
      loadingEl.textContent = data.error || 'Something went wrong.';
    } else {
      loadingEl.textContent = data.answer;
    }
  } catch (err) {
    loadingEl.classList.remove('loading');
    loadingEl.textContent = 'Network error — is the server running?';
  } finally {
    askBtn.disabled = false;
  }
});
