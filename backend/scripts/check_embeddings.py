"""Exercise real FastEmbed and Chroma on synthetic data without touching configured stores."""
from time import perf_counter
from uuid import uuid4

import chromadb
from app.rag.chroma_store import get_embedding_fn
from app.rag.retrieval import retrieve_passages


def main():
    client = chromadb.EphemeralClient(settings=chromadb.Settings(anonymized_telemetry=False))
    embed = get_embedding_fn()
    name = "benchmark_" + uuid4().hex
    collection = client.create_collection(name, embedding_function=embed)
    cases = [
        ("A SQL transaction can roll back changes after an error.", "How can database writes be undone?"),
        ("Stereo cameras use disparity to estimate depth.", "How do two lenses measure distance?"),
        ("Gradient clipping prevents exploding gradients in recurrent networks.", "How do I stabilize RNN training?"),
        ("The battery stores electricity for the night.", "What powers the device after sunset?"),
        ("TCP retransmits lost packets to deliver data reliably.", "How are missing network segments recovered?"),
        ("Solar panels convert sunlight into electricity.", "How can we generate power from the sun?"),
    ]
    try:
        collection.add(ids=[str(i) for i in range(len(cases))],
                       documents=[doc for doc, _ in cases],
                       metadatas=[dict(resource_id=1, source="demo.pdf", page=i+1) for i in range(len(cases))])
        start = perf_counter()
        top, found = 0, 0
        for i, (_, query) in enumerate(cases):
            results = retrieve_passages(collection, embed, query, 3, where={"resource_id": {"$in": [1]}})
            keys = [p.key for p in results]
            top += int(keys[:1] == [str(i)])
            found += int(str(i) in keys)
            for p in results:
                assert p.label == f"[demo.pdf, p. {int(p.key)+1}]"
        print(f"Embedding benchmark top1={top}/6 top3={found}/6 elapsed={perf_counter()-start:.3f}s")
        assert top >= 4 and found >= 5
    finally:
        client.delete_collection(name)


if __name__ == "__main__":
    main()
