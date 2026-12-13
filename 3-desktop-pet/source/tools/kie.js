// Shared kie.ai helper (dev-time only; the app never uses this).
const fs = require('fs');
const path = require('path');

function findKey() {
  let dir = __dirname;
  for (let i = 0; i < 8; i++) {
    const p = path.join(dir, '.env');
    if (fs.existsSync(p)) {
      const m = fs.readFileSync(p, 'utf8').match(/KIE_API_KEY=(.*)/);
      if (m) return m[1].trim();
    }
    dir = path.dirname(dir);
  }
  throw new Error('KIE_API_KEY not found');
}

const KEY = findKey();
const BASE = 'https://api.kie.ai';
const H = { Authorization: 'Bearer ' + KEY, 'Content-Type': 'application/json' };

async function api(pathname, method = 'GET', body = null) {
  const res = await fetch(BASE + pathname, {
    method,
    headers: H,
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  try { return JSON.parse(text); } catch { throw new Error(`HTTP ${res.status}: ${text.slice(0, 300)}`); }
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function credits() {
  const r = await api('/api/v1/chat/credit');
  return r.data;
}

async function createTask(model, input) {
  const r = await api('/api/v1/jobs/createTask', 'POST', { model, input });
  if (r.code !== 200) throw new Error(`createTask failed: ${JSON.stringify(r)}`);
  return r.data.taskId;
}

async function poll(taskId, { onTick } = {}) {
  for (let i = 0; i < 200; i++) {
    await sleep(4000);
    const r = await api(`/api/v1/jobs/recordInfo?taskId=${taskId}`);
    const d = r.data || {};
    if (onTick) onTick(d);
    if (d.state === 'success') return d;
    if (d.state === 'fail') throw new Error(`task failed: ${d.failCode} ${d.failMsg}`);
  }
  throw new Error('timeout polling ' + taskId);
}

async function uploadFile(file, uploadPath = 'images/hamster') {
  const b64 = 'data:image/png;base64,' + fs.readFileSync(file).toString('base64');
  let r = await api('/api/file-base64-upload', 'POST', {
    base64Data: b64, uploadPath, fileName: path.basename(file),
  });
  if (!r.data || !r.data.downloadUrl) {
    r = await api('/api/v1/file-base64-upload', 'POST', {
      base64Data: b64, uploadPath, fileName: path.basename(file),
    });
  }
  if (!r.data || !r.data.downloadUrl) throw new Error('upload failed: ' + JSON.stringify(r).slice(0, 300));
  return r.data.downloadUrl;
}

async function download(url, dest) {
  const res = await fetch(url);
  if (!res.ok) throw new Error('download failed ' + res.status);
  fs.mkdirSync(path.dirname(dest), { recursive: true });
  fs.writeFileSync(dest, Buffer.from(await res.arrayBuffer()));
  return dest;
}

module.exports = { api, credits, createTask, poll, uploadFile, download, sleep, KEY };