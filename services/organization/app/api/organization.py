"""
Organization service — simplified for single-org architecture.
No multi-org, no dynamic schemas, no data duplication.
All tables live in public schema.
"""
import json
import secrets
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from app.db.database import get_db
from app.models.organization import Settings
from app.schemas.organization import (
    SettingsUpdate, SettingsOut,
    DivisionCreate, DivisionMembersAdd,
    ProjectCreate, ProjectMembersAdd,
)
from app.core.security import get_current_user

router = APIRouter(tags=["Organization"])


# ══════════════════════════════════════════════════════════════
#  Settings (singleton)
# ══════════════════════════════════════════════════════════════

@router.get("/settings", response_model=SettingsOut)
async def get_settings(db: AsyncSession = Depends(get_db),
                       user: dict = Depends(get_current_user)):
    result = await db.execute(select(Settings).where(Settings.id == 1))
    row = result.scalar_one_or_none()
    if not row:
        # raise HTTPException(status_code=404, detail="Sozlamalar topilmadi")
        row = Settings(id=1)
        db.add(row)
        await db.commit()
        await db.refresh(row)

    return row


@router.put("/settings", response_model=SettingsOut)
async def update_settings(body: SettingsUpdate, db: AsyncSession = Depends(get_db),
                          user: dict = Depends(get_current_user)):
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Faqat admin sozlamalarni o'zgartira oladi")
    result = await db.execute(select(Settings).where(Settings.id == 1))
    row = result.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Sozlamalar topilmadi")

    if body.name is not None:
        row.name = body.name

    # Update settings JSONB
    current = dict(row.settings or {})
    for field in ("mode", "anti_spoofing", "threshold", "recognition_model",
                  "detection_model", "embedding_dim", "webhook_url", "webhook_secret",
                  "allowed_ips", "adaptive_learning", "adaptive_weight", "spoof_threshold",
                  "spoof_engine", "motion_challenge", "liveness_identify"):
        val = getattr(body, field, None)
        if val is not None:
            current[field] = val
    row.settings = current

    await db.commit()
    await db.refresh(row)
    return row


# ══════════════════════════════════════════════════════════════
#  Divisions (Bo'limlar)
# ══════════════════════════════════════════════════════════════

@router.post("/divisions", status_code=201)
async def create_division(body: DivisionCreate, db: AsyncSession = Depends(get_db),
                          user: dict = Depends(get_current_user)):
    exists = await db.execute(
        text("SELECT 1 FROM divisions WHERE slug = :s"), {"s": body.slug}
    )
    if exists.fetchone():
        raise HTTPException(status_code=409, detail="Bu slug band")
    result = await db.execute(
        text("INSERT INTO divisions (name, slug) VALUES (:n, :s) RETURNING id, name, slug, created_at"),
        {"n": body.name, "s": body.slug}
    )
    row = result.fetchone()
    await db.commit()
    return {"id": row.id, "name": row.name, "slug": row.slug, "created_at": row.created_at, "member_count": 0}


@router.get("/divisions")
async def list_divisions(db: AsyncSession = Depends(get_db),
                         user: dict = Depends(get_current_user)):
    rows = await db.execute(text("""
        SELECT d.id, d.name, d.slug, d.created_at,
               COUNT(dp.person_id) AS member_count
        FROM divisions d
        LEFT JOIN division_persons dp ON dp.division_id = d.id
        GROUP BY d.id ORDER BY d.created_at DESC
    """))
    return [
        {"id": r.id, "name": r.name, "slug": r.slug,
         "created_at": r.created_at, "member_count": r.member_count}
        for r in rows.fetchall()
    ]


@router.post("/divisions/{div_slug}/members")
async def add_division_members(div_slug: str, body: DivisionMembersAdd, db: AsyncSession = Depends(get_db),
                               user: dict = Depends(get_current_user)):
    div_row = await db.execute(
        text("SELECT id FROM divisions WHERE slug = :s"), {"s": div_slug}
    )
    div = div_row.fetchone()
    if not div:
        raise HTTPException(status_code=404, detail="Bo'lim topilmadi")

    added, not_found = 0, []
    for pid in body.person_ids:
        person_row = await db.execute(
            text("SELECT id FROM persons WHERE external_id = :p"), {"p": pid}
        )
        person = person_row.fetchone()
        if not person:
            not_found.append(pid)
            continue
        await db.execute(
            text("""INSERT INTO division_persons (division_id, person_id)
                    VALUES (:did, :pid) ON CONFLICT DO NOTHING"""),
            {"did": div.id, "pid": person.id}
        )
        added += 1

    await db.commit()
    return {"added": added, "not_found": not_found}


@router.get("/divisions/{div_slug}/members")
async def list_division_members(div_slug: str, db: AsyncSession = Depends(get_db),
                                user: dict = Depends(get_current_user)):
    rows = await db.execute(
        text("""
            SELECT p.external_id, p.metadata, p.created_at
            FROM division_persons dp
            JOIN persons p ON p.id = dp.person_id
            JOIN divisions d ON d.id = dp.division_id
            WHERE d.slug = :s
            ORDER BY dp.added_at DESC
        """),
        {"s": div_slug}
    )
    return [{"person_id": r.external_id, "metadata": r.metadata, "created_at": r.created_at}
            for r in rows.fetchall()]


@router.delete("/divisions/{div_slug}/members/{person_id}", status_code=204)
async def remove_division_member(div_slug: str, person_id: str, db: AsyncSession = Depends(get_db),
                                 user: dict = Depends(get_current_user)):
    await db.execute(
        text("""
            DELETE FROM division_persons dp
            USING divisions d, persons p
            WHERE dp.division_id = d.id AND dp.person_id = p.id
              AND d.slug = :ds AND p.external_id = :pid
        """),
        {"ds": div_slug, "pid": person_id}
    )
    await db.commit()


@router.delete("/divisions/{div_slug}", status_code=204)
async def delete_division(div_slug: str, db: AsyncSession = Depends(get_db),
                          user: dict = Depends(get_current_user)):
    await db.execute(text("DELETE FROM divisions WHERE slug = :s"), {"s": div_slug})
    await db.commit()


# ══════════════════════════════════════════════════════════════
#  Projects (Loyihalar)
# ══════════════════════════════════════════════════════════════

def _proj_key() -> str:
    return "proj-" + secrets.token_hex(16)


@router.post("/projects", status_code=201)
async def create_project(body: ProjectCreate, db: AsyncSession = Depends(get_db),
                         user: dict = Depends(get_current_user)):
    key = _proj_key()
    while True:
        ck = await db.execute(text("SELECT 1 FROM projects WHERE key = :k"), {"k": key})
        if not ck.fetchone():
            break
        key = _proj_key()

    default_settings = {
        "enabled_apis": ["enroll", "verify", "identify", "compare_faces", "analyze",
                         "employees_read", "employees_write", "logs_read"],
        "threshold": 0.45,
        "anti_spoofing": False,
    }
    result = await db.execute(
        text("""INSERT INTO projects (name, key, description, settings)
                VALUES (:n, :k, :d, CAST(:s AS jsonb))
                RETURNING id, name, key, description, settings, created_at"""),
        {"n": body.name, "k": key, "d": body.description, "s": json.dumps(default_settings)}
    )
    row = result.fetchone()
    await db.commit()
    return {"id": row.id, "name": row.name, "key": row.key, "description": row.description,
            "settings": row.settings, "created_at": row.created_at, "member_count": 0, "division_count": 0}


@router.get("/projects")
async def list_projects(db: AsyncSession = Depends(get_db),
                        user: dict = Depends(get_current_user)):
    rows = await db.execute(text("""
        SELECT p.id, p.name, p.key, p.description, p.settings, p.created_at,
               COUNT(DISTINCT pd.division_id) AS division_count,
               (SELECT COUNT(DISTINCT person_id) FROM (
                   SELECT person_id FROM project_persons WHERE project_id = p.id
                   UNION
                   SELECT dp.person_id FROM division_persons dp
                   JOIN project_divisions pd2 ON pd2.division_id = dp.division_id
                   WHERE pd2.project_id = p.id
               ) u) AS member_count
        FROM projects p
        LEFT JOIN project_divisions pd ON pd.project_id = p.id
        GROUP BY p.id ORDER BY p.created_at DESC
    """))
    return [{"id": r.id, "name": r.name, "key": r.key, "description": r.description,
             "settings": r.settings, "created_at": r.created_at,
             "division_count": r.division_count, "member_count": r.member_count}
            for r in rows.fetchall()]


@router.get("/projects/{project_key}")
async def get_project(project_key: str, db: AsyncSession = Depends(get_db),
                      user: dict = Depends(get_current_user)):
    row = (await db.execute(
        text("SELECT id, name, key, description, settings, created_at FROM projects WHERE key = :k"),
        {"k": project_key}
    )).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Loyiha topilmadi")
    return {"id": row.id, "name": row.name, "key": row.key, "description": row.description,
            "settings": row.settings, "created_at": row.created_at}


@router.delete("/projects/{project_key}", status_code=204)
async def delete_project(project_key: str, db: AsyncSession = Depends(get_db),
                         user: dict = Depends(get_current_user)):
    await db.execute(text("DELETE FROM projects WHERE key = :k"), {"k": project_key})
    await db.commit()


# ── Project divisions ────────────────────────────────────────

@router.get("/projects/{project_key}/divisions")
async def list_project_divisions(project_key: str, db: AsyncSession = Depends(get_db),
                                 user: dict = Depends(get_current_user)):
    rows = await db.execute(text("""
        SELECT d.id, d.name, d.slug, d.created_at, MIN(pd.added_at) AS attached_at,
               COUNT(dp.person_id) AS member_count
        FROM divisions d
        JOIN project_divisions pd ON pd.division_id = d.id
        JOIN projects proj ON proj.id = pd.project_id
        LEFT JOIN division_persons dp ON dp.division_id = d.id
        WHERE proj.key = :k
        GROUP BY d.id ORDER BY MIN(pd.added_at)
    """), {"k": project_key})
    return [{"id": r.id, "name": r.name, "slug": r.slug,
             "created_at": r.created_at, "member_count": r.member_count}
            for r in rows.fetchall()]


@router.post("/projects/{project_key}/divisions/{div_slug}", status_code=201)
async def attach_division(project_key: str, div_slug: str, db: AsyncSession = Depends(get_db),
                          user: dict = Depends(get_current_user)):
    proj = (await db.execute(
        text("SELECT id FROM projects WHERE key = :k"), {"k": project_key}
    )).fetchone()
    if not proj:
        raise HTTPException(status_code=404, detail="Loyiha topilmadi")
    div = (await db.execute(
        text("SELECT id FROM divisions WHERE slug = :s"), {"s": div_slug}
    )).fetchone()
    if not div:
        raise HTTPException(status_code=404, detail="Bo'lim topilmadi")
    await db.execute(text("""
        INSERT INTO project_divisions (project_id, division_id)
        VALUES (:pid, :did) ON CONFLICT DO NOTHING
    """), {"pid": proj.id, "did": div.id})
    await db.commit()
    return {"ok": True}


@router.delete("/projects/{project_key}/divisions/{div_slug}", status_code=204)
async def detach_division(project_key: str, div_slug: str, db: AsyncSession = Depends(get_db),
                          user: dict = Depends(get_current_user)):
    await db.execute(text("""
        DELETE FROM project_divisions pd
        USING projects proj, divisions d
        WHERE pd.project_id = proj.id AND pd.division_id = d.id
          AND proj.key = :pk AND d.slug = :ds
    """), {"pk": project_key, "ds": div_slug})
    await db.commit()


# ── Project members ──────────────────────────────────────────

@router.get("/projects/{project_key}/members")
async def list_project_members(project_key: str, db: AsyncSession = Depends(get_db),
                               user: dict = Depends(get_current_user)):
    rows = (await db.execute(text("""
        WITH proj AS (
            SELECT id FROM projects WHERE key = :k
        ),
        div_members AS (
            SELECT DISTINCT ON (per.id)
                   per.id                AS per_id,
                   per.external_id       AS person_id,
                   per.metadata,
                   dp.added_at           AS created_at,
                   d.name                AS division_name,
                   d.slug                AS division_slug,
                   'division'            AS source
            FROM project_divisions pd
            JOIN divisions d         ON d.id = pd.division_id
            JOIN division_persons dp ON dp.division_id = d.id
            JOIN persons per         ON per.id = dp.person_id
            WHERE pd.project_id = (SELECT id FROM proj)
            ORDER BY per.id, dp.added_at DESC
        )
        SELECT person_id, metadata, created_at, division_name, division_slug, source
        FROM div_members

        UNION ALL

        SELECT per.external_id AS person_id,
               per.metadata,
               pp.added_at     AS created_at,
               NULL            AS division_name,
               NULL            AS division_slug,
               'direct'        AS source
        FROM project_persons pp
        JOIN persons per ON per.id = pp.person_id
        LEFT JOIN div_members dm ON dm.per_id = per.id
        WHERE pp.project_id = (SELECT id FROM proj)
          AND dm.per_id IS NULL
    """), {"k": project_key})).fetchall()

    if not rows and not (await db.execute(
        text("SELECT 1 FROM projects WHERE key = :k"), {"k": project_key}
    )).fetchone():
        raise HTTPException(status_code=404, detail="Loyiha topilmadi")

    return [
        {
            "person_id": r.person_id,
            "metadata": r.metadata,
            "division_name": r.division_name,
            "division_slug": r.division_slug,
            "source": r.source,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/projects/{project_key}/members", status_code=201)
async def add_project_members(project_key: str, body: ProjectMembersAdd, db: AsyncSession = Depends(get_db),
                              user: dict = Depends(get_current_user)):
    proj_row = (await db.execute(
        text("SELECT id FROM projects WHERE key = :k"), {"k": project_key}
    )).fetchone()
    if not proj_row:
        raise HTTPException(status_code=404, detail="Loyiha topilmadi")

    added, not_found = 0, []
    for ext_id in body.person_ids:
        person_row = (await db.execute(
            text("SELECT id FROM persons WHERE external_id = :p"), {"p": ext_id}
        )).fetchone()
        if not person_row:
            not_found.append(ext_id)
            continue
        await db.execute(
            text("""INSERT INTO project_persons (project_id, person_id)
                    VALUES (:pid, :per_id) ON CONFLICT DO NOTHING"""),
            {"pid": proj_row.id, "per_id": person_row.id}
        )
        added += 1

    await db.commit()
    return {"added": added, "not_found": not_found}


@router.delete("/projects/{project_key}/members/{person_id}", status_code=204)
async def remove_project_member(project_key: str, person_id: str, db: AsyncSession = Depends(get_db),
                                user: dict = Depends(get_current_user)):
    proj_row = (await db.execute(
        text("SELECT id FROM projects WHERE key = :k"), {"k": project_key}
    )).fetchone()
    if not proj_row:
        return
    await db.execute(
        text("""DELETE FROM project_persons pp
                USING persons per
                WHERE pp.person_id = per.id
                  AND pp.project_id = :pid AND per.external_id = :eid"""),
        {"pid": proj_row.id, "eid": person_id}
    )
    await db.commit()


# ── Project settings ─────────────────────────────────────────

@router.patch("/projects/{project_key}/settings")
async def update_project_settings(project_key: str, body: dict, db: AsyncSession = Depends(get_db),
                                  user: dict = Depends(get_current_user)):
    row = (await db.execute(
        text("SELECT id, settings FROM projects WHERE key = :k"), {"k": project_key}
    )).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Loyiha topilmadi")
    current = dict(row.settings or {})
    current.update(body)
    settings_json = json.dumps(current)
    await db.execute(
        text("UPDATE projects SET settings = CAST(:s AS jsonb) WHERE id = :id"),
        {"s": settings_json, "id": row.id}
    )
    await db.commit()
    return {"settings": current}


# ── Find project by key (gateway uchun) ──────────────────────

@router.get("/projects/by-key/{project_key}")
async def get_project_by_key(project_key: str, db: AsyncSession = Depends(get_db)):
    row = (await db.execute(
        text("SELECT key, settings FROM projects WHERE key = :k AND is_active = true"),
        {"k": project_key}
    )).fetchone()
    if row:
        return {"key": row.key, "settings": row.settings}
    raise HTTPException(status_code=404, detail="Loyiha topilmadi")
