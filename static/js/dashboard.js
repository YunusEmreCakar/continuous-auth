/**
 * dashboard.js
 * Socket.IO ile sunucuya bağlanır, izleme döngüsünü yönetir,
 * doğrulama isteği geldiğinde countdown başlatır ve sonucu işler.
 */

const socket = io();

let countdownInterval = null;
let countdownLeft = 15;

// ── Kamera başlat ──────────────────────────────────────────────
startCamera('dash-video', null);

// ── Sayfa açıldığında varsayılan ayarlarla izlemeyi başlat ─────
window.addEventListener('load', () => {
  applySettings();
  loadStats();
});

// ── Ayarları sunucuya gönder ───────────────────────────────────
function applySettings() {
  const mode     = document.getElementById('mode-select').value;
  const interval = parseInt(document.getElementById('interval-input').value, 10);
  socket.emit('start_monitoring', { mode, interval });
}

// ── Socket.IO olayları ─────────────────────────────────────────

socket.on('connect', () => {
  setStatus('active', 'İzleme aktif');
});

socket.on('disconnect', () => {
  setStatus('', 'Bağlantı kesildi');
});

socket.on('monitoring_started', (data) => {
  setStatus('active', `İzleme aktif — ${data.mode === 'fixed' ? 'Sabit' : 'Rastgele'} (${data.interval}s)`);
  addLog({ success: true, note: data.message, timestamp: now() }, prepend=false);
});

// Sunucu doğrulama isteği gönderdi → overlay göster + geri sayım
socket.on('verify_request', (data) => {
  document.getElementById('verify-msg').textContent = data.message;
  showVerifyOverlay(data.countdown || 15);
  setStatus('warning', 'Doğrulama bekleniyor…');
});

// Doğrulama sonucu geldi
socket.on('verify_result', (result) => {
  hideVerifyOverlay();
  if (result.success) {
    setStatus('active', `✓ Doğrulandı (d=${result.distance})`);
    addLog({ success: true, note: `Başarılı, mesafe: ${result.distance}`, timestamp: now() });
  } else {
    setStatus('danger', `✗ ${result.reason}`);
    addLog({ success: false, note: result.reason, timestamp: now() });
  }
  loadStats();
});

// Güvenlik uyarısı
socket.on('security_alert', (data) => {
  showAlert(data.message);
});

// 3 ardışık hata → zorla çıkış
socket.on('force_logout', (data) => {
  showAlert(data.message + ' Çıkılıyor…');
  setTimeout(() => { window.location.href = '/logout'; }, 2500);
});

// ── Doğrulama gönder ──────────────────────────────────────────
function sendVerify() {
  clearInterval(countdownInterval);
  const frame = captureFrame('dash-video', 'dash-canvas');
  socket.emit('verify_response', { frame });
  hideVerifyOverlay();
  setStatus('active', 'Doğrulama gönderildi…');
}

// ── Overlay & countdown ───────────────────────────────────────
function showVerifyOverlay(seconds) {
  countdownLeft = seconds;
  document.getElementById('verify-overlay').classList.remove('hidden');
  updateCountdown(countdownLeft);

  clearInterval(countdownInterval);
  countdownInterval = setInterval(() => {
    countdownLeft--;
    updateCountdown(countdownLeft);
    if (countdownLeft <= 0) {
      clearInterval(countdownInterval);
      // Süre doldu → otomatik frame gönder
      sendVerify();
    }
  }, 1000);
}

function hideVerifyOverlay() {
  clearInterval(countdownInterval);
  document.getElementById('verify-overlay').classList.add('hidden');
}

function updateCountdown(sec) {
  document.getElementById('countdown-num').textContent = sec;
  // SVG circle animasyonu: 176 = 2π×28
  const pct = sec / 15;
  document.getElementById('countdown-circle')
    .setAttribute('stroke-dashoffset', (176 * (1 - pct)).toFixed(1));
}

// ── Log tablosu ───────────────────────────────────────────────
function addLog(log, prepend = true) {
  const tbody = document.getElementById('log-body');
  // "Henüz log yok" satırını temizle
  const empty = tbody.querySelector('.empty-row');
  if (empty) empty.parentElement.remove();

  const tr = document.createElement('tr');
  tr.className = log.success ? 'row-ok' : 'row-fail';
  tr.innerHTML = `
    <td>${log.timestamp}</td>
    <td>${log.success ? '✓ Başarılı' : '✗ Başarısız'}</td>
    <td>${log.note || ''}</td>
  `;

  if (prepend) {
    tbody.insertBefore(tr, tbody.firstChild);
  } else {
    tbody.appendChild(tr);
  }

  // Tabloyu 50 satırla sınırla
  while (tbody.rows.length > 50) tbody.deleteRow(tbody.rows.length - 1);
}

// ── İstatistikler ─────────────────────────────────────────────
async function loadStats() {
  try {
    const res = await fetch('/api/logs');
    const logs = await res.json();
    if (!Array.isArray(logs)) return;

    const total   = logs.length;
    const ok      = logs.filter(l => l.success).length;
    const fail    = total - ok;
    const rate    = total > 0 ? ((ok / total) * 100).toFixed(1) + '%' : '—';

    document.getElementById('stat-total').textContent = total;
    document.getElementById('stat-ok').textContent    = ok;
    document.getElementById('stat-fail').textContent  = fail;
    document.getElementById('stat-rate').textContent  = rate;
  } catch (e) {
    console.warn('İstatistik yüklenemedi', e);
  }
}

// ── Uyarı banner ──────────────────────────────────────────────
function showAlert(msg) {
  const banner = document.getElementById('alert-banner');
  document.getElementById('alert-text').textContent = msg;
  banner.classList.remove('hidden');
  // 8 saniye sonra otomatik kapat
  setTimeout(dismissAlert, 8000);
}

function dismissAlert() {
  document.getElementById('alert-banner').classList.add('hidden');
}

// ── Status bar ────────────────────────────────────────────────
function setStatus(type, text) {
  const dot  = document.getElementById('status-dot');
  const span = document.getElementById('status-text');
  dot.className  = 'status-dot ' + type;
  span.textContent = text;
}

// ── Yardımcı ─────────────────────────────────────────────────
function now() {
  return new Date().toLocaleString('tr-TR');
}
