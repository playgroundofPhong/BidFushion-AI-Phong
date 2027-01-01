"""
Capability RAG: Embed hồ sơ năng lực doanh nghiệp → Qdrant.

Nghiệp vụ đúng:
- Hồ sơ năng lực DN (HĐ, nhân sự, chứng chỉ, tài chính) = BẰNG CHỨNG → embed vào Qdrant
- Yêu cầu HSMT = CÂU HỎI → dùng để query Qdrant tìm bằng chứng phù hợp
- LLM nhận: yêu cầu + top-K bằng chứng retrieved → đánh giá 3 tầng

Collection: capability_{company_id[:8]}
Mỗi vector payload: text, type (contract/personnel/financial/cert/partner/equipment), source_id, metadata
"""
from datetime import date
import json
import logging
import time
from dataclasses import dataclass, field

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchAny, MatchValue

from app.config import settings
from app.agents.shared.rag_indexer import _embed_texts, EMBED_DIM

logger = logging.getLogger(__name__)

COLLECTION_PREFIX = "capability_"


@dataclass
class EvidenceChunk:
    text: str
    evidence_type: str  # contract, personnel, financial, certification, partner, equipment
    source_id: str = ""
    source_name: str = ""
    metadata: dict = field(default_factory=dict)


def build_evidence_chunks(capabilities: dict) -> list[EvidenceChunk]:
    """
    Chuyển hồ sơ năng lực DN thành chunks để embed.
    Mỗi HĐ, nhân sự, chứng chỉ... = 1 chunk với text mô tả đầy đủ.
    """
    chunks: list[EvidenceChunk] = []

    # Company overview
    company = capabilities.get("company", {})
    if company:
        csettings = company.get("settings") or {}
        text = f"Doanh nghiệp: {company.get('name', '')}. MST: {company.get('tax_code', '')}. "
        text += f"Vốn điều lệ: {company.get('charter_capital', 0) or 0:,} VND. "
        text += f"Lĩnh vực: {', '.join(company.get('industry', []) or [])}. "
        if csettings.get("enterprise_size_vi") or csettings.get("enterprise_size"):
            text += f"Cấp doanh nghiệp: {csettings.get('enterprise_size_vi') or csettings.get('enterprise_size')}. "
        tax = csettings.get("tax_clearance") or {}
        if tax.get("filed") or tax.get("paid"):
            text += f"Nghĩa vụ thuế năm {tax.get('last_year', '')}: đã kê khai={tax.get('filed')}, đã nộp thuế={tax.get('paid')}, xác nhận={tax.get('doc_ref', '')}. "
        if company.get("parent_company"):
            text += f"Công ty mẹ: {company.get('parent_company', '')}."
        chunks.append(EvidenceChunk(
            text=text, evidence_type="company",
            source_id=str(company.get("id", "")),
            source_name=company.get("name", ""),
        ))

    # Contracts — mỗi HĐ là 1 chunk
    for c in capabilities.get("contracts", []):
        val = c.get("contract_value", 0) or 0
        text = f"Hợp đồng: {c.get('contract_name', '')}. "
        text += f"Số HĐ: {c.get('contract_number', '')}. "
        text += f"Khách hàng: {c.get('client_name', '')}. "
        text += f"Giá trị: {val:,} VND. "
        text += f"Phạm vi: {c.get('scope', '')}. "
        text += f"Ký: {c.get('signed_date', '')}. Nghiệm thu: {c.get('completion_date', '')}. "
        text += f"Trạng thái: {c.get('status', '')}."
        if c.get("relevant_keywords"):
            rk = c["relevant_keywords"]
            if isinstance(rk, list):
                text += f" Từ khóa: {', '.join(str(x) for x in rk)}."
            elif isinstance(rk, dict):
                parts = []
                for k in ("sector", "project_grade", "structure_type", "role"):
                    if rk.get(k):
                        parts.append(f"{k}={rk[k]}")
                if isinstance(rk.get("tags"), list):
                    parts.extend(str(x) for x in rk["tags"])
                if parts:
                    text += f" Phân loại: {', '.join(parts)}."

        chunks.append(EvidenceChunk(
            text=text, evidence_type="contract",
            source_id=str(c.get("id", "")),
            source_name=c.get("contract_name", ""),
            metadata={"value": val, "client": c.get("client_name", "")},
        ))

    # Personnel — mỗi người = 1 chunk
    for p in capabilities.get("personnel", []):
        certs = p.get("certifications", []) or []
        if isinstance(certs, str):
            certs = [certs]
        text = f"Nhân sự: {p.get('full_name', '')}. "
        text += f"Vị trí: {p.get('position', '')}. "
        text += f"Chứng chỉ: {', '.join(certs) if certs else 'Không có'}. "
        text += f"Kinh nghiệm: {p.get('years_experience', 0)} năm. "
        text += f"Học vấn: {p.get('education') or p.get('qualification', '')}. "
        if p.get("projects_participated"):
            proj = p["projects_participated"] if isinstance(p["projects_participated"], list) else [p["projects_participated"]]
            text += f"Dự án đã tham gia: {'; '.join(str(x) for x in proj)}. "
        text += f"Trạng thái: {p.get('availability', '')}."

        chunks.append(EvidenceChunk(
            text=text, evidence_type="personnel",
            source_id=str(p.get("id", "")),
            source_name=p.get("full_name", ""),
            metadata={"certifications": certs, "experience": p.get("years_experience", 0)},
        ))

    # Financials — mỗi năm = 1 chunk
    for f in capabilities.get("financials", []):
        equity = f.get("equity", 0) or 0
        revenue = f.get("revenue", 0) or 0
        total_assets = f.get("total_assets", 0) or 0
        credit_line = f.get("credit_line", 0) or 0
        text = f"Tài chính năm {f.get('year', '')}. "
        text += f"Vốn chủ sở hữu (tài sản ròng): {equity:,} VND. "
        text += f"Doanh thu: {revenue:,} VND. "
        if total_assets:
            text += f"Tổng tài sản: {total_assets:,} VND. "
        if credit_line:
            text += f"Hạn mức tín dụng khả dụng (nguồn lực tài chính): {credit_line:,} VND. "
        text += f"Kiểm toán: {'Có' if f.get('audited') else 'Chưa'}"
        if f.get("auditor"):
            text += f" bởi {f['auditor']}"
        text += "."

        chunks.append(EvidenceChunk(
            text=text, evidence_type="financial",
            source_id=str(f.get("id", "")),
            source_name=f"BCTC {f.get('year', '')}",
            metadata={"equity": equity, "year": f.get("year")},
        ))

    # Certifications (compute dynamic expiry status against today so stale 'valid' rows are caught)
    today_iso = date.today().isoformat()
    for c in capabilities.get("certifications", []):
        exp = str(c.get("expiry_date") or "")[:10]
        raw_status = str(c.get("status") or "valid")
        effective_status = "expired" if (exp and len(exp) == 10 and exp < today_iso) else raw_status
        text = f"Chứng chỉ: {c.get('cert_name', '')}. "
        text += f"Cấp bởi: {c.get('issuer', '')}. "
        text += f"Ngày cấp: {c.get('issue_date', '')}. Hết hạn: {exp}. "
        text += f"Phạm vi: {c.get('scope', '')}. "
        text += f"Trạng thái thực tế ({today_iso}): {'ĐÃ HẾT HẠN' if effective_status == 'expired' else effective_status}."

        chunks.append(EvidenceChunk(
            text=text, evidence_type="certification",
            source_id=str(c.get("id", "")),
            source_name=c.get("cert_name", ""),
            metadata={"expiry_date": exp, "effective_status": effective_status},
        ))

    # Partners
    for p in capabilities.get("partners", []):
        text = f"Đối tác: {p.get('partner_name', '')}. "
        text += f"Loại: {p.get('partnership_type', '')}. "
        text += f"Năng lực: {p.get('capability', '')}. "
        text += f"Hợp tác từ: {p.get('cooperation_since', '')}."

        chunks.append(EvidenceChunk(
            text=text, evidence_type="partner",
            source_id=str(p.get("id", "")),
            source_name=p.get("partner_name", ""),
        ))

    # Equipment
    for e in capabilities.get("equipment", []):
        text = f"Thiết bị: {e.get('equipment_name', '')}. "
        text += f"Số lượng: {e.get('quantity', 0)}. "
        if e.get("capacity") is not None:
            text += f"Công suất/dung tích: {e.get('capacity')}. "
        text += f"Tình trạng: {e.get('status_label', '')}. "
        text += f"Mô tả: {e.get('description', '')}."

        chunks.append(EvidenceChunk(
            text=text, evidence_type="equipment",
            source_id=str(e.get("id", "")),
            source_name=e.get("equipment_name", ""),
        ))

    logger.info(f"Built {len(chunks)} evidence chunks from capabilities")
    return chunks


def index_capabilities(company_id: str, capabilities: dict) -> str:
    """
    Embed hồ sơ năng lực DN → Qdrant.
    Chạy 1 lần khi DN cập nhật năng lực, tái sử dụng cho mọi gói thầu.
    """
    chunks = build_evidence_chunks(capabilities)
    if not chunks:
        logger.warning("No capability chunks to index")
        return ""

    collection_name = f"{COLLECTION_PREFIX}{company_id[:8]}"
    client = QdrantClient(url=settings.QDRANT_URL)

    # Recreate collection
    try:
        client.delete_collection(collection_name)
    except Exception:
        pass

    client.create_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(size=EMBED_DIM, distance=Distance.COSINE),
    )

    # Embed all chunks in 1 batch
    texts = [c.text for c in chunks]
    vectors = _embed_texts(texts, node="capability_index")

    # Upsert
    points = []
    for i, (chunk, vec) in enumerate(zip(chunks, vectors)):
        points.append(PointStruct(
            id=i,
            vector=vec,
            payload={
                "text": chunk.text,
                "evidence_type": chunk.evidence_type,
                "source_id": chunk.source_id,
                "source_name": chunk.source_name,
                "metadata": chunk.metadata,
            },
        ))

    client.upsert(collection_name=collection_name, points=points)
    logger.info(f"Indexed {len(points)} capability chunks → {collection_name}")
    return collection_name


def retrieve_evidence(
    company_id: str,
    requirement_text: str,
    top_k: int = 5,
    evidence_type_filter: str | list[str] | None = None,
    score_threshold: float | None = None,
) -> list[dict]:
    """
    Query: yêu cầu HSMT → retrieve bằng chứng năng lực phù hợp nhất.
    Supports single type, list of allowed types (`MatchAny`), and cosine `score_threshold`.
    """
    collection_name = f"{COLLECTION_PREFIX}{company_id[:8]}"
    client = QdrantClient(url=settings.QDRANT_URL)

    query_vec = _embed_texts([requirement_text], node="evidence_query")[0]

    conditions = []
    if isinstance(evidence_type_filter, str) and evidence_type_filter:
        conditions.append(FieldCondition(key="evidence_type", match=MatchValue(value=evidence_type_filter)))
    elif isinstance(evidence_type_filter, list) and evidence_type_filter:
        conditions.append(FieldCondition(key="evidence_type", match=MatchAny(any=evidence_type_filter)))

    search_filter = Filter(must=conditions) if conditions else None

    results = client.query_points(
        collection_name=collection_name,
        query=query_vec,
        limit=top_k,
        query_filter=search_filter,
        score_threshold=score_threshold,
    )

    evidence = []
    for hit in results.points:
        evidence.append({
            "text": hit.payload["text"],
            "evidence_type": hit.payload["evidence_type"],
            "source_id": hit.payload.get("source_id", ""),
            "source_name": hit.payload.get("source_name", ""),
            "score": round(hit.score, 4),
            "metadata": hit.payload.get("metadata", {}),
        })

    logger.info(f"Evidence query: '{requirement_text[:40]}...' → {len(evidence)} results (top: {evidence[0]['score'] if evidence else 0})")
    return evidence


def retrieve_evidence_context(company_id: str, requirement_text: str, top_k: int = 5) -> str:
    """Format retrieved evidence as text context for LLM."""
    evidence = retrieve_evidence(company_id, requirement_text, top_k)
    if not evidence:
        return "(Không tìm thấy bằng chứng phù hợp trong hồ sơ năng lực)"

    parts = []
    for e in evidence:
        parts.append(f"[{e['evidence_type'].upper()} — {e['source_name']} — similarity:{e['score']}]\n{e['text']}")

    return "\n\n---\n\n".join(parts)
