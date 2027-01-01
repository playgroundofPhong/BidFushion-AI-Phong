"""
Advanced RAG: Semantic Chunking + Qdrant Indexing

Flow:
1. Split markdown by page boundaries
2. Within each page, use sliding window embedding similarity to find semantic breakpoints
3. Where similarity between consecutive segments DROPS sharply → split chunk
4. Each chunk stores: text, page_index, section (from TOC), bbox range
5. Embed with Gemini gemini-embedding-001 → store in Qdrant

Query:
- Input: requirement text → embed → search top-K similar chunks
- Return: relevant chunks with page references for LLM context
"""
import json
import logging
import math
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from google import genai
from google.genai import types
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue

from app.config import settings
from app.agents.shared.cost_tracker import get_tracker

logger = logging.getLogger(__name__)

EMBED_MODEL = settings.GEMINI_EMBED_MODEL
EMBED_DIM = settings.GEMINI_EMBED_DIM
COLLECTION_PREFIX = "tender_"


# ============================================================
# Gemini Embedding Client
# ============================================================

def _embed_texts(texts: list[str], node: str = "") -> list[list[float]]:
    """Call Gemini embedding API (gemini-embedding-001) using the shared multi-key rotator."""
    if not texts:
        return []

    from app.agents.shared.llm_client import (
        BACKOFF_BASE_S,
        DEFAULT_COOLDOWN_S,
        MAX_MODEL_TRANSIENT_RETRIES,
        is_key_error,
        is_transient_model_error,
        iter_gemini_keys,
        mark_gemini_key_cooldown,
        mark_gemini_key_success,
    )

    candidates = iter_gemini_keys()
    if not candidates:
        raise RuntimeError("Gemini API key not found. Set GEMINI_API_KEYS or API_KEY in .env")

    model_name = settings.GEMINI_EMBED_MODEL or EMBED_MODEL
    dim = settings.GEMINI_EMBED_DIM or EMBED_DIM

    tracker = get_tracker()
    t0 = time.time()

    last_err: Exception | None = None
    key_idx_ptr = 0
    transient_retries = 0
    while key_idx_ptr < len(candidates):
        idx, total, api_key = candidates[key_idx_ptr]
        try:
            client = genai.Client(api_key=api_key)
            all_vectors: list[list[float]] = []
            # Gemini batch embed_content: keep batch <= 100 for reliability and latency
            BATCH = min(100, len(texts))
            for i in range(0, len(texts), BATCH):
                batch = texts[i:i + BATCH]
                resp = client.models.embed_content(
                    model=model_name,
                    contents=batch,
                    config=types.EmbedContentConfig(output_dimensionality=dim),
                )
                embeddings = getattr(resp, "embeddings", None) or []
                if len(embeddings) != len(batch):
                    raise RuntimeError(
                        f"Gemini embedding mismatch: expected {len(batch)} vectors, got {len(embeddings)}"
                    )
                for item in embeddings:
                    all_vectors.append(list(item.values))

            mark_gemini_key_success(idx, api_key)
            est_tokens = max(1, sum(len(t) for t in texts) // 4)
            duration = time.time() - t0
            tracker.log_embedding(model_name, est_tokens, dim, len(texts), duration, node)
            return all_vectors
        except Exception as err:
            last_err = err
            if is_key_error(err):
                mark_gemini_key_cooldown(api_key)
                key_idx_ptr += 1
                if key_idx_ptr < len(candidates):
                    next_idx = candidates[key_idx_ptr][0]
                    logger.warning(f"[embed] key#{idx}/{total} key-error ({str(err)[:100]}) — cooldown {int(DEFAULT_COOLDOWN_S)}s, switching to key#{next_idx}/{total}")
                    continue
                raise
            if is_transient_model_error(err) and transient_retries < MAX_MODEL_TRANSIENT_RETRIES:
                delay = BACKOFF_BASE_S * (2 ** transient_retries)
                transient_retries += 1
                logger.warning(f"[embed] key#{idx}/{total} transient/503 ({str(err)[:100]}) — NO key cooldown, retrying in {delay:.1f}s (retry {transient_retries}/{MAX_MODEL_TRANSIENT_RETRIES})")
                time.sleep(delay)
                key_idx_ptr = (key_idx_ptr + 1) % len(candidates)
                continue
            raise

    assert last_err is not None
    raise last_err


# ============================================================
# Semantic Chunking
# ============================================================

@dataclass
class Chunk:
    text: str
    page: int
    section: str = ""
    section_abbr: str = ""
    priority: str = ""
    chunk_index: int = 0
    start_line: int = 0
    end_line: int = 0
    char_count: int = 0


def _cosine_sim(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return dot / (na * nb) if na > 0 and nb > 0 else 0


def semantic_chunk(
    markdown_path: str,
    toc_data: dict,
    min_chunk_size: int = 200,
    max_chunk_size: int = 1500,
    similarity_threshold: float = 0.3,
    priorities: list[str] | None = None,
) -> list[Chunk]:
    """
    Semantic chunking — CHỈ chunk các trang quan trọng (P0, P1 theo TOC).

    Args:
        priorities: Chỉ chunk pages thuộc mức ưu tiên này. Default ["P0", "P1"].
                    Bỏ qua P2 (biểu mẫu, phụ lục) để tiết kiệm embedding.
    """
    if priorities is None:
        priorities = ["P0", "P1"]

    content = Path(markdown_path).read_text(encoding="utf-8")

    # Build page→section mapping from TOC, filter by priority
    page_section_map: dict[int, dict] = {}
    target_pages: set[int] = set()
    for section in toc_data.get("cau_truc", []):
        prio = section.get("muc_do", "P2")
        start = section.get("trang_bat_dau", 0)
        end = section.get("trang_ket_thuc", start)
        for p in range(start, end + 1):
            page_section_map[p] = {
                "name": section.get("ten", ""),
                "abbr": section.get("ten_viet_tat", ""),
                "priority": prio,
            }
            if prio in priorities:
                target_pages.add(p)

    logger.info(f"Chunking {len(target_pages)} pages (priorities={priorities}) out of {len(page_section_map)} mapped pages")

    # Split by page
    page_splits = content.split("# Trang ")
    all_chunks: list[Chunk] = []
    chunk_idx = 0

    for page_block in page_splits[1:]:  # Skip metadata
        lines = page_block.split("\n")
        try:
            page_num = int(lines[0].strip())
        except ValueError:
            continue

        # Skip pages not in target priorities
        if target_pages and page_num not in target_pages:
            continue

        page_text = "\n".join(lines[1:]).strip()
        if len(page_text) < 50:
            continue

        section_info = page_section_map.get(page_num, {"name": "", "abbr": "", "priority": "P2"})

        # Split page into paragraphs (by double newline or heading)
        paragraphs = []
        current = []
        for line in page_text.split("\n"):
            stripped = line.strip()
            if not stripped and current:
                paragraphs.append("\n".join(current))
                current = []
            elif stripped.startswith("##") and current:
                paragraphs.append("\n".join(current))
                current = [stripped]
            else:
                current.append(line)
        if current:
            paragraphs.append("\n".join(current))

        # Filter tiny paragraphs, merge into segments of reasonable size
        segments = []
        buf = ""
        for p in paragraphs:
            p = p.strip()
            if not p:
                continue
            if len(buf) + len(p) < min_chunk_size:
                buf += "\n" + p if buf else p
            else:
                if buf:
                    segments.append(buf)
                buf = p
        if buf:
            segments.append(buf)

        # Phase 1: paragraph-level chunks (no embedding yet)
        for seg in segments:
            text = seg[:max_chunk_size].strip()
            if len(text) > 50:
                all_chunks.append(Chunk(
                    text=text, page=page_num,
                    section=section_info["name"], section_abbr=section_info["abbr"],
                    priority=section_info["priority"], chunk_index=chunk_idx,
                    char_count=len(text),
                ))
                chunk_idx += 1

    logger.info(f"Phase 1 (paragraph split): {len(all_chunks)} chunks from {len(target_pages)} pages")

    if not all_chunks:
        return all_chunks

    # Phase 2: semantic merge — embed ALL chunks in 1 batch, merge adjacent similar ones
    logger.info("Phase 2: embedding all chunks for semantic merge...")
    all_texts = [c.text for c in all_chunks]
    all_vecs = _embed_texts(all_texts, node="semantic_chunk")

    # Find merge points: if consecutive chunks on same page have HIGH similarity, merge them
    merged: list[Chunk] = [all_chunks[0]]
    for i in range(1, len(all_chunks)):
        prev = merged[-1]
        curr = all_chunks[i]

        # Only merge if same page and combined size is reasonable
        if prev.page == curr.page and prev.char_count + curr.char_count < max_chunk_size:
            sim = _cosine_sim(all_vecs[i - 1], all_vecs[i])
            if sim > similarity_threshold:
                # Merge: high similarity = same topic
                prev.text = prev.text + "\n" + curr.text
                prev.char_count = len(prev.text)
                continue

        merged.append(curr)

    # Re-index
    for i, c in enumerate(merged):
        c.chunk_index = i

    logger.info(f"Phase 2 (semantic merge): {len(all_chunks)} → {len(merged)} chunks (merged {len(all_chunks) - len(merged)} similar adjacent)")
    return merged


# ============================================================
# Qdrant Indexing
# ============================================================

def index_chunks(
    tender_id: str,
    chunks: list[Chunk],
    batch_size: int = 32,
) -> str:
    """
    Embed chunks and store in Qdrant collection.
    Collection name: tender_{tender_id}
    """
    collection_name = f"{COLLECTION_PREFIX}{tender_id[:8]}"
    client = QdrantClient(url=settings.QDRANT_URL)

    # Create/recreate collection
    try:
        client.delete_collection(collection_name)
    except Exception:
        pass

    client.create_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(size=EMBED_DIM, distance=Distance.COSINE),
    )
    logger.info(f"Created Qdrant collection: {collection_name}")

    # Embed and upsert in batches
    for i in range(0, len(chunks), batch_size):
        batch = chunks[i:i + batch_size]
        texts = [c.text for c in batch]
        vectors = _embed_texts(texts, node="qdrant_index")

        points = []
        for j, (chunk, vec) in enumerate(zip(batch, vectors)):
            points.append(PointStruct(
                id=i + j,
                vector=vec,
                payload={
                    "text": chunk.text,
                    "page": chunk.page,
                    "section": chunk.section,
                    "section_abbr": chunk.section_abbr,
                    "priority": chunk.priority,
                    "chunk_index": chunk.chunk_index,
                    "char_count": chunk.char_count,
                },
            ))

        client.upsert(collection_name=collection_name, points=points)
        logger.info(f"Indexed batch {i // batch_size + 1}: {len(points)} chunks")

    logger.info(f"Qdrant indexing complete: {len(chunks)} chunks in {collection_name}")
    return collection_name


# ============================================================
# RAG Query
# ============================================================

def query_chunks(
    tender_id: str,
    query_text: str,
    top_k: int = 5,
    priority_filter: str | None = None,
    page_filter: int | None = None,
) -> list[dict]:
    """
    Query Qdrant for relevant chunks.
    Returns list of {text, page, section, score}.
    """
    collection_name = f"{COLLECTION_PREFIX}{tender_id[:8]}"
    client = QdrantClient(url=settings.QDRANT_URL)

    # Embed query
    query_vec = _embed_texts([query_text], node="rag_query")[0]

    # Build filter
    conditions = []
    if priority_filter:
        conditions.append(FieldCondition(key="priority", match=MatchValue(value=priority_filter)))
    if page_filter:
        conditions.append(FieldCondition(key="page", match=MatchValue(value=page_filter)))

    search_filter = Filter(must=conditions) if conditions else None

    results = client.query_points(
        collection_name=collection_name,
        query=query_vec,
        limit=top_k,
        query_filter=search_filter,
    )

    chunks = []
    for hit in results.points:
        chunks.append({
            "text": hit.payload["text"],
            "page": hit.payload["page"],
            "section": hit.payload["section"],
            "section_abbr": hit.payload.get("section_abbr", ""),
            "priority": hit.payload.get("priority", ""),
            "score": round(hit.score, 4),
        })

    logger.info(f"RAG query: '{query_text[:40]}...' → {len(chunks)} results (top score: {chunks[0]['score'] if chunks else 0})")
    return chunks


def query_for_requirement(
    tender_id: str,
    requirement_text: str,
    top_k: int = 5,
) -> str:
    """
    Query relevant chunks for a requirement, return as formatted context for LLM.
    """
    chunks = query_chunks(tender_id, requirement_text, top_k=top_k)
    if not chunks:
        return "(Không tìm thấy nội dung liên quan trong HSMT)"

    context_parts = []
    for c in chunks:
        context_parts.append(f"[Trang {c['page']} — {c['section_abbr'] or c['section']} — similarity:{c['score']}]\n{c['text']}")

    return "\n\n---\n\n".join(context_parts)
