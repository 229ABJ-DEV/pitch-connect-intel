import os
import asyncio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from scraper import run_all_scrapers
from database import init_db, save_project, get_projects

load_dotenv()

app = FastAPI(title="Pitch & Connect Intel API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

scheduler = AsyncIOScheduler()

@app.on_event("startup")
async def startup():
    await init_db()
    scheduler.add_job(run_all_scrapers, "interval", hours=6, id="scraper")
    scheduler.start()
    print("✅ Scheduler démarré")

@app.get("/")
async def root():
    return {"status": "✅ Pitch & Connect Intel API running"}

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/projects")
async def list_projects():
    """Récupère tous les projets"""
    projects = await get_projects()
    return projects

@app.post("/projects")
async def create_proj(data: dict):
    """Crée un nouveau projet"""
    result = await save_project(data)
    return result or {"error": "Doublon ou erreur"}

@app.patch("/projects/{project_id}")
async def update_proj(project_id: str, data: dict):
    """Met à jour un projet"""
    import httpx
    SUPABASE_URL = os.getenv("SUPABASE_URL")
    SUPABASE_KEY = os.getenv("SUPABASE_KEY")
    HEADERS = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }
    async with httpx.AsyncClient() as client:
        res = await client.patch(
            f"{SUPABASE_URL}/rest/v1/projects?id=eq.{project_id}",
            headers=HEADERS,
            json=data
        )
        return res.json() if res.ok else {"error": res.text}

@app.delete("/projects/{project_id}")
async def delete_proj(project_id: str):
    """Supprime un projet"""
    import httpx
    SUPABASE_URL = os.getenv("SUPABASE_URL")
    SUPABASE_KEY = os.getenv("SUPABASE_KEY")
    HEADERS = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient() as client:
        res = await client.delete(
            f"{SUPABASE_URL}/rest/v1/projects?id=eq.{project_id}",
            headers=HEADERS
        )
        return {"deleted": res.ok}

@app.get("/scan")
async def manual_scan():
    asyncio.create_task(run_all_scrapers())
    return {"status": "Scan lancé en arrière-plan"}
