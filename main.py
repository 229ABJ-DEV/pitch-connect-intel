import os
import asyncio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from scraper import run_all_scrapers
from database import init_db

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
    print("✅ Scheduler démarré — scan toutes les 6h")

@app.get("/")
async def root():
    return {"status": "✅ Pitch & Connect Intel API running"}

@app.get("/scan")
async def manual_scan():
    asyncio.create_task(run_all_scrapers())
    return {"status": "Scan lancé en arrière-plan"}

@app.get("/health")
async def health():
    return {"status": "ok"}
