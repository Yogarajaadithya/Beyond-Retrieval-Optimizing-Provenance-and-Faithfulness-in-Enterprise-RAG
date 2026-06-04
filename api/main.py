"""
main.py — FastAPI application entry point.

Run with:
    uvicorn api.main:app --reload --port 8000
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from api.routes.query import router as query_router

load_dotenv()

app = FastAPI(
    title="Thesis RAG API",
    description="Three-mode RAG system: Normal / Graph / PageIndex",
    version="1.0.0",
)

# Allow the React (Vite) frontend on localhost:5173 (and 3000) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(query_router)


@app.get("/health")
def health():
    return {"status": "ok", "message": "Thesis RAG API is running"}
