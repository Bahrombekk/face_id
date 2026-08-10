"""
Employees API — hodimlarni boshqarish, JSON import, rasm tarixi.
"""
import json
import os
import time
import base64
from io import BytesIO
from typing import Optional

from fastapi import APIRouter, Header, HTTPException, Depends, Query
from PIL import Image as _Img
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from app.db.database import get_db
from app.core.face_engine import extract_embedding


def _save_photo_file(photo_b64: str, person_ext_id: str) -> str:
    """Save photo to disk, return URL path. Same logic as face.py helper."""
    data = photo_b64.split(",", 1)[1] if "," in photo_b64 else photo_b64
    try:
        img = _Img.open(BytesIO(base64.b64decode(data))).convert("RGB")
        img.thumbnail((512, 512), _Img.LANCZOS)
    except Exception:
        return photo_b64
    safe_pid = "".join(c if c.isalnum() or c in "-_." else "_" for c in str(person_ext_id))[:64]
    dir_path = f"/app/photos/{safe_pid}"
    os.makedirs(dir_path, exist_ok=True)
    filename = f"{int(time.time() * 1000)}.jpg"
    img.save(f"{dir_path}/{filename}", format="JPEG", quality=85, optimize=True)
    return f"/api/photos/{safe_pid}/{filename}"


def _load_photo_source(photo_b64_or_path: str) -> str:
    """If stored as a file path (/api/photos/...), read and return base64 data URI.
    Otherwise return as-is (already base64)."""
    if photo_b64_or_path and photo_b64_or_path.startswith("/api/photos/"):
        rel_path = photo_b64_or_path.replace("/api/photos/", "/photos/")
        file_path = os.path.realpath("/app" + rel_path)
        # Prevent path traversal
        if not file_path.startswith("/app/photos/"):
            return ""
        try:
            with open(file_path, "rb") as f:
                return "data:image/jpeg;base64," + base64.b64encode(f.read()).decode()
        except Exception:
            return ""
    return photo_b64_or_path

router = APIRouter(prefix="/employees", tags=["Employees"])

QUALITY_LOW = 0.65   # Below this → low quality warning


# ─── Helpers ─────────────────────────────────────────────────

async def _resolve_context(db: AsyncSession, api_key: Optional[str], authorization: Optional[str]) -> dict:
    """Resolve context: JWT admin sees all, proj-* key sees project only."""
    # Try Bearer JWT (admin path)
    if authorization and authorization.startswith("Bearer "):
        import jwt as pyjwt
        from app.config import settings
        try:
            payload = pyjwt.decode(authorization[7:], settings.JWT_SECRET, algorithms=["HS256"])
            return {"is_admin": True, "proj_id": None, "project_key": None}
        except Exception:
            pass

    # Project key path
    if not api_key:
        raise HTTPException(status_code=401, detail="API key yoki token talab qilinadi")

    proj = (await db.execute(
        text("SELECT id, key, is_active FROM projects WHERE key = :key"),
        {"key": api_key}
    )).fetchone()
    if not proj:
        raise HTTPException(status_code=401, detail="API key yaroqsiz")
    if not proj.is_active:
        raise HTTPException(status_code=403, detail="Loyiha faol emas")

    return {"is_admin": False, "proj_id": str(proj.id), "project_key": proj.key}


async def _resolve_person_scoped(db: AsyncSession, ctx: dict, external_id: str):
    """external_id → person.id, faqat u chaqiruvchi loyihaga bog'langan bo'lsa.
    Admin (proj_id=None) uchun doira qo'llanmaydi. Aks holda None → 404.
    Tenantlararo o'zgartirishning oldini oladi."""
    proj_id = ctx.get("proj_id")
    if ctx.get("is_admin") or proj_id is None:
        row = (await db.execute(
            text('SELECT id FROM persons WHERE external_id = :eid'),
            {"eid": external_id}
        )).fetchone()
        return row.id if row else None

    row = (await db.execute(
        text(_project_cte(proj_id) + '''
            SELECT p.id FROM persons p
            WHERE p.external_id = :eid
              AND p.id IN (SELECT person_id FROM project_person_ids)
        '''),
        {"eid": external_id, "proj_id": proj_id}
    )).fetchone()
    return row.id if row else None


async def _save_photo_and_embedding(db, person_uuid, photo_b64, quality, embedding,
                                     external_id: str = ""):
    """Mark old photos non-current, insert new photo + update embedding."""
    pid = str(person_uuid)
    photo_url = _save_photo_file(photo_b64, external_id or pid)
    # Old photos → not current
    await db.execute(
        text('UPDATE person_photos SET is_current = FALSE WHERE person_id = CAST(:pid AS uuid)'),
        {"pid": pid}
    )
    # New photo
    await db.execute(
        text('''
            INSERT INTO person_photos (person_id, photo_b64, is_current, quality)
            VALUES (CAST(:pid AS uuid), :photo, TRUE, :q)
        '''),
        {"pid": pid, "photo": photo_url, "q": quality}
    )
    # Replace embedding
    await db.execute(
        text('DELETE FROM face_embeddings WHERE person_id = CAST(:pid AS uuid)'),
        {"pid": pid}
    )
    emb_str = "[" + ",".join(map(str, embedding.tolist())) + "]"
    await db.execute(
        text('''
            INSERT INTO face_embeddings (person_id, embedding, quality)
            VALUES (CAST(:pid AS uuid), CAST(:emb AS vector), :q)
        '''),
        {"pid": pid, "emb": emb_str, "q": quality}
    )


# ─── Project-scope CTE helper ───────────────────────────────

def _project_cte(proj_id: str) -> str:
    """Return a CTE that resolves all person IDs belonging to a project."""
    return """
        WITH project_person_ids AS (
            SELECT person_id FROM project_persons WHERE project_id = CAST(:proj_id AS uuid)
            UNION
            SELECT dp.person_id FROM division_persons dp
            JOIN project_divisions pd ON pd.division_id = dp.division_id
            WHERE pd.project_id = CAST(:proj_id AS uuid)
        )
    """


# ─── JSON Import ──────────────────────────────────────────────

@router.post("/import")
async def import_employees(
    body: dict,
    x_api_key: Optional[str] = Header(None),
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    """
    JSON formatda hodimlarni ommaviy import qilish.
    body: { "employees": [ {"name", "employee_id", "department", "position", "photo"?} ] }
    """
    ctx = await _resolve_context(db, x_api_key, authorization)

    employees = body.get("employees", [])
    if not employees:
        raise HTTPException(400, "employees ro'yxati bo'sh")

    results = []
    for emp in employees:
        # Support: full_name, employee_id, id
        emp_id = str(emp.get("full_name") or emp.get("employee_id") or emp.get("id") or "").strip()
        if not emp_id:
            continue

        name = str(emp.get("name") or emp.get("full_name") or emp_id)
        metadata = {
            "name": name,
            "employee_id": emp_id,
            "department": emp.get("department", ""),
            "position": emp.get("position", ""),
            "phone": emp.get("phone", ""),
            "photo_quality": None,
        }

        # Upsert person
        await db.execute(
            text('''
                INSERT INTO persons (external_id, metadata)
                VALUES (:eid, CAST(:meta AS jsonb))
                ON CONFLICT (external_id) DO UPDATE SET
                    metadata = CAST(:meta2 AS jsonb),
                    updated_at = NOW()
            '''),
            {"eid": emp_id, "meta": json.dumps(metadata), "meta2": json.dumps(metadata)}
        )
        p_row = await db.execute(
            text('SELECT id FROM persons WHERE external_id = :eid'),
            {"eid": emp_id}
        )
        person_uuid = p_row.fetchone().id

        # Link person to project if context has proj_id
        if ctx["proj_id"]:
            await db.execute(
                text('''
                    INSERT INTO project_persons (project_id, person_id)
                    VALUES (CAST(:proj_id AS uuid), CAST(:pid AS uuid))
                    ON CONFLICT DO NOTHING
                '''),
                {"proj_id": ctx["proj_id"], "pid": str(person_uuid)}
            )

        # Process photo if provided
        quality = None
        metrics = None
        # photo can be base64 data URI or HTTP(S) URL
        photo_b64 = emp.get("photo") or emp.get("image") or emp.get("photo_url")
        error_msg = None

        if photo_b64:
            try:
                result = extract_embedding(photo_b64)
                if result:
                    embedding, quality, metrics = result
                    quality = round(float(quality), 4)
                    metadata["photo_quality"] = quality
                    metadata["quality_metrics"] = metrics
                    await db.execute(
                        text('UPDATE persons SET metadata = CAST(:meta AS jsonb) WHERE external_id = :eid'),
                        {"meta": json.dumps(metadata), "eid": emp_id}
                    )
                    await _save_photo_and_embedding(db, person_uuid, photo_b64, quality, embedding, external_id=emp_id)
                else:
                    error_msg = "Rasmda yuz aniqlanmadi"
            except Exception as e:
                error_msg = str(e)[:100]

        await db.commit()

        results.append({
            "employee_id": emp_id,
            "name": name,
            "photo_quality": quality,
            "quality_metrics": metrics,
            "low_quality": quality is not None and quality < QUALITY_LOW,
            "no_photo": photo_b64 is None,
            "error": error_msg,
            "status": "ok" if not error_msg else "warn",
        })

    good = sum(1 for r in results if r["status"] == "ok" and not r["low_quality"] and not r["no_photo"])
    low  = sum(1 for r in results if r["low_quality"] or r["no_photo"])
    return {
        "imported": len(results),
        "good_quality": good,
        "low_quality": low,
        "results": results,
    }


# ─── List ─────────────────────────────────────────────────────

@router.get("")
async def list_employees(
    x_api_key: Optional[str] = Header(None),
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
    search: Optional[str] = Query(None),
    low_quality: Optional[bool] = Query(None),
    no_photo: Optional[bool] = Query(None),
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    ctx = await _resolve_context(db, x_api_key, authorization)
    proj_id = ctx.get("proj_id")

    # ── Project filter condition ────────────────────────────────
    # Project key bilan chaqirilganda faqat shu loyihaga tegishli hodimlar
    proj_filter = ""
    proj_params: dict = {}
    if not ctx["is_admin"] and proj_id:
        proj_filter = '''AND (
            p.id IN (SELECT person_id FROM project_persons WHERE project_id = CAST(:proj_id AS uuid))
            OR p.id IN (
                SELECT dp.person_id FROM division_persons dp
                WHERE dp.division_id IN (
                    SELECT division_id FROM project_divisions
                    WHERE project_id = CAST(:proj_id AS uuid)
                )
            )
        )'''
        proj_params["proj_id"] = proj_id

    # ── Global tab badge counts ─────────────────────────────────
    gc = (await db.execute(
        text(f'''
            SELECT
                COUNT(*) AS all_total,
                COUNT(*) FILTER (WHERE pp.best_q IS NOT NULL AND pp.best_q < :qlow) AS low_total,
                COUNT(*) FILTER (WHERE pp.best_q IS NULL) AS no_photo_total
            FROM persons p
            LEFT JOIN (
                SELECT person_id, MAX(quality) AS best_q
                FROM person_photos
                GROUP BY person_id
            ) pp ON pp.person_id = p.id
            WHERE TRUE {proj_filter}
        '''),
        {"qlow": QUALITY_LOW, **proj_params},
    )).fetchone()

    # ── Oddiy filtrlari ─────────────────────────────────────────
    conditions = []
    params: dict = {"limit": limit, "offset": offset, **proj_params}
    if search:
        conditions.append("(p.metadata->>'name' ILIKE :s OR p.external_id ILIKE :s OR p.metadata->>'department' ILIKE :s)")
        params["s"] = f"%{search}%"
    if low_quality is True:
        conditions.append("pp.quality IS NOT NULL AND pp.quality < :qlow")
        params["qlow"] = QUALITY_LOW
    if no_photo is True:
        conditions.append("pp.quality IS NULL")

    where = "WHERE TRUE " + proj_filter
    if conditions:
        where += " AND " + " AND ".join(conditions)

    rows = (await db.execute(
        text(f'''
            SELECT p.id, p.external_id, p.metadata,
                   p.created_at, p.updated_at,
                   pp.quality AS photo_quality, pp.last_updated AS photo_updated_at
            FROM persons p
            LEFT JOIN (
                SELECT person_id,
                       MAX(quality)    AS quality,
                       MAX(created_at) AS last_updated
                FROM person_photos
                GROUP BY person_id
            ) pp ON pp.person_id = p.id
            {where}
            ORDER BY p.created_at DESC
            LIMIT :limit OFFSET :offset
        '''),
        params,
    )).fetchall()

    count_params = {**{k: v for k, v in params.items() if k not in ("limit", "offset")}, "qlow": QUALITY_LOW}
    counts = (await db.execute(
        text(f'''
            SELECT COUNT(*) AS total
            FROM persons p
            LEFT JOIN (
                SELECT person_id, MAX(quality) AS quality
                FROM person_photos GROUP BY person_id
            ) pp ON pp.person_id = p.id
            {where}
        '''),
        count_params,
    )).fetchone()

    items = []
    for r in rows:
        meta = r.metadata if isinstance(r.metadata, dict) else {}
        q = r.photo_quality
        items.append({
            "id": str(r.id),
            "employee_id": r.external_id,
            "name":        meta.get("name", r.external_id),
            "department":  meta.get("department", ""),
            "position":    meta.get("position", ""),
            "phone":       meta.get("phone", ""),
            "photo_quality":    q,
            "low_quality":      q is not None and q < QUALITY_LOW,
            "no_photo":         q is None,
            "created_at":       r.created_at.isoformat(),
            "updated_at":       r.updated_at.isoformat() if r.updated_at else None,
            "photo_updated_at": r.photo_updated_at.isoformat() if r.photo_updated_at else None,
        })

    return {
        "total":          counts.total,
        "all_total":      gc.all_total,
        "low_total":      gc.low_total,
        "no_photo_total": gc.no_photo_total,
        "items":          items,
    }


# ─── Detail (photos history) ──────────────────────────────────

@router.get("/{employee_id}")
async def get_employee(
    employee_id: str,
    x_api_key: Optional[str] = Header(None),
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _resolve_context(db, x_api_key, authorization)
    proj_id = ctx.get("proj_id")

    person = (await db.execute(
        text('SELECT id, external_id, metadata, created_at, updated_at FROM persons WHERE external_id = :eid'),
        {"eid": employee_id}
    )).fetchone()

    if not person:
        raise HTTPException(404, "Hodim topilmadi")

    # Project key: hodim shu loyihaga tegishligini tekshir
    if not ctx["is_admin"] and proj_id:
        linked = (await db.execute(
            text('''
                SELECT 1 FROM project_persons
                WHERE person_id = CAST(:pid AS uuid) AND project_id = CAST(:proj_id AS uuid)
                UNION ALL
                SELECT 1 FROM division_persons dp
                WHERE dp.person_id = CAST(:pid AS uuid)
                  AND dp.division_id IN (
                      SELECT division_id FROM project_divisions
                      WHERE project_id = CAST(:proj_id AS uuid)
                  )
                LIMIT 1
            '''),
            {"pid": str(person.id), "proj_id": proj_id}
        )).fetchone()
        if not linked:
            raise HTTPException(404, "Hodim topilmadi")

    photos = (await db.execute(
        text('''
            SELECT id, photo_b64, is_current, quality, created_at
            FROM person_photos
            WHERE person_id = CAST(:pid AS uuid)
            ORDER BY created_at DESC
        '''),
        {"pid": str(person.id)}
    )).fetchall()

    meta = person.metadata if isinstance(person.metadata, dict) else {}
    return {
        "id":          str(person.id),
        "employee_id": person.external_id,
        "name":        meta.get("name", person.external_id),
        "department":  meta.get("department", ""),
        "position":    meta.get("position", ""),
        "phone":       meta.get("phone", ""),
        "created_at":  person.created_at.isoformat(),
        "updated_at":  person.updated_at.isoformat() if person.updated_at else None,
        "photos": [
            {
                "id":         str(p.id),
                "photo_b64":  p.photo_b64,
                "is_current": p.is_current,
                "quality":    p.quality,
                "created_at": p.created_at.isoformat(),
            }
            for p in photos
        ],
    }


# ─── Update photo ─────────────────────────────────────────────

@router.put("/{employee_id}/photo")
async def update_photo(
    employee_id: str,
    body: dict,
    x_api_key: Optional[str] = Header(None),
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _resolve_context(db, x_api_key, authorization)

    photo_b64 = body.get("photo")
    if not photo_b64:
        raise HTTPException(400, "photo maydoni kerak")

    per_id = await _resolve_person_scoped(db, ctx, employee_id)
    if per_id is None:
        raise HTTPException(404, "Hodim topilmadi")
    person = (await db.execute(
        text('SELECT id, metadata FROM persons WHERE id = :pid'),
        {"pid": per_id}
    )).fetchone()

    result = extract_embedding(photo_b64)
    if not result:
        raise HTTPException(400, "Rasmda yuz aniqlanmadi")

    embedding, quality, metrics = result
    quality = round(float(quality), 4)

    meta = person.metadata if isinstance(person.metadata, dict) else {}
    meta["photo_quality"] = quality
    meta["quality_metrics"] = metrics
    await db.execute(
        text('UPDATE persons SET metadata = CAST(:meta AS jsonb), updated_at = NOW() WHERE external_id = :eid'),
        {"meta": json.dumps(meta), "eid": employee_id}
    )
    await _save_photo_and_embedding(db, person.id, photo_b64, quality, embedding, external_id=employee_id)
    await db.commit()

    return {
        "employee_id": employee_id,
        "photo_quality": quality,
        "quality_metrics": metrics,
        "low_quality": quality < QUALITY_LOW,
        "message": "Rasm muvaffaqiyatli yangilandi",
    }


# ─── Reindex quality ──────────────────────────────────────────

@router.post("/reindex-quality")
async def reindex_quality(
    x_api_key: Optional[str] = Header(None),
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    """Barcha hodimlarning joriy rasmini yangi metrikalar bilan qayta baholaydi."""
    ctx = await _resolve_context(db, x_api_key, authorization)

    rows = await db.execute(
        text('''
            SELECT p.id, p.external_id, p.metadata,
                   pp.id AS photo_id, pp.photo_b64
            FROM persons p
            JOIN person_photos pp
                   ON pp.person_id = p.id AND pp.is_current = TRUE
        ''')
    )
    persons = rows.fetchall()

    updated = 0
    failed = 0
    results = []

    for row in persons:
        try:
            photo_source = _load_photo_source(row.photo_b64)
            if not photo_source:
                failed += 1
                results.append({"employee_id": row.external_id, "status": "no_photo"})
                continue
            result = extract_embedding(photo_source)
            if not result:
                failed += 1
                results.append({"employee_id": row.external_id, "status": "no_face"})
                continue

            embedding, quality, metrics = result
            quality = round(float(quality), 4)

            # Update photo quality
            await db.execute(
                text('UPDATE person_photos SET quality = :q WHERE id = CAST(:pid AS uuid)'),
                {"q": quality, "pid": str(row.photo_id)}
            )

            # Update embedding
            await db.execute(
                text('DELETE FROM face_embeddings WHERE person_id = CAST(:pid AS uuid)'),
                {"pid": str(row.id)}
            )
            emb_str = "[" + ",".join(map(str, embedding.tolist())) + "]"
            await db.execute(
                text('''
                    INSERT INTO face_embeddings (person_id, embedding, quality)
                    VALUES (CAST(:pid AS uuid), CAST(:emb AS vector), :q)
                '''),
                {"pid": str(row.id), "emb": emb_str, "q": quality}
            )

            # Update metadata
            meta = row.metadata if isinstance(row.metadata, dict) else {}
            meta["photo_quality"] = quality
            meta["quality_metrics"] = metrics
            await db.execute(
                text('UPDATE persons SET metadata = CAST(:meta AS jsonb) WHERE id = CAST(:pid AS uuid)'),
                {"meta": json.dumps(meta), "pid": str(row.id)}
            )

            await db.commit()
            updated += 1
            results.append({
                "employee_id": row.external_id,
                "status": "ok",
                "quality": quality,
                "metrics": metrics,
            })
        except Exception as e:
            await db.rollback()
            failed += 1
            results.append({"employee_id": row.external_id, "status": "error", "error": str(e)[:100]})

    return {
        "total": len(persons),
        "updated": updated,
        "failed": failed,
        "results": results,
    }


# ─── Delete ALL employees ─────────────────────────────────────

@router.delete("")
async def delete_all_employees(
    x_api_key: Optional[str] = Header(None),
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _resolve_context(db, x_api_key, authorization)

    if not ctx["is_admin"] and ctx["proj_id"]:
        # Project key: shu loyihadagi personlarni faqat UZIB tashlaymiz
        # (boshqa loyihalarda qolishi mumkin), keyin yetim qolganlarni o'chiramiz.
        cte = _project_cte(ctx["proj_id"])
        linked_ids = [r.person_id for r in (await db.execute(
            text(f'{cte} SELECT person_id FROM project_person_ids'),
            {"proj_id": ctx["proj_id"]}
        )).fetchall()]
        await db.execute(
            text('DELETE FROM project_persons WHERE project_id = CAST(:proj_id AS uuid)'),
            {"proj_id": ctx["proj_id"]}
        )
        await db.execute(
            text('''DELETE FROM division_persons
                      WHERE division_id IN (
                          SELECT division_id FROM project_divisions
                          WHERE project_id = CAST(:proj_id AS uuid)
                      )'''),
            {"proj_id": ctx["proj_id"]}
        )
        count = 0
        for pid in linked_ids:
            direct = (await db.execute(
                text('SELECT COUNT(*) FROM project_persons WHERE person_id = :pid'),
                {"pid": pid}
            )).scalar() or 0
            div = (await db.execute(
                text('''SELECT COUNT(*) FROM division_persons dp
                          JOIN project_divisions pd ON pd.division_id = dp.division_id
                          WHERE dp.person_id = :pid'''),
                {"pid": pid}
            )).scalar() or 0
            if direct == 0 and div == 0:
                await db.execute(text('DELETE FROM persons WHERE id = :pid'), {"pid": pid})
            count += 1
    else:
        # Admin: delete all
        result = await db.execute(text('DELETE FROM persons RETURNING id'))
        count = len(result.fetchall())

    await db.commit()
    return {"deleted": count, "message": f"{count} ta hodim o'chirildi"}


# ─── Delete employee ──────────────────────────────────────────

@router.delete("/{employee_id}")
async def delete_employee(
    employee_id: str,
    x_api_key: Optional[str] = Header(None),
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
):
    ctx = await _resolve_context(db, x_api_key, authorization)
    proj_id = ctx.get("proj_id")

    # Project key: faqat shu loyihaga tegishli hodimni o'chirishga ruxsat
    if not ctx["is_admin"] and proj_id:
        person = (await db.execute(
            text('SELECT id FROM persons WHERE external_id = :eid'),
            {"eid": employee_id}
        )).fetchone()
        if not person:
            raise HTTPException(404, "Hodim topilmadi")
        linked = (await db.execute(
            text('''
                SELECT 1 FROM project_persons
                WHERE person_id = CAST(:pid AS uuid) AND project_id = CAST(:proj_id AS uuid)
                UNION ALL
                SELECT 1 FROM division_persons dp
                WHERE dp.person_id = CAST(:pid AS uuid)
                  AND dp.division_id IN (
                      SELECT division_id FROM project_divisions
                      WHERE project_id = CAST(:proj_id AS uuid)
                  )
                LIMIT 1
            '''),
            {"pid": str(person.id), "proj_id": proj_id}
        )).fetchone()
        if not linked:
            raise HTTPException(404, "Hodim topilmadi")
        # Faqat shu loyihadan olib tashlaymiz (boshqa loyihalarda qolishi mumkin)
        pid = str(person.id)
        await db.execute(
            text('''DELETE FROM project_persons
                      WHERE person_id = CAST(:pid AS uuid) AND project_id = CAST(:proj_id AS uuid)'''),
            {"pid": pid, "proj_id": proj_id}
        )
        await db.execute(
            text('''DELETE FROM division_persons
                      WHERE person_id = CAST(:pid AS uuid)
                        AND division_id IN (
                            SELECT division_id FROM project_divisions
                            WHERE project_id = CAST(:proj_id AS uuid)
                        )'''),
            {"pid": pid, "proj_id": proj_id}
        )
        # Hech qaysi loyihada qolmasa — bazadan butunlay o'chiramiz
        direct = (await db.execute(
            text('SELECT COUNT(*) FROM project_persons WHERE person_id = CAST(:pid AS uuid)'),
            {"pid": pid}
        )).scalar() or 0
        div = (await db.execute(
            text('''SELECT COUNT(*) FROM division_persons dp
                      JOIN project_divisions pd ON pd.division_id = dp.division_id
                      WHERE dp.person_id = CAST(:pid AS uuid)'''),
            {"pid": pid}
        )).scalar() or 0
        if direct == 0 and div == 0:
            await db.execute(text('DELETE FROM persons WHERE id = CAST(:pid AS uuid)'), {"pid": pid})
        await db.commit()
        return {"message": "Hodim o'chirildi"}

    # Admin: delete from everywhere
    r = (await db.execute(
        text('DELETE FROM persons WHERE external_id = :eid RETURNING id'),
        {"eid": employee_id}
    )).fetchone()

    if not r:
        raise HTTPException(404, "Hodim topilmadi")

    await db.commit()
    return {"message": "Hodim o'chirildi"}
