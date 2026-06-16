import os
import httpx
import json

GEMINI_KEY = os.getenv("GEMINI_KEY")

async def score_project(project: dict) -> dict:
    """Analyse et score un projet avec Gemini"""
    prompt = f"""Tu es un expert en investissement en Afrique de l'Ouest.
Analyse ce projet entrepreneurial détecté automatiquement sur internet.

Entreprise: {project.get('entreprise', 'Inconnue')}
Secteur: {project.get('domaine', 'Inconnu')}
Description: {project.get('description', 'Non disponible')}
Ville: {project.get('ville', 'Inconnue')}
Source: {project.get('source_platform', 'Web')}
Texte source: {project.get('texte_source', '')[:500]}

Retourne UNIQUEMENT ce JSON valide, sans markdown:
{{
  "score_innovation": <entier 0-10>,
  "score_marche": <entier 0-10>,
  "score_maturite": <entier 0-10>,
  "score_financement": <entier 0-10>,
  "domaine": "<secteur détecté>",
  "resume_ia": "<synthèse en 1 phrase>",
  "statut": "nouveau"
}}"""

    try:
        async with httpx.AsyncClient(timeout=30) as client:
            res = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={GEMINI_KEY}",
                json={"contents": [{"parts": [{"text": prompt}]}]}
            )
            data = res.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            clean = text.replace("```json", "").replace("```", "").strip()
            scores = json.loads(clean)
            return scores
    except Exception as e:
        print(f"⚠️ Erreur Gemini : {e}")
        return {
            "score_innovation": 5,
            "score_marche": 5,
            "score_maturite": 5,
            "score_financement": 5,
            "resume_ia": "Analyse IA indisponible.",
            "statut": "nouveau"
        }
