# ContinuousAuth — Sürekli Kimlik Doğrulama Sistemi

Yüz tanıma tabanlı, Flask + Socket.IO ile gerçek zamanlı sürekli kimlik doğrulama projesi.

---

## Proje Yapısı

```
continuous_auth/
├── app.py             ← Ana Flask uygulaması (rotalar + socket olayları)
├── database.py        ← SQLite veritabanı işlemleri
├── requirements.txt   ← Python bağımlılıkları
├── auth_log.txt       ← Uygulama log dosyası (otomatik oluşur)
├── instance/
│   └── auth.db        ← SQLite veritabanı (otomatik oluşur)
├── templates/
│   ├── base.html
│   ├── index.html     ← Giriş / kayıt sayfası
│   └── dashboard.html ← İzleme paneli
└── static/
    ├── css/style.css
    └── js/
        ├── camera.js      ← Webcam yardımcısı
        └── dashboard.js   ← Socket.IO + doğrulama mantığı
```

---

## Kurulum

### 1. Sistem bağımlılıkları (Ubuntu/Debian)

`face_recognition` kütüphanesi `dlib` kullanır; önce sistem paketleri gereklidir:

```bash
sudo apt update
sudo apt install -y python3-dev cmake build-essential libopenblas-dev liblapack-dev libx11-dev
```

macOS için:
```bash
brew install cmake
```

Windows için Visual Studio Build Tools kurun (C++ derleyici gerekli).

### 2. Python sanal ortamı oluştur

```bash
python -m venv venv

# Linux/macOS:
source venv/bin/activate

# Windows:
venv\Scripts\activate
```

### 3. Bağımlılıkları yükle

```bash
pip install -r requirements.txt
```

> `dlib` derlemesi 5–10 dakika sürebilir. Bu normal.

### 4. Uygulamayı çalıştır

```bash
python app.py
```

Tarayıcıda açın: **http://localhost:5000**

---

## Kullanım

### Kayıt (ilk kez)
1. "Kayıt Ol" sekmesine geçin
2. Kameraya düzgün bakın
3. Kullanıcı adı girin → "Kayıt Ol" butonuna tıklayın

### Giriş
1. "Giriş Yap" sekmesinde kullanıcı adınızı girin
2. Kameraya bakın → "Yüzümle Giriş Yap" butonuna tıklayın

### Dashboard (izleme paneli)
- Giriş sonrası otomatik olarak izleme başlar
- Sağ taraftaki **Ayarlar** kutusundan mod ve aralık seçin:
  - **Sabit aralık**: her N saniyede bir kontrol
  - **Rastgele aralık**: N/3 ile N saniye arasında rastgele kontrol
- Doğrulama zamanı gelince ekranda 15 saniyelik geri sayım başlar
- "Doğrula" butonuna tıklayın (ya da süre dolunca otomatik gönderilir)
- 3 ardışık başarısız deneme → oturum otomatik kapatılır

---

## Güvenlik Notları

- `app.secret_key` değerini `app.py` içinde gerçek bir rastgele değerle değiştirin
- `tolerance=0.50` değeri eşleşme hassasiyetini kontrol eder (0.4 = daha sıkı, 0.6 = daha esnek)
- Üretim ortamında HTTPS kullanın

---

## Öğrenme Notları

| Kavram | Nerede kullanıldı |
|--------|-------------------|
| `face_recognition.face_encodings()` | 128 boyutlu yüz vektörü çıkarma |
| `face_recognition.compare_faces()` | Kaydedilmiş vs. canlı encoding karşılaştırma |
| `flask_socketio` | Sunucu → tarayıcı gerçek zamanlı mesajlaşma |
| `threading.Thread` | Arka planda zamanlayıcı döngüsü |
| `SQLite` + `json` | Encoding'i metinsel formatta saklama |
| `Canvas API` | Tarayıcıda webcam karesini base64'e dönüştürme |
