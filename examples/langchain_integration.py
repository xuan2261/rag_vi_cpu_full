"""
Example: Using HVHQ RAG with LangChain

Prerequisites:
    pip install langchain langchain-core

Usage:
    python examples/langchain_integration.py
"""

import sys
import os

# Add project root to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from adapters import get_retriever, is_langchain_available


def basic_retrieval():
    """Basic document retrieval example."""
    retriever = get_retriever(kb_name="default", top_k=3)

    query = "Dieu 15 Luat Hai quan quy dinh gi?"
    docs = retriever.retrieve(query)

    print(f"Query: {query}")
    print(f"Found {len(docs)} documents:\n")

    for i, doc in enumerate(docs, 1):
        print(f"[{i}] Source: {doc.metadata.get('source', 'unknown')}")
        print(f"    Score: {doc.metadata.get('score', 0):.3f}")
        print(f"    Preview: {doc.page_content[:200]}...")
        print()


def langchain_qa_chain():
    """Example with LangChain RetrievalQA chain."""
    if not is_langchain_available():
        print("LangChain not installed. Skipping chain example.")
        print("Install with: pip install langchain langchain-core")
        return

    from adapters import HVHQRetriever

    retriever = HVHQRetriever(kb_name="default", top_k=5)

    # Example chain setup (requires LLM)
    # from langchain.chains import RetrievalQA
    # from langchain_community.llms import LlamaCpp
    # llm = LlamaCpp(model_path="models/model/qwen.gguf")
    # chain = RetrievalQA.from_chain_type(
    #     llm=llm,
    #     retriever=retriever,
    #     return_source_documents=True
    # )
    # result = chain.invoke({"query": "Dieu 15 la gi?"})
    # print(result["result"])

    print("LangChain retriever created successfully.")
    print("To use with a chain, provide an LLM instance.")


def external_system_integration():
    """Example: Integrating HVHQ into external system."""

    class LegalBot:
        """Example bot using HVHQ retriever."""

        def __init__(self, kb_name: str = "default"):
            self.retriever = get_retriever(
                kb_name=kb_name,
                top_k=5,
                use_rerank=True
            )

        def get_context(self, question: str) -> str:
            """Get relevant context for a question."""
            docs = self.retriever.retrieve(question)
            if not docs:
                return "Khong tim thay thong tin lien quan."

            context_parts = []
            for i, doc in enumerate(docs, 1):
                source = doc.metadata.get("source", "unknown")
                context_parts.append(f"[{i}] ({source})\n{doc.page_content}")

            return "\n\n".join(context_parts)

    # Usage example (requires server running)
    # bot = LegalBot()
    # context = bot.get_context("Quy dinh ve ky luat trong hai quan?")
    # print("Retrieved context:")
    # print(context[:500] + "...")
    print("LegalBot class defined. Uncomment usage when server is running.")


if __name__ == "__main__":
    print("=" * 60)
    print("HVHQ LangChain Integration Examples")
    print("=" * 60)

    print("\n1. Basic Retrieval:")
    print("-" * 40)
    print("(Uncomment basic_retrieval() when server is running)")
    # basic_retrieval()

    print("\n2. LangChain QA Chain:")
    print("-" * 40)
    langchain_qa_chain()

    print("\n3. External System Integration:")
    print("-" * 40)
    external_system_integration()
