"""
Test VNPT SmartBot API — Mô phỏng 1 node AI đánh giá.

Lấy kết quả phân tích AI từ DB (matching results) → gọi SmartBot
đánh giá lại 1 tiêu chí để so sánh chất lượng với Gemini.

Chạy: cd backend && uv run python scripts/test_smartbot.py
"""
import json
import os
import sys
import time
import requests
from pathlib import Path

# Load env từ api_mau
env_path = Path(__file__).resolve().parent.parent.parent / "api_mau" / "VNPT" / "VNPT" / ".env"
env_vars = {}
if env_path.exists():
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env_vars[k.strip()] = v.strip()

SMARTBOT_ACCESS_TOKEN = env_vars.get("SMARTBOT_ACCESS_TOKEN", "")
SMARTBOT_BOT_ID = env_vars.get("SMARTBOT_BOT_ID", "")
SMARTBOT_URL = "https://assistant-stream.vnpt.vn/v1/conversation"

if not SMARTBOT_ACCESS_TOKEN or not SMARTBOT_BOT_ID:
    print("❌ Thiếu SMARTBOT_ACCESS_TOKEN hoặc SMARTBOT_BOT_ID trong .env")
    sys.exit(1)


def call_smartbot(prompt: str, session_id: str = "bidfusion-test") -> str:
    """Gọi VNPT SmartBot API (non-streaming)."""
    headers = {
        "Authorization": f"Bearer {SMARTBOT_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "bot_id": SMARTBOT_BOT_ID,
        "sender_id": "bidfusion",
        "text": prompt,
        "input_channel": "livechat",
        "session_id": session_id,
        "metadata": {"button_variables": []},
    }

    print(f"\n📤 Gọi SmartBot... (prompt {len(prompt)} chars)")
    t0 = time.time()

    try:
        resp = requests.post(SMARTBOT_URL, json=payload, headers=headers, timeout=60)
        elapsed = round(time.time() - t0, 1)
        print(f"   Status: {resp.status_code} | {elapsed}s")

        if resp.status_code != 200:
            print(f"   ❌ Error: {resp.text[:300]}")
            return ""

        # SmartBot trả SSE (text/event-stream): "data:{json}\n\n"
        result = ""
        for line in resp.text.strip().split("\n"):
            line = line.strip()
            if line.startswith("data:"):
                try:
                    event = json.loads(line[5:])
                    cards = event.get("object", {}).get("sb", {}).get("card_data", [])
                    for card in cards:
                        text = card.get("text", "")
                        if text.startswith("KQ: "):
                            text = text[4:]
                        if text:
                            result += text + "\n"
                    # Token usage
                    usage = event.get("object", {}).get("sb", {}).get("genai_usage", {}).get("summary", {})
                    if usage:
                        print(f"   Tokens: in={usage.get('prompt_tokens')}, out={usage.get('completion_tokens')}, total={usage.get('total_tokens')}")
                        print(f"   Model: {event.get('object', {}).get('sb', {}).get('genai_usage', {}).get('steps', [{}])[0].get('model', '?')}")
                except json.JSONDecodeError:
                    pass
        result = result.strip()

        print(f"   ✅ Response: {len(result)} chars")
        return result

    except Exception as e:
        print(f"   ❌ Exception: {e}")
        return ""


def load_analysis_from_db() -> dict | None:
    """Lấy kết quả phân tích AI từ DB (tender đã analyzed)."""
    # Import backend config
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from app.config import settings

    from sqlalchemy import create_engine, text
    url = settings.DATABASE_URL_SYNC
    if "psycopg2" not in url:
        url = url.replace("postgresql://", "postgresql+psycopg2://")

    engine = create_engine(url)
    with engine.connect() as conn:
        row = conn.execute(text(
            "SELECT id, title, tender_code, estimated_value, procuring_entity, ai_analysis_result "
            "FROM tenders WHERE UPPER(status) = 'ANALYZED' AND ai_analysis_result IS NOT NULL "
            "ORDER BY updated_at DESC LIMIT 1"
        )).fetchone()

        if not row:
            print("❌ Không tìm thấy gói thầu đã phân tích trong DB")
            return None

        tender_id, title, code, value, entity, analysis_json = row
        analysis = json.loads(analysis_json) if isinstance(analysis_json, str) else analysis_json

        print(f"📦 Gói thầu: {title}")
        print(f"   Mã: {code} | Giá trị: {value:,} VND" if value else f"   Mã: {code}")
        print(f"   Chủ đầu tư: {entity}")

        matching = analysis.get("matching", {})
        summary = matching.get("summary", {})
        print(f"   Kết quả: Đạt={summary.get('passed')}/{summary.get('total')}, "
              f"Không đạt={summary.get('failed')}, Gaps={summary.get('gaps')}")

        return {
            "tender_id": str(tender_id),
            "title": title,
            "code": code,
            "value": value,
            "entity": entity,
            "analysis": analysis,
        }


def test_evaluate_requirement(data: dict):
    """Test: Gọi SmartBot đánh giá 1 tiêu chí từ kết quả phân tích."""
    matching_results = data["analysis"].get("matching", {}).get("matching_results", [])

    # Lấy 1 tiêu chí chưa đạt hoặc chưa đủ căn cứ
    target = None
    for mr in matching_results:
        c = mr.get("conclusion", "").lower()
        if "không" in c or "chưa" in c:
            target = mr
            break

    if not target:
        target = matching_results[0] if matching_results else None

    if not target:
        print("❌ Không có matching results để test")
        return

    print(f"\n{'='*60}")
    print(f"🔍 TEST: Đánh giá tiêu chí {target.get('requirement_id')}")
    print(f"   Tiêu chí: {target.get('raw_text', '')[:100]}")
    print(f"   Kết quả Gemini: {target.get('conclusion')}")
    print(f"   Lý do Gemini: {target.get('reasoning', '')[:100]}")
    print(f"{'='*60}")

    prompt = f"""Bạn là chuyên gia đấu thầu Việt Nam. Hãy đánh giá doanh nghiệp có đáp ứng tiêu chí HSMT sau không.

GÓI THẦU: {data['title']}
CHỦ ĐẦU TƯ: {data['entity']}
GIÁ TRỊ: {data['value']:,} VND

TIÊU CHÍ CẦN ĐÁNH GIÁ:
{target.get('raw_text', '')}

LOẠI: {target.get('type', 'bắt buộc')}

BẰNG CHỨNG DOANH NGHIỆP ĐÃ CÓ:
{chr(10).join(f"- {e}" for e in target.get('evidence_used', [])) or '(Chưa có bằng chứng cụ thể)'}

LÝ DO ĐÁNH GIÁ TRƯỚC ĐÓ (từ Gemini):
{target.get('reasoning', 'N/A')}

Hãy đưa ra đánh giá của bạn:
1. Kết luận: Đạt / Không đạt / Chưa đủ căn cứ
2. Lý do chi tiết
3. Gợi ý hành động nếu chưa đạt"""

    result = call_smartbot(prompt, session_id=f"bf-eval-{target.get('requirement_id', 'test')}")

    if result:
        print(f"\n📋 KẾT QUẢ SMARTBOT:")
        print(f"{'─'*60}")
        print(result[:1000])
        print(f"{'─'*60}")

        print(f"\n📊 SO SÁNH:")
        print(f"   Gemini:   {target.get('conclusion')} — {target.get('reasoning', '')[:80]}")
        print(f"   SmartBot: (xem kết quả trên)")


def test_win_probability(data: dict):
    """Test: Gọi SmartBot tính xác suất trúng thầu."""
    analysis = data["analysis"]
    matching = analysis.get("matching", {})
    summary = matching.get("summary", {})
    win_prob = analysis.get("win_probability", {})

    # Tóm tắt từng tiêu chí
    req_lines = []
    for mr in matching.get("matching_results", []):
        req_lines.append(f"- {mr.get('requirement_id')}: {mr.get('conclusion')} — {mr.get('raw_text', '')[:60]}")

    prompt = f"""Bạn là chuyên gia đấu thầu Việt Nam. Hãy đánh giá khả năng trúng thầu của doanh nghiệp.

GÓI THẦU: {data['title']}
CHỦ ĐẦU TƯ: {data['entity']}
GIÁ TRỊ: {data['value']:,} VND

TỔNG QUAN: Đạt={summary.get('passed',0)}/{summary.get('total',0)}, Không đạt={summary.get('failed',0)}, Chưa đủ căn cứ={summary.get('insufficient',0)}

CHI TIẾT TỪNG TIÊU CHÍ:
{chr(10).join(req_lines)}

Hãy đưa ra:
1. Xác suất trúng thầu (0-100%)
2. Độ tin cậy (cao/trung bình/thấp)
3. Điểm mạnh chính
4. Điểm yếu / rủi ro chính
5. Gợi ý chiến lược"""

    print(f"\n{'='*60}")
    print(f"🎯 TEST: Tính xác suất trúng thầu")
    print(f"   Gemini đánh giá: {win_prob.get('win_probability', 'N/A')} ({win_prob.get('confidence_level', 'N/A')})")
    print(f"{'='*60}")

    result = call_smartbot(prompt, session_id="bf-win-prob")

    if result:
        print(f"\n📋 KẾT QUẢ SMARTBOT:")
        print(f"{'─'*60}")
        print(result[:1500])
        print(f"{'─'*60}")

        print(f"\n📊 SO SÁNH:")
        print(f"   Gemini:   Win={win_prob.get('win_probability')} ({win_prob.get('confidence_level')})")
        print(f"   SmartBot: (xem kết quả trên)")


if __name__ == "__main__":
    print("="*60)
    print("🤖 TEST VNPT SmartBot — Mô phỏng node AI đánh giá")
    print("="*60)
    print(f"   Bot ID: {SMARTBOT_BOT_ID[:12]}...")
    print(f"   Token: {SMARTBOT_ACCESS_TOKEN[:20]}...")

    # 1. Load data từ DB
    data = load_analysis_from_db()
    if not data:
        sys.exit(1)

    # 2. Test evaluate 1 requirement
    test_evaluate_requirement(data)

    # 3. Test win probability
    test_win_probability(data)

    print(f"\n{'='*60}")
    print("✅ Test hoàn tất")
    print("="*60)
