import os
import re
import uuid
from pathlib import Path

import chromadb
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pypdf import PdfReader

from llama_index.core import Document, Settings, StorageContext, VectorStoreIndex
from llama_index.core.node_parser import SentenceSplitter
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.llms.google_genai import GoogleGenAI
from llama_index.vector_stores.chroma import ChromaVectorStore

# ---------- Konfigurasi ----------
load_dotenv()
API_KEY = os.getenv("GOOGLE_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
if not API_KEY:
    raise RuntimeError("GOOGLE_API_KEY belum diisi. Buat file .env dari .env.example")

DATA_DIR = Path("data")
CHROMA_DIR = "chroma_db"
COLLECTION = "dokumen_belajar"

SYSTEM_PROMPT = (
    "Kamu adalah asisten yang menjawab berdasarkan konteks dokumen. "
    "Jawab dalam bahasa Indonesia, singkat dan jelas. "
    "Jika jawabannya tidak ada di konteks, katakan: "
    "'Maaf, informasi itu tidak ada di dokumen.' Jangan mengarang jawaban."
)

Settings.llm = GoogleGenAI(model=MODEL, api_key=API_KEY)
Settings.embed_model = HuggingFaceEmbedding(
    model_name="intfloat/multilingual-e5-small",
    query_instruction="query: ",
    text_instruction="passage: ",
)


# ---------- Load + cleaning dokumen ----------
def bersihkan(teks: str) -> str:
    teks = re.sub(r"[ \t]{2,}", " ", teks)
    teks = re.sub(r"\n{3,}", "\n\n", teks)
    return teks.strip()


def load_documents() -> list[Document]:
    docs = []
    for f in sorted(DATA_DIR.glob("*")):
        ext = f.suffix.lower()
        if ext == ".pdf":
            for i, page in enumerate(PdfReader(str(f)).pages, 1):
                teks = bersihkan(page.extract_text() or "")
                if len(teks) > 20:
                    docs.append(Document(text=teks, metadata={"file_name": f.name, "page_label": str(i)}))
        elif ext == ".txt":
            teks = bersihkan(f.read_text(encoding="utf-8", errors="ignore"))
            if teks:
                docs.append(Document(text=teks, metadata={"file_name": f.name, "page_label": "-"}))
        elif ext == ".docx":
            import docx2txt
            teks = bersihkan(docx2txt.process(str(f)))
            if teks:
                docs.append(Document(text=teks, metadata={"file_name": f.name, "page_label": "-"}))
    return docs


# ---------- Index (ChromaDB persisten) ----------
def build_index() -> VectorStoreIndex:
    client = chromadb.PersistentClient(path=CHROMA_DIR)
    collection = client.get_or_create_collection(COLLECTION)
    vector_store = ChromaVectorStore(chroma_collection=collection)

    if collection.count() > 0:
        print(f"Memakai index yang sudah ada ({collection.count()} chunk)")
        return VectorStoreIndex.from_vector_store(vector_store)

    docs = load_documents()
    if not docs:
        raise RuntimeError("Folder data/ kosong. Taruh file PDF/TXT/DOCX di sana dulu.")
    print(f"Membuat index baru dari {len(docs)} dokumen...")
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    return VectorStoreIndex.from_documents(
        docs,
        storage_context=storage_context,
        transformations=[SentenceSplitter(chunk_size=512, chunk_overlap=50)],
        show_progress=True,
    )


index = build_index()
sessions: dict = {}  # session_id -> chat_engine (punya memori percakapan)


def get_engine(session_id: str):
    if session_id not in sessions:
        sessions[session_id] = index.as_chat_engine(
            chat_mode="condense_plus_context",
            similarity_top_k=4,
            system_prompt=SYSTEM_PROMPT,
        )
    return sessions[session_id]


# ---------- API ----------
app = FastAPI(title="RAG Chatbot")

# Untuk belajar: izinkan semua origin. Saat deploy, ganti dengan domain frontend-mu.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None


class ResetRequest(BaseModel):
    session_id: str


@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL}


# Pakai "def" (bukan "async def") supaya FastAPI menjalankannya di thread terpisah
# dan tidak bentrok dengan event loop (masalah asyncio.run yang muncul di Colab).
@app.post("/chat")
def chat(req: ChatRequest):
    pesan = req.message.strip()
    if not pesan:
        raise HTTPException(status_code=400, detail="Pesan kosong")

    session_id = req.session_id or str(uuid.uuid4())
    try:
        respons = get_engine(session_id).chat(pesan)
    except Exception as e:
        print("ERROR:", repr(e))
        raise HTTPException(status_code=500, detail="Gagal memproses pertanyaan. Coba lagi sebentar.")

    sources = [
        {
            "file": n.metadata.get("file_name", "-"),
            "page": n.metadata.get("page_label", "-"),
            "score": round(float(n.score or 0), 3),
            "snippet": n.text[:200],
        }
        for n in respons.source_nodes
    ]
    return {"answer": str(respons), "sources": sources, "session_id": session_id}


@app.post("/reset")
def reset(req: ResetRequest):
    sessions.pop(req.session_id, None)
    return {"status": "reset"}