const stage = document.querySelector('.stage');
const btn = document.getElementById('listen');
const fileInput = document.getElementById('file');
const title = document.getElementById('title');
const hint = document.getElementById('hint');
const result = document.getElementById('result');

const LISTEN_MS = 12000;
const API = stage.dataset.api;
const LOGIN = stage.dataset.loginUrl;
let busy = false;

function setState(state, heading, text) {
  stage.classList.toggle('listening', state === 'listening');
  stage.classList.toggle('busy', state === 'busy');
  title.textContent = heading;
  hint.textContent = text;
}

async function send(blob, name) {
  setState('busy', 'Qidiryapmiz…', 'Musiqa bazadan izlanmoqda.');
  const fd = new FormData();
  fd.append('audio', blob, name);
  try {
    const res = await fetch(API, { method: 'POST', body: fd });
    if (res.status === 401) { location.href = LOGIN; return; }
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Xatolik yuz berdi.');
    if (!data.found) {
      setState('idle', "Qo'shiq topilmadi", "Mikrofon musiqani eshitayotganini tekshiring va 12 soniya davomida qayta urinib ko'ring.");
    } else {
      showResult(data);
      setState('idle', 'Topdik!', "Yana qo'shiq topish uchun logotipni bosing.");
    }
  } catch (e) {
    setState('idle', 'Xatolik', e.message);
  } finally {
    busy = false;
  }
}

function showResult(s) {
  document.getElementById('song').textContent = s.title;
  document.getElementById('artist').textContent = s.artist;
  document.getElementById('extra').textContent =
    [s.album, s.genre, s.released].filter(Boolean).join(' · ');
  const cover = document.getElementById('cover');
  cover.src = s.cover || '';
  cover.style.display = s.cover ? '' : 'none';
  const link = document.getElementById('link');
  link.href = s.url || '#';
  link.style.display = s.url ? '' : 'none';
  result.hidden = false;
}

btn.addEventListener('click', async () => {
  if (stage.dataset.logged !== '1') { location.href = LOGIN; return; }
  if (busy) return;
  if (!navigator.mediaDevices || !window.MediaRecorder) {
    setState('idle', 'Mikrofon ishlamayapti', "Brauzeringiz yozishni qo'llamaydi. Audio fayl yuklang.");
    return;
  }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: false,
        noiseSuppression: false,
        autoGainControl: false
      }
    });
    busy = true;
    result.hidden = true;
    const rec = new MediaRecorder(stream);
    const chunks = [];
    rec.ondataavailable = e => chunks.push(e.data);
    rec.onstop = () => {
      stream.getTracks().forEach(t => t.stop());
      const type = rec.mimeType || 'audio/webm';
      const ext = type.includes('mp4') ? '.mp4' : type.includes('ogg') ? '.ogg' : '.webm';
      send(new Blob(chunks, { type }), 'rec' + ext);
    };
    rec.start();
    setState('listening', 'Tinglayapman…', 'Taxminan 8 soniya.');
    setTimeout(() => rec.state !== 'inactive' && rec.stop(), LISTEN_MS);
  } catch {
    busy = false;
    setState('idle', "Mikrofonga ruxsat yo'q", 'Brauzer sozlamalarida mikrofonga ruxsat bering.');
  }
});

fileInput.addEventListener('change', () => {
  if (stage.dataset.logged !== '1') { location.href = LOGIN; return; }
  const f = fileInput.files[0];
  if (!f || busy) return;
  busy = true;
  result.hidden = true;
  send(f, f.name);
  fileInput.value = '';
});
