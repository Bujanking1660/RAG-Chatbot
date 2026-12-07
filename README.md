# RAG Chatbot — Asisten Dokumen

Chatbot tanya-jawab dokumen berbasis **RAG (Retrieval-Augmented Generation)**.
Dokumen PDF/TXT/DOCX di folder `data/` dipecah menjadi chunk, di-embed, disimpan
di ChromaDB, lalu dijawab oleh Gemini hanya berdasarkan potongan dokumen yang
relevan — lengkap dengan kutipan sumbernya.

Dibangun dengan **FastAPI**, **LlamaIndex**, **ChromaDB**, dan **Google Gemini**.

## Tampilan

Halaman awal dengan pertanyaan cepat:

<img src="docs/preview-home.png" alt="Halaman awal Asisten Dokumen" width="640">

Jawaban beserta panel sumber yang bisa dibuka:

| Jawaban | Sumber & skor kemiripan |
| --- | --- |
| <img src="docs/preview-chat.png" alt="Jawaban chatbot" width="360"> | <img src="docs/preview-sources.png" alt="Panel sumber jawaban" width="360"> |

> Screenshot di atas memakai data demo dari dokumen contoh tentang metode simpleks.

## Fitur

- **Multi-format** — PDF (per halaman), TXT, dan DOCX.
- **Index persisten** — chunk disimpan di `chroma_db/`, tidak perlu embed ulang setiap start.
- **Embedding multibahasa** — `intfloat/multilingual-e5-small`, cocok untuk dokumen Indonesia.
- **Memori percakapan** — tiap sesi punya konteks sendiri (`condense_plus_context`).
- **Sumber transparan** — setiap jawaban menampilkan file, halaman, skor kemiripan, dan cuplikan teks.
- **UI ringan** — satu file `index.html` tanpa build tool: dark mode, responsif, render markdown sederhana, tombol salin, indikator status server.

## Cara kerja

1. **Ingest** — `load_documents()` membaca semua file di `data/` dan membersihkan spasi/baris berlebih.
2. **Chunking** — `SentenceSplitter` memecah teks menjadi chunk 512 karakter (overlap 50).
3. **Embedding & simpan** — chunk di-embed lalu disimpan ke koleksi Chroma `dokumen_belajar`.
4. **Retrieval** — pertanyaan pengguna di-embed, diambil 4 chunk paling mirip (`similarity_top_k=4`).
5. **Generation** — Gemini menjawab memakai konteks tersebut, dengan instruksi menjawab jujur bila informasi tidak ada.
6. **Response** — API mengembalikan `answer`, `sources[]`, dan `session_id`.

## Struktur proyek

```
.
├── main.py              # API FastAPI + pipeline index & chat
├── index.html           # UI chat (HTML/CSS/JS, tanpa build step)
├── requirements.txt
├── .env.example         # template konfigurasi
├── data/                # dokumen sumber (tidak ikut di-push)
├── chroma_db/           # database vektor, dibuat otomatis (tidak ikut di-push)
└── docs/                # gambar untuk README
```

## Prasyarat

- Python **3.10+**
- API key Google AI Studio ([aistudio.google.com](https://aistudio.google.com/apikey))
- Koneksi internet saat pertama kali jalan (unduh model embedding ±120 MB)

## Menjalankan

**1. Clone dan buat virtual environment**

```bash
git clone https://github.com/Bujanking1660/RAG-Chatbot.git
cd RAG-Chatbot

python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux/macOS
```

**2. Install dependensi**

```bash
pip install -r requirements.txt
```

**3. Siapkan konfigurasi**

```bash
copy .env.example .env        # Windows
# cp .env.example .env        # Linux/macOS
```

Buka `.env` lalu isi API key:

```env
GOOGLE_API_KEY=api_key_kamu
GEMINI_MODEL=gemini-2.5-flash
```

**4. Tambahkan dokumen**

Letakkan file `.pdf`, `.txt`, atau `.docx` di folder `data/`.

```bash
# contoh
data/HD Simpleks-1.pdf
```

**5. Jalankan backend**

```bash
uvicorn main:app --reload
```

Saat pertama dijalankan, index dibuat otomatis (proses embed bisa beberapa menit
tergantung jumlah halaman). Bila dokumen berubah, hapus folder `chroma_db/`
supaya index dibangun ulang.

**6. Buka frontend**

Buka `index.html` di browser (atau lewat ekstensi Live Server). Indikator di
header akan berubah menjadi **Online** bila backend terhubung.

## Konfigurasi

| Variabel | Wajib | Default | Keterangan |
| --- | --- | --- | --- |
| `GOOGLE_API_KEY` | Ya | — | API key Google AI Studio untuk Gemini. |
| `GEMINI_MODEL` | Tidak | `gemini-2.5-flash` | Model Gemini yang dipakai. |

Parameter lain ada di `main.py`: `DATA_DIR`, `CHROMA_DIR`, `COLLECTION`,
`similarity_top_k`, serta `chunk_size`/`chunk_overlap`.

Untuk mengganti alamat backend atau pertanyaan cepat di UI, edit bagian atas
`<script>` pada `index.html`:

```js
const API_URL = "http://localhost:8000";   // ganti saat backend sudah di-deploy
const SUGGESTIONS = [ /* pertanyaan contoh */ ];
```

## API

| Method | Path | Body | Deskripsi |
| --- | --- | --- | --- |
| `GET` | `/health` | — | Status server dan model aktif. |
| `POST` | `/chat` | `{ "message": "...", "session_id": "opsional" }` | Kirim pertanyaan, dapatkan jawaban + sumber. |
| `POST` | `/reset` | `{ "session_id": "..." }` | Hapus riwayat percakapan satu sesi. |

Contoh:

```bash
curl -X POST http://localhost:8000/chat ^
  -H "Content-Type: application/json" ^
  -d "{\"message\":\"Apa isi utama dokumen ini?\"}"
```

Respons:

```json
{
  "answer": "Dokumen ini membahas ...",
  "sources": [
    {
      "file": "HD Simpleks-1.pdf",
      "page": "3",
      "score": 0.912,
      "snippet": "Metode simpleks adalah ..."
    }
  ],
  "session_id": "0f6c..."
}
```

Dokumentasi interaktif tersedia di `http://localhost:8000/docs`.

## Troubleshooting

| Gejala | Penyebab & solusi |
| --- | --- |
| `GOOGLE_API_KEY belum diisi` | File `.env` belum ada atau key kosong. Salin dari `.env.example`. |
| `Folder data/ kosong` | Belum ada dokumen di `data/`. Tambahkan PDF/TXT/DOCX. |
| Jawaban tidak berubah setelah dokumen diganti | Index lama masih dipakai. Hapus folder `chroma_db/` lalu restart. |
| UI menampilkan “Server tidak terhubung” | Backend belum jalan, port bukan 8000, atau `API_URL` di `index.html` salah. |
| Error 500 saat bertanya | Cek terminal backend; biasanya kuota/model API key atau koneksi internet. |
| Proses start lama sekali | Unduhan model embedding pertama kali. Berikutnya memakai cache. |

## Catatan keamanan

- `.env` **tidak** ikut di-commit (sudah ada di `.gitignore`).
- Folder `data/` diabaikan, jadi dokumen pribadi tidak ikut ter-push.
- CORS saat ini `allow_origins=["*"]` untuk keperluan belajar. Saat deploy,
  ganti dengan domain frontend kamu.
