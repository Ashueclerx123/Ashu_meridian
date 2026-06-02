import json
import os
import re
from typing import Dict, Any, Optional

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

from src.RAG import rag_engine
from src.database import db_manager


load_dotenv()


class MeridianWealthAgent:
    def __init__(self):
        self.llm = ChatOpenAI(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            temperature=0.2
        )

    def detect_client_id(self, message: str, client_id: Optional[str]) -> Optional[str]:
        if client_id:
            return client_id
        match = re.search(r"CLT-\d{3}", message.upper())
        if match:
            return match.group(0)
        return None

    def detect_route(self, message: str, client_id: Optional[str]) -> str:
        lower_message = message.lower()
        db_keywords = [
            "client", "holding", "holdings", "portfolio", "aum",
            "ticker", "market data", "unrealized", "gain", "loss",
            "relationship manager", "risk profile"
        ]

        if client_id:
            return "pdf_rag_plus_database"

        if any(keyword in lower_message for keyword in db_keywords):
            return "pdf_rag_plus_database"

        return "pdf_rag_only"

    def run(self, message: str, client_id: Optional[str] = None) -> Dict[str, Any]:
        resolved_client_id = self.detect_client_id(message, client_id)
        route = self.detect_route(message, resolved_client_id)

        retrieved_context = rag_engine.retrieve(message, top_k=5)

        database_context = {}
        if route == "pdf_rag_plus_database":
            database_context = db_manager.get_client_context(resolved_client_id)

        prompt = f"""
You are an internal assistant for Meridian Wealth Partners.

Use two sources:
1. Policy PDF context retrieved from ChromaDB.
2. SQLite database context for clients, holdings, and market data.

Rules:
- Answer in simple business language.
- If database_context has an error, explain the issue clearly.
- Do not invent client data.
- Do not invent policy rules.
- If information is missing, say what is missing.
- For policy answers, mention which policy/source context supports the answer when possible.
- For client portfolio answers, use database numbers exactly as provided.
- Keep answer clear and practical.

User question:
{message}

Resolved client_id:
{resolved_client_id}

Route:
{route}

Retrieved PDF policy context:
{json.dumps(retrieved_context, indent=2)}

SQLite database context:
{json.dumps(database_context, indent=2)}

Now provide the final answer.
"""
        response = self.llm.invoke(prompt)

        return {
            "response": response.content,
            "route": route,
            "client_id": resolved_client_id,
            "retrieved_context": retrieved_context,
            "database_context": database_context
        }
