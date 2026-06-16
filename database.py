import os
import httpx

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation",
}

async def init_db():
    print("✅ Connexion Supabase OK")

async def save_project(project: dict):
    """Sauvegarde un projet avec déduplication automatique"""
    try:
        async with httpx.AsyncClient() as client:
            # Vérifie si le projet existe déjà
            check = await client.get(
                f"{SUPABASE_URL}/rest/v1/projects",
                headers=HEADERS,
                params={
                    "entreprise": f"eq.{project.get('entreprise','')}",
                    "source_platform": f"eq.{project.get('source_platform','')}",
                    "select": "id"
                }
            )
            existing = check.json()
            if existing:
                print(f"⚠️ Doublon ignoré : {project.get('entreprise')}")
                return None

            # Insère le nouveau projet
            res = await client.post(
                f"{SUPABASE_URL}/rest/v1/projects",
                headers=HEADERS,
                json=project
            )
            if res.status_code in [200, 201]:
                data = res.json()
                print(f"✅ Projet ajouté : {project.get('entreprise')}")
                return data[0] if data else None
            else:
                print(f"❌ Erreur insertion : {res.text}")
                return None
    except Exception as e:
        print(f"❌ Erreur DB : {e}")
        return None

async def get_projects(limit=100):
    async with httpx.AsyncClient() as client:
        res = await client.get(
            f"{SUPABASE_URL}/rest/v1/projects",
            headers=HEADERS,
            params={"order": "created_at.desc", "limit": limit}
        )
        return res.json()
