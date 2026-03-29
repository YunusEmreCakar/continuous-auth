/**
 * camera.js — Webcam başlatma yardımcısı (optimize edilmiş)
 */

async function startCamera(videoId, overlayId) {
  const video = document.getElementById(videoId);
  const overlay = overlayId ? document.getElementById(overlayId) : null;

  // Önce düşük çözünürlük dene (daha hızlı başlar)
  const constraints = [
    { video: { width: 320, height: 240, facingMode: 'user' }, audio: false },
    { video: { facingMode: 'user' }, audio: false },
    { video: true, audio: false }
  ];

  for (const constraint of constraints) {
    try {
      const stream = await navigator.mediaDevices.getUserMedia(constraint);
      video.srcObject = stream;
      await new Promise((resolve) => {
        video.onloadedmetadata = () => {
          video.play();
          resolve();
        };
        setTimeout(resolve, 3000); // 3 saniye timeout
      });
      if (overlay) overlay.classList.add('hidden');
      console.log('Kamera başlatıldı:', constraint);
      return;
    } catch (err) {
      console.warn('Kamera denemesi başarısız:', err.name);
      continue;
    }
  }

  // Hiçbiri çalışmadı
  if (overlay) {
    overlay.classList.remove('hidden');
    overlay.querySelector('span').textContent = '⚠ Kamera erişimi sağlanamadı';
  }
}

function captureFrame(videoId, canvasId, quality = 0.8) {
  const video = document.getElementById(videoId);
  const canvas = document.getElementById(canvasId);
  canvas.width  = video.videoWidth  || 320;
  canvas.height = video.videoHeight || 240;
  const ctx = canvas.getContext('2d');
  ctx.translate(canvas.width, 0);
  ctx.scale(-1, 1);
  ctx.drawImage(video, 0, 0);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  return canvas.toDataURL('image/jpeg', quality);
}
