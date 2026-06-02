import os
from pathlib import Path
from typing import List, Dict, Any

import chromadb
from dotenv import load_dotenv
from langchain_openai import OpenAIEmbeddings
from pypdf import PdfReader


load_dotenv()


class RAGEngine:
    def __init__(self):
        self.policy_docs_dir = Path(os.getenv("POLICY_DOCS_DIR", "data/policy_documents"))
        self.persist_dir = Path(os.getenv("CHROMA_PERSIST_DIR", "vector_db/chroma"))
        self.collection_name = os.getenv("CHROMA_COLLECTION_NAME", "meridian_wealth_policy_docs")
        self.embedding_model_name = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")

        self.policy_docs_dir.mkdir(parents=True, exist_ok=True)
        self.persist_dir.mkdir(parents=True, exist_ok=True)

        self.client = chromadb.PersistentClient(path=str(self.persist_dir))
        self.collection = self.client.get_or_create_collection(name=self.collection_name)
        self.embeddings = OpenAIEmbeddings(model=self.embedding_model_name)

    def reset_collection(self):
        try:
            self.client.delete_collection(name=self.collection_name)
        except Exception:
            pass
        self.collection = self.client.get_or_create_collection(name=self.collection_name)

    def read_pdf_file(self, file_path: Path) -> str:
        reader = PdfReader(str(file_path))
        pages = []
        for page_no, page in enumerate(reader.pages, start=1):
            page_text = page.extract_text() or ""
            if page_text.strip():
                pages.append(f"Source: {file_path.name} | Page: {page_no}\n{page_text}")
        return "\n\n".join(pages)

    def chunk_text(self, text: str, chunk_size: int = 1200, overlap: int = 200) -> List[str]:
        chunks = []
        start = 0
        while start < len(text):
            end = start + chunk_size
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            start = end - overlap
        return chunks

    def ingest_policy_documents(self, force: bool = False) -> Dict[str, Any]:
        pdf_files = sorted(self.policy_docs_dir.glob("*.pdf"))

        if force:
            self.reset_collection()

        if self.collection.count() > 0 and not force:
            return {
                "status": "already_ingested",
                "message": "ChromaDB already has documents. Use force=true to re-ingest.",
                "pdf_files_found": len(pdf_files),
                "chunks_added": 0,
                "collection_count": self.collection.count()
            }

        if not pdf_files:
            return {
                "status": "no_files",
                "message": f"No PDF files found in {self.policy_docs_dir}.",
                "pdf_files_found": 0,
                "chunks_added": 0,
                "collection_count": self.collection.count()
            }

        ids, chunks, metadatas = [], [], []

        for pdf_index, pdf_path in enumerate(pdf_files):
            text = self.read_pdf_file(pdf_path)
            for chunk_index, chunk in enumerate(self.chunk_text(text)):
                ids.append(f"{pdf_path.stem}_{pdf_index}_{chunk_index}")
                chunks.append(chunk)
                metadatas.append({
                    "source": pdf_path.name,
                    "path": str(pdf_path),
                    "chunk_index": chunk_index
                })

        if not chunks:
            return {
                "status": "empty_text",
                "message": "PDF files were found, but no extractable text was found.",
                "pdf_files_found": len(pdf_files),
                "chunks_added": 0,
                "collection_count": self.collection.count()
            }

        embeddings = self.embeddings.embed_documents(chunks)
        self.collection.add(ids=ids, documents=chunks, embeddings=embeddings, metadatas=metadatas)

        return {
            "status": "success",
            "message": "PDF policy documents ingested successfully into ChromaDB.",
            "pdf_files_found": len(pdf_files),
            "chunks_added": len(chunks),
            "collection_count": self.collection.count()
        }

    def retrieve(self, query: str, top_k: int = 5) -> List[str]:
        if self.collection.count() == 0:
            return ["No documents found in ChromaDB. Please call POST /main/ingest first."]

        query_embedding = self.embeddings.embed_query(query)
        result = self.collection.query(query_embeddings=[query_embedding], n_results=top_k)

        documents = result.get("documents", [[]])
        metadatas = result.get("metadatas", [[]])

        if not documents or not documents[0]:
            return []

        output = []
        for doc, meta in zip(documents[0], metadatas[0]):
            source = meta.get("source", "unknown")
            output.append(f"[{source}]\n{doc}")
        return output


rag_engine = RAGEngine()
