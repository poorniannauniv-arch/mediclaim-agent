from __future__ import annotations


def create_embeddings():
    """
    Local embedding model.

    This keeps patient data local instead of sending policy/query data
    to an external embedding API.
    """

    from langchain_huggingface import (
        HuggingFaceEmbeddings,
    )

    return HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2"
    )