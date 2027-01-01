r"""
Idempotent loader for the synthetic HSNL dataset under backend/data/hsnl_synthetic/.

Usage:
    cd E:\BidFusion-AI\backend
    uv run python scripts/seed_synthetic_hsnl.py            # dry-run (default, no DB writes)
    uv run python scripts/seed_synthetic_hsnl.py --apply    # write/upsert into Postgres
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DATA_DIR = ROOT / "data" / "hsnl_synthetic"
COMPANY_FILES = [
    "company_it_vnpt.json",
    "company_construction_minhphat.json",
    "company_consulting_alpha.json",
    "company_nonconsulting_vietservice.json",
    "company_mixed_truongan.json",
]
REQUIRED_TOP_KEYS = ("profile_key", "target_domains", "company", "financials", "contracts", "personnel", "certifications", "equipment", "partners")


def _parse_date(val: str | None) -> date | None:
    if not val:
        return None
    return date.fromisoformat(val)


def load_and_validate() -> list[dict]:
    schema_path = DATA_DIR / "core_schema.json"
    gt_path = DATA_DIR / "expected_matches_ke_ltt.json"
    assert schema_path.exists(), f"Missing {schema_path}"
    assert gt_path.exists(), f"Missing {gt_path}"

    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    gt = json.loads(gt_path.read_text(encoding="utf-8"))

    profiles = []
    profile_keys = set()
    tax_codes = set()
    for fname in COMPANY_FILES:
        p = DATA_DIR / fname
        assert p.exists(), f"Missing {p}"
        data = json.loads(p.read_text(encoding="utf-8"))
        for k in REQUIRED_TOP_KEYS:
            assert k in data, f"{fname} missing key '{k}'"
        pk = data["profile_key"]
        tc = data["company"]["tax_code"]
        assert pk not in profile_keys, f"Duplicate profile_key: {pk}"
        assert tc not in tax_codes, f"Duplicate tax_code: {tc}"
        profile_keys.add(pk)
        tax_codes.add(tc)
        # Validate financial rows have numeric credit_line
        for frow in data["financials"]:
            assert frow.get("credit_line") is not None, f"{fname} year {frow['year']} missing credit_line"
        profiles.append(data)

    # Validate ground truth labels (covers profiles explicitly listed in the Kè LTT GT file)
    valid_labels = {"PASS", "FAIL", "INSUFFICIENT"}
    gt_pairs = 0
    for row in gt["ground_truth"]:
        for pk, exp_val in row["expected"].items():
            assert pk in profile_keys, f"GT {row['req_code']} references unknown profile {pk}"
            st = exp_val["status"]
            assert st in valid_labels, f"GT {row['req_code']}.{pk} invalid status '{st}'"
            gt_pairs += 1

    print(f"[schema] tiers={list(schema['tiers'].keys())}")
    print(f"[ground_truth] tender={gt['bid_number']}, criteria={len(gt['ground_truth'])}, pairs={gt_pairs}")
    for data in profiles:
        c = data["company"]
        print(
            f"[profile] {data['profile_key']:22s} | mst={c['tax_code']} | "
            f"size={c['settings']['enterprise_size']:6s} | "
            f"fin={len(data['financials'])} hd={len(data['contracts'])} "
            f"ns={len(data['personnel'])} cc={len(data['certifications'])} "
            f"tb={len(data['equipment'])} dt={len(data['partners'])}"
        )
    return profiles


async def apply_to_db(profiles: list[dict], index_qdrant: bool = True) -> None:
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from app.config import settings
    from app.core.security import hash_password
    from app.models.capability import Certification, Contract, Equipment, Financial, Partner, Personnel
    from app.models.company import Company
    from app.models.user import User, UserRole, UserStatus

    TEST_ACCOUNTS = {
        "construction_minhphat": {
            "email": "xaylap@bidfusion.ai",
            "username": "xaylap_demo",
            "full_name": "Admin Xây lắp — Minh Phát JSC",
            "password": "demo123456",
        },
        "consulting_alpha": {
            "email": "tuvan@bidfusion.ai",
            "username": "tuvan_demo",
            "full_name": "Admin Tư vấn — Alpha Consulting",
            "password": "demo123456",
        },
        "nonconsulting_vietservice": {
            "email": "phituvan@bidfusion.ai",
            "username": "phituvan_demo",
            "full_name": "Admin Phi tư vấn — VietService Cloud",
            "password": "demo123456",
        },
        "mixed_truongan": {
            "email": "honhop@bidfusion.ai",
            "username": "honhop_demo",
            "full_name": "Admin Hỗn hợp — Trường An EPC",
            "password": "demo123456",
        },
    }

    engine = create_async_engine(settings.DATABASE_URL)
    SessionLocal = async_sessionmaker(engine, expire_on_commit=False)
    company_ids: dict[str, uuid.UUID] = {}

    async with SessionLocal() as db:
        for data in profiles:
            pk = data["profile_key"]
            cinfo = data["company"]
            existing = (await db.execute(select(Company).where(Company.tax_code == cinfo["tax_code"]))).scalar_one_or_none()
            if existing:
                # Non-destructive merge for existing company (e.g. VNPT Technology)
                merged_settings = {**(existing.settings or {}), **(cinfo.get("settings") or {})}
                existing.settings = merged_settings
                comp = existing
                print(f"[db] UPDATED settings on existing company: {comp.short_name or comp.name} ({comp.id})")
                # Only fill missing credit_line on matching years
                for frow in data["financials"]:
                    f_ex = (await db.execute(
                        select(Financial).where(Financial.company_id == comp.id, Financial.year == frow["year"])
                    )).scalar_one_or_none()
                    if f_ex and f_ex.credit_line is None:
                        f_ex.credit_line = frow["credit_line"]
                        print(f"  [fin] filled credit_line for year {frow['year']}")
                company_ids[pk] = comp.id
            else:
                comp = Company(
                    id=uuid.uuid4(),
                    name=cinfo["name"],
                    short_name=cinfo.get("short_name"),
                    tax_code=cinfo["tax_code"],
                    address=cinfo.get("address"),
                    representative=cinfo.get("representative"),
                    representative_title=cinfo.get("representative_title"),
                    established_date=_parse_date(cinfo.get("established_date")),
                    charter_capital=cinfo.get("charter_capital"),
                    industry=cinfo.get("industry"),
                    settings=cinfo.get("settings") or {},
                )
                db.add(comp)
                await db.flush()

                for frow in data["financials"]:
                    db.add(Financial(company_id=comp.id, **frow))
                for crow in data["contracts"]:
                    db.add(Contract(
                        company_id=comp.id,
                        contract_number=crow.get("contract_number"),
                        contract_name=crow["contract_name"],
                        client_name=crow.get("client_name"),
                        contract_value=crow.get("contract_value"),
                        signed_date=_parse_date(crow.get("signed_date")),
                        start_date=_parse_date(crow.get("start_date")),
                        end_date=_parse_date(crow.get("end_date")),
                        completion_date=_parse_date(crow.get("completion_date")),
                        status=crow.get("status", "completed"),
                        scope=crow.get("scope"),
                        acceptance_note=crow.get("acceptance_note"),
                        relevant_keywords=crow.get("relevant_keywords"),
                    ))
                for prow in data["personnel"]:
                    db.add(Personnel(
                        company_id=comp.id,
                        full_name=prow["full_name"],
                        position=prow.get("position"),
                        education=prow.get("education"),
                        qualification=prow.get("qualification"),
                        years_experience=prow.get("years_experience"),
                        description=prow.get("description"),
                        certifications=prow.get("certifications"),
                        cert_expiry=prow.get("cert_expiry"),
                        projects_participated=prow.get("projects_participated"),
                        availability=prow.get("availability", "available"),
                    ))
                for cert in data["certifications"]:
                    db.add(Certification(
                        company_id=comp.id,
                        cert_name=cert["cert_name"],
                        issuer=cert.get("issuer"),
                        issue_date=_parse_date(cert.get("issue_date")),
                        expiry_date=_parse_date(cert.get("expiry_date")),
                        scope=cert.get("scope"),
                        status=cert.get("status", "valid"),
                    ))
                for eq in data["equipment"]:
                    db.add(Equipment(company_id=comp.id, **eq))
                for pt in data["partners"]:
                    db.add(Partner(company_id=comp.id, **pt))
                company_ids[pk] = comp.id
                print(f"[db] INSERTED synthetic company: {comp.short_name} ({comp.id})")

            # Ensure test account for new synthetic companies
            acct = TEST_ACCOUNTS.get(pk)
            if acct:
                u_ex = (await db.execute(select(User).where(User.email == acct["email"]))).scalar_one_or_none()
                if u_ex:
                    u_ex.company_id = comp.id
                    u_ex.status = UserStatus.ACTIVE
                    u_ex.role = UserRole.ADMIN
                    print(f"  [user] UPDATED account {acct['email']} -> {comp.short_name}")
                else:
                    db.add(User(
                        id=uuid.uuid4(),
                        email=acct["email"],
                        username=acct["username"],
                        hashed_password=hash_password(acct["password"]),
                        full_name=acct["full_name"],
                        role=UserRole.ADMIN,
                        status=UserStatus.ACTIVE,
                        company_id=comp.id,
                    ))
                    print(f"  [user] CREATED account {acct['email']} -> {comp.short_name}")

        await db.commit()

        # Index all 3 companies into Qdrant from live Postgres rows
        if index_qdrant:
            from app.agents.shared.capability_indexer import index_capabilities
            for pk, cid in company_ids.items():
                comp = (await db.execute(select(Company).where(Company.id == cid))).scalar_one()
                payload = {
                    "company": {
                        "id": str(comp.id),
                        "name": comp.name,
                        "tax_code": comp.tax_code,
                        "charter_capital": comp.charter_capital,
                        "industry": comp.industry,
                        "parent_company": comp.parent_company,
                        "settings": comp.settings,
                    },
                    "contracts": [
                        {c.name: getattr(r, c.name) for c in Contract.__table__.columns}
                        for r in (await db.execute(select(Contract).where(Contract.company_id == cid))).scalars().all()
                    ],
                    "personnel": [
                        {c.name: getattr(r, c.name) for c in Personnel.__table__.columns}
                        for r in (await db.execute(select(Personnel).where(Personnel.company_id == cid))).scalars().all()
                    ],
                    "financials": [
                        {c.name: getattr(r, c.name) for c in Financial.__table__.columns}
                        for r in (await db.execute(select(Financial).where(Financial.company_id == cid))).scalars().all()
                    ],
                    "certifications": [
                        {c.name: getattr(r, c.name) for c in Certification.__table__.columns}
                        for r in (await db.execute(select(Certification).where(Certification.company_id == cid))).scalars().all()
                    ],
                    "equipment": [
                        {c.name: getattr(r, c.name) for c in Equipment.__table__.columns}
                        for r in (await db.execute(select(Equipment).where(Equipment.company_id == cid))).scalars().all()
                    ],
                    "partners": [
                        {c.name: getattr(r, c.name) for c in Partner.__table__.columns}
                        for r in (await db.execute(select(Partner).where(Partner.company_id == cid))).scalars().all()
                    ],
                }
                col = index_capabilities(str(cid), payload)
                print(f"[qdrant] INDEXED {pk} -> {col}")

    await engine.dispose()
    print("[db] COMMIT OK")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed synthetic HSNL profiles (dry-run by default)")
    parser.add_argument("--apply", action="store_true", help="Actually write/upsert records into Postgres")
    args = parser.parse_args()

    profiles = load_and_validate()
    if args.apply:
        asyncio.run(apply_to_db(profiles))
    else:
        print("\nDRY-RUN OK — no database changes made. Pass --apply to write to Postgres.")


if __name__ == "__main__":
    main()
