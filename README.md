# RAG Chatbot

Chatbot tanya-jawab dokumen (RAG) dengan FastAPI + LlamaIndex + ChromaDB.
Dokumen PDF/TXT/DOCX di folder `data/` dipecah menjadi chunk, di-embed dengan
`intfloat/multilingual-e5-small`, lalu dijawab oleh Gemini berdasarkan konteks
yang ditemukan. Frontend sederhana ada di `index.html`.

## Struktur

```
main.py          # API FastAPI: /chat, /reset, /health + pembuatan index
index.html       # UI chat
data/            # taruh dokumen sumber di sini (tidak ikut di-push)
chroma_db/       # database vektor, dibuat otomatis (tidak ikut di-push)
```

## Menjalankan

1. Buat virtual environment dan install dependensi:

   ```bash
   python -m venv .venv
   .venv\Scripts\activate        # Windows
   # source .venv/bin/activate   # Linux/macOS
   pip install -r requirements.txt
   ```

2. Salin `.env.example` menjadi `.env`, lalu isi API key Google AI Studio:

   ```
   GOOGLE_API_KEY=...
   GEMINI_MODEL=gemini-2.5-flash
   ```

3. Taruh dokumen PDF/TXT/DOCX di folder `data/`.

4. Jalankan server:

   ```bash
   uvicorn main:app --reload
   ```

   Index dibuat otomatis saat pertama kali dijalankan. Untuk membangun ulang
   setelah dokumen berubah, hapus folder `chroma_db/`.

5. Buka `index.html` di browser (atau lewat live server) untuk mulai bertanya.

## Endpoint

| Method | Path      | Deskripsi                              |
| ------ | --------- | -------------------------------------- |
| GET    | `/health` | Cek status server dan model            |
| POST   | `/chat`   | Kirim `message` (+ `session_id` opsional) |
| POST   | `/reset`  | Hapus riwayat percakapan satu sesi     |
