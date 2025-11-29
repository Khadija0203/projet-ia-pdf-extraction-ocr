"""
API REST pour l'extraction automatique de données PDF techniques
Utilise FastAPI pour fournir des endpoints accessibles par d'autres systèmes

Endpoints:
- POST /process/single - Traiter un seul fichier PDF
- POST /process/batch - Traiter plusieurs fichiers PDF
- GET /results/{job_id} - Récupérer les résultats d'un traitement
- GET /excel/{job_id} - Générer et télécharger le rapport Excel
- GET /health - Vérifier l'état de l'API
"""

from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks, Depends, Header
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
from pathlib import Path
import uuid
import json
import shutil
from datetime import datetime
import re
import sys
from collections import defaultdict # Added for excel generation in api

# Ajouter le dossier racine au path
root_dir = Path(__file__).parent
sys.path.insert(0, str(root_dir))
sys.path.insert(0, str(root_dir / 'agents'))

# Import des orchestrateurs
from orchestrator import OrchestratorAgent
from main_A import OrchestratorA
from generate_excel import generate_excel

app = FastAPI(
    title="API Extraction PDF Techniques",
    description="API REST pour l'extraction automatique de dimensions et composants depuis des plans techniques PDF",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Configuration CORS pour permettre les appels depuis d'autres domaines
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En production, spécifier les domaines autorisés
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- API Key Authentication Setup ---
API_KEYS_FILE = Path("api_config.json")
VALID_API_KEYS: List[str] = []

def load_api_keys():
    """Loads API keys from api_config.json."""
    global VALID_API_KEYS
    if API_KEYS_FILE.exists():
        try:
            with open(API_KEYS_FILE, 'r', encoding='utf-8') as f:
                config = json.load(f)
                VALID_API_KEYS = config.get("api_keys", [])
            print(f"INFO: Loaded {len(VALID_API_KEYS)} API keys.")
        except json.JSONDecodeError:
            print(f"WARNING: Could not decode {API_KEYS_FILE}. No API keys loaded.")
        except Exception as e:
            print(f"WARNING: Error loading API keys from {API_KEYS_FILE}: {e}")
    else:
        print(f"WARNING: {API_KEYS_FILE} not found. No API keys loaded.")

# Load keys on startup
load_api_keys()

async def get_api_key(x_api_key: str = Header(..., description="Votre clé d'API pour l'authentification")) -> str:
    """
    Dépendance pour vérifier la clé d'API.
    Demande un en-tête X-API-Key.
    """
    if x_api_key not in VALID_API_KEYS:
        raise HTTPException(status_code=401, detail="Clé d'API invalide")
    return x_api_key
# --- End API Key Authentication Setup ---


# Stockage des jobs en mémoire (en production, utiliser Redis ou une base de données)
jobs_storage = {}

# Dossiers de travail
UPLOAD_DIR = Path("api_uploads")
RESULTS_DIR = Path("api_results")
UPLOAD_DIR.mkdir(exist_ok=True)
RESULTS_DIR.mkdir(exist_ok=True)


def detect_pdf_type(filename: str) -> str:
    """Détecte le type de PDF (A ou P) basé sur le nom du fichier"""
    pattern = r'[+\-]A\d{2}[+\-]'
    return 'A' if re.search(pattern, filename, re.IGNORECASE) else 'P'


def process_single_pdf(job_id: str, pdf_path: Path, filename: str):
    """Traite un PDF et stocke les résultats"""
    try:
        pdf_type = detect_pdf_type(filename)
        
        # Créer dossier de sortie pour ce job
        output_dir = RESULTS_DIR / job_id / ("output_A" if pdf_type == "A" else "output")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Traiter selon le type
        if pdf_type == "P":
            config_path = Path("agents/config.json")
            config = None
            if config_path.exists():
                with open(config_path, 'r') as f:
                    config = json.load(f)
            orchestrator = OrchestratorAgent(config)
            results = orchestrator.process_document(str(pdf_path), output_dir=str(output_dir))
        else:
            orchestrator = OrchestratorA()
            results = orchestrator.process_document(str(pdf_path), output_dir=str(output_dir))
        
        # Lire le rapport propre
        rapport_path = output_dir / "rapport_propre.json"
        rapport = {}
        if rapport_path.exists():
            with open(rapport_path, 'r', encoding='utf-8') as f:
                rapport = json.load(f)
        
        # Mettre à jour le statut du job
        jobs_storage[job_id]["status"] = "completed"
        jobs_storage[job_id]["results"].append({
            "filename": filename,
            "type": pdf_type,
            "rapport": rapport
        })
        jobs_storage[job_id]["completed_at"] = datetime.now().isoformat()
        
    except Exception as e:
        jobs_storage[job_id]["status"] = "failed"
        jobs_storage[job_id]["error"] = str(e)


@app.get("/")
async def root():
    """Page d'accueil de l'API"""
    return {
        "message": "API Extraction PDF Techniques",
        "version": "1.0.0",
        "documentation": "/docs",
        "endpoints": {
            "process_single": "POST /process/single",
            "process_batch": "POST /process/batch",
            "get_results": "GET /results/{job_id}",
            "get_excel": "GET /excel/{job_id}",
            "health": "GET /health"
        }
    }


@app.get("/health")
async def health_check():
    """Vérification de l'état de l'API"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "active_jobs": len([j for j in jobs_storage.values() if j["status"] == "processing"])
    }


@app.post("/process/single", dependencies=[Depends(get_api_key)])
async def process_single_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="Fichier PDF à traiter")
):
    """
    Traite un seul fichier PDF
    
    Retourne un job_id pour récupérer les résultats ultérieurement
    """
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Seuls les fichiers PDF sont acceptés")
    
    # Générer un ID unique pour ce job
    job_id = str(uuid.uuid4())
    
    # Sauvegarder le fichier
    upload_path = UPLOAD_DIR / job_id
    upload_path.mkdir(parents=True, exist_ok=True)
    pdf_path = upload_path / file.filename
    
    with open(pdf_path, 'wb') as f:
        shutil.copyfileobj(file.file, f)
    
    # Initialiser le job
    jobs_storage[job_id] = {
        "job_id": job_id,
        "status": "processing",
        "created_at": datetime.now().isoformat(),
        "files": [file.filename],
        "results": [],
        "error": None
    }
    
    # Lancer le traitement en arrière-plan
    background_tasks.add_task(process_single_pdf, job_id, pdf_path, file.filename)
    
    return {
        "job_id": job_id,
        "status": "processing",
        "message": "Traitement lancé en arrière-plan",
        "check_results": f"/results/{job_id}"
    }


@app.post("/process/batch", dependencies=[Depends(get_api_key)])
async def process_batch_files(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(..., description="Liste de fichiers PDF à traiter")
):
    """
    Traite plusieurs fichiers PDF en une seule requête
    
    Retourne un job_id pour récupérer les résultats consolidés
    """
    if not files:
        raise HTTPException(status_code=400, detail="Aucun fichier fourni")
    
    # Vérifier que tous les fichiers sont des PDF
    for file in files:
        if not file.filename.lower().endswith('.pdf'):
            raise HTTPException(status_code=400, detail=f"Fichier invalide: {file.filename}. Seuls les PDF sont acceptés")
    
    # Générer un ID unique pour ce job
    job_id = str(uuid.uuid4())
    
    # Sauvegarder les fichiers
    upload_path = UPLOAD_DIR / job_id
    upload_path.mkdir(parents=True, exist_ok=True)
    
    filenames = []
    for file in files:
        pdf_path = upload_path / file.filename
        with open(pdf_path, 'wb') as f:
            shutil.copyfileobj(file.file, f)
        filenames.append(file.filename)
    
    # Initialiser le job
    jobs_storage[job_id] = {
        "job_id": job_id,
        "status": "processing",
        "created_at": datetime.now().isoformat(),
        "files": filenames,
        "results": [],
        "error": None
    }
    
    # Lancer le traitement de chaque fichier en arrière-plan
    for file in files:
        pdf_path = upload_path / file.filename
        background_tasks.add_task(process_single_pdf, job_id, pdf_path, file.filename)
    
    return {
        "job_id": job_id,
        "status": "processing",
        "files_count": len(files),
        "message": "Traitement lancé en arrière-plan",
        "check_results": f"/results/{job_id}"
    }


@app.get("/results/{job_id}", dependencies=[Depends(get_api_key)])
async def get_results(job_id: str):
    """
    Récupère les résultats d'un job de traitement
    
    Retourne le statut et les données extraites
    """
    if job_id not in jobs_storage:
        raise HTTPException(status_code=404, detail="Job non trouvé")
    
    job = jobs_storage[job_id]
    
    return {
        "job_id": job_id,
        "status": job["status"],
        "created_at": job["created_at"],
        "completed_at": job.get("completed_at"),
        "files": job["files"],
        "results": job["results"],
        "error": job.get("error")
    }


@app.get("/excel/{job_id}", dependencies=[Depends(get_api_key)])
async def generate_excel_report(job_id: str):
    """
    Génère et retourne le rapport Excel pour un job donné
    
    Le fichier est généré à la volée et téléchargeable
    """
    if job_id not in jobs_storage:
        raise HTTPException(status_code=404, detail="Job non trouvé")
    
    job = jobs_storage[job_id]
    
    if job["status"] != "completed":
        raise HTTPException(status_code=400, detail=f"Job non terminé. Statut actuel: {job['status']}")
    
    try:
        # Generate data_by_part for excel
        data_by_part = defaultdict(dict)
        for item in job["results"]:
            import re # Re-importing regex here as it's used inside the loop scope
            filename = item['filename']
            pattern = re.compile(r"^(?P<part>[^+]+)\+(?P<type>[AP])(?P<number>\d{2})\+\+.*\.pdf$", re.IGNORECASE)
            m = pattern.match(filename)
            if not m: continue
            
            part_num = m.group("part")
            file_type = m.group("type").upper()
            file_number = int(m.group("number"))
            file_key = f"{file_type}{file_number:02d}"
            
            file_data = {"Number": file_number}
            for page in item['rapport']['pages']:
                if file_type == "P":
                    wp = page.get("welding_perimeter", 0)
                    file_data["welding_perimeter"] = file_data.get("welding_perimeter", 0) + wp
                    if "longueur" not in file_data or not file_data.get("longueur"):
                        file_data["longueur"] = page.get("longueur", "")
                    if "largeur" not in file_data or not file_data.get("largeur"):
                        file_data["largeur"] = page.get("largeur", "")
                
                for k, v in page.items():
                    if k in ("page", "longueur", "largeur", "welding_perimeter"): continue
                    if isinstance(v, (int, float)):
                        file_data[k] = file_data.get(k, 0) + v
                        
            data_by_part[part_num][file_key] = file_data

        excel_path = RESULTS_DIR / job_id / "rapport_final.xlsx"
        generate_excel(excel_path, data_by_part) # Pass data_by_part
        
        if not excel_path.exists():
            raise HTTPException(status_code=500, detail="Erreur lors de la génération du fichier Excel")
        
        # Retourner le fichier
        return FileResponse(
            path=str(excel_path),
            filename=f"rapport_{job_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la génération Excel: {str(e)}")


@app.delete("/jobs/{job_id}", dependencies=[Depends(get_api_key)])
async def delete_job(job_id: str):
    """
    Supprime un job et ses fichiers associés
    
    Utile pour nettoyer l'espace de stockage
    """
    if job_id not in jobs_storage:
        raise HTTPException(status_code=404, detail="Job non trouvé")
    
    try:
        # Supprimer les fichiers
        upload_path = UPLOAD_DIR / job_id
        results_path = RESULTS_DIR / job_id
        
        if upload_path.exists():
            shutil.rmtree(upload_path)
        if results_path.exists():
            shutil.rmtree(results_path)
        
        # Supprimer du stockage
        del jobs_storage[job_id]
        
        return {
            "message": f"Job {job_id} supprimé avec succès"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur lors de la suppression: {str(e)}")


@app.get("/jobs", dependencies=[Depends(get_api_key)])
async def list_jobs(status: Optional[str] = None):
    """
    Liste tous les jobs avec filtrage optionnel par statut
    
    status: processing, completed, failed
    """
    jobs = list(jobs_storage.values())
    
    if status:
        jobs = [j for j in jobs if j["status"] == status]
    
    return {
        "total": len(jobs),
        "jobs": jobs
    }


import webbrowser
import time
# ... (le reste des imports)

if __name__ == "__main__":
    host = "127.0.0.1"
    port = 8000
    time.sleep(1) # Attendre 1 seconde
    webbrowser.open(f"http://{host}:{port}/docs") # Ouvrir la page /docs
    import uvicorn
    uvicorn.run(app, host=host, port=port)