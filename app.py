import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from src.agent import MeridianWealthAgent
from src.RAG import rag_engine
from src.database import db_manager
from src.schema import ChatRequest, ChatResponse, IngestResponse


load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="Meridian Wealth RAG FastAPI",
    description="FastAPI app using PDF policies, ChromaDB vector store, SQLite client database, and OpenAI LLM.",
    version="1.0.0",
)

app.mount(
    "/static",
    StaticFiles(directory=str(BASE_DIR / "frontend" / "static")),
    name="static",
)

templates = Jinja2Templates(directory=str(BASE_DIR / "frontend" / "templates"))

agent = MeridianWealthAgent()


@app.on_event("startup")
def startup_event():
    Path(os.getenv("POLICY_DOCS_DIR", "data/policy_documents")).mkdir(parents=True, exist_ok=True)
    Path("vector_db").mkdir(parents=True, exist_ok=True)


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse(request, "index.html")


@app.get("/health")
def health():
    return {
        "status": "ok",
        "message": "Meridian Wealth FastAPI is running.",
        "policy_docs_dir": os.getenv("POLICY_DOCS_DIR", "data/policy_documents"),
        "sqlite_db_path": os.getenv("SQLITE_DB_PATH", "vector_db/meridian_wealth.db"),
        "chroma_persist_dir": os.getenv("CHROMA_PERSIST_DIR", "vector_db/chroma"),
        "openai_key_loaded": bool(os.getenv("OPENAI_API_KEY")),
        "database_available": db_manager.database_exists()
    }


@app.get("/agentinfo")
def agentinfo():
    return {
        "agent_name": "Meridian Wealth Policy and Portfolio Assistant",
        "framework": "FastAPI",
        "llm": "OpenAI Chat Model",
        "vector_db": "ChromaDB",
        "sqlite_db": os.getenv("SQLITE_DB_PATH", "vector_db/meridian_wealth.db"),
        "pdf_folder": os.getenv("POLICY_DOCS_DIR", "data/policy_documents"),
        "available_endpoints": [
            "GET /",
            "GET /health",
            "GET /agentinfo",
            "POST /main/ingest",
            "POST /main/chat"
        ],
        "example_questions": [
            "What is the asset allocation for a moderate profile?",
            "What are the quarterly reporting requirements?",
            "What is the rebalancing threshold for domestic equity?",
            "Show me details for client CLT-001",
            "What are the holdings for CLT-002?",
            "Summarize risk management rules for aggressive clients."
        ]
    }


@app.post("/main/ingest", response_model=IngestResponse)
def ingest_documents(force: bool = False):
    result = rag_engine.ingest_policy_documents(force=force)
    return IngestResponse(**result)


@app.post("/main/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    result = agent.run(
        message=request.message,
        client_id=request.client_id
    )
    return ChatResponse(**result)
