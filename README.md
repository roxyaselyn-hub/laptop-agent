# Laptop Agent

AI assistant kecil yang bisa lihat layar laptop Windows kamu dan menggerakkan
mouse + keyboard buat menyelesaikan perintah teks.

Cara kerja: screenshot → model AI vision mutusin satu langkah → mouse/keyboard
gerak → screenshot lagi. Ulangi sampai tugas selesai.

## Pengaman

- Setiap langkah dicetak dulu sebelum jalan.
- Langkah berisiko (bayar, hapus file, kirim pesan, submit form, install)
  wajib kamu konfirmasi ketik `y` dulu.
- Geser mouse ke **pojok kiri atas layar** buat berhenti seketika.
- Maksimal 30 langkah per tugas (bisa diubah lewat `MAX_STEPS`).

## Install

Butuh Python 3.13 (centang "Add python.exe to PATH" pas install).

```bat
pip install pyautogui pillow requests
```

## Konfigurasi

Buat file `.env` di folder ini (jangan pernah share isinya):

```text
API_KEY=key-model-vision-kamu
BASE_URL=https://api.openai.com/v1
MODEL=gpt-4o-mini
```

`BASE_URL` bisa diganti penyedia lain yang kompatibel format OpenAI
(misalnya OpenRouter: `https://openrouter.ai/api/v1`, modelnya sesuaikan
yang bisa lihat gambar).

## Jalanin

```bat
python agent.py "buka Chrome, cari harga BTC hari ini"
```

Atau tanpa argumen, nanti ditanya perintahnya:

```bat
python agent.py
```

## Catatan

- Dia lambat: satu langkah 3–10 detik, kadang salah klik. Awasi pas jalan.
- Tiap screenshot = satu panggilan API berbayar. Tugas panjang = banyak panggilan.
- Jangan kasih tugas yang melibatkan password/OTP. Ketik sendiri bagian itu.
