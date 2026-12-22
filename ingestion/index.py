"""Rebuild the index: python -m ingestion.index"""
import shutil
from pathlib import Path

from qdrant_client import QdrantClient, models

from app.ollama import EMBED_MODEL, embed

from .parse import load_chunks

COLLECTION = "passages"


def build(client: QdrantClient, chunks, embed_fn=embed) -> None:
    vectors = embed_fn([c.text for c in chunks], "search_document")
    if client.collection_exists(COLLECTION):
        client.delete_collection(COLLECTION)
    client.create_collection(
        COLLECTION,
        vectors_config=models.VectorParams(size=len(vectors[0]), distance=models.Distance.COSINE),
    )
    client.upsert(COLLECTION, points=[
        models.PointStruct(id=i, vector=v, payload=c.to_dict())
        for i, (c, v) in enumerate(zip(chunks, vectors))
    ])


def main() -> None:
    shutil.rmtree("index", ignore_errors=True)
    Path("index").mkdir()
    chunks = load_chunks("sample_data")
    client = QdrantClient(path="index")
    build(client, chunks)
    client.close()
    print(f"Indexed {len(chunks)} passages with {EMBED_MODEL}")


if __name__ == "__main__":
    main()
