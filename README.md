# Extraction Automatique de Données PDF

## Vue d'ensemble

Ce projet automatise l'extraction de données techniques à partir de plans PDF industriels (Types P et A) en utilisant une architecture combinant :

- **OCR** (Tesseract, PaddleOCR)
- **Vision par ordinateur** (OpenCV)
- **Extraction de dimensions** (longueur, largeur, TAb, etc.)
- **Détection de composants** (FOAM DIVERTER, GARMENT TAG, GROMMET, etc.)

### Types de fichiers supportés

| Type       | Description     | Traitement                                 |
| ---------- | --------------- | ------------------------------------------ |
| **Type P** | Plans détaillés | Extraction directe + rotation pour largeur |
| **Type A** | Plans généraux  | Rotation complète du document              |

---

## Fonctionnalités

### 📊 Extraction de données

### Interfaces

1. **Interface Streamlit** (manuelle et pour le prototype)

   - Upload multiple de fichiers
   - Saisie de données complémentaires
   - Visualisation des résultats
   - Export Excel

2. **API REST FastAPI** (automatisée et vraie approche industrielle du projet)
   - Traitement single/batch
   - Gestion asynchrone
   - Récupération des résultats
   - Export Excel via API

### Export

- Format **JSON** (rapport détaillé + rapport propre)
- Format **Excel** avec structure pivot
- Affichage **Streamlit** avec tables interactives

---

## Architecture

### Pipeline Type P

```
PDF → PyMuPDF (300 DPI) → PNG
  ↓
ImagePreprocessor → Zones (header, footer, legend, main_drawing)
  ↓
┌─────────────────────────────────────────────────┐
│ Agent 1: DimensionExtractor (Tesseract)         │
│   → Longueur (plus grande dimension horizontale)│
│   → TAb (nombre le plus à droite après rotation)│
├─────────────────────────────────────────────────┤
│ Agent 2: WidthExtractor (Tesseract + rotation)  │
│   → Largeur (dimension verticale)               │
├─────────────────────────────────────────────────┤
│ Agent 3: TextExtractor (PaddleOCR)              │
│   → Texte général                               │
│   → Détection composants                        │
├─────────────────────────────────────────────────┤
│ [Agent 4: HachureDetector (Moondream 2)]        │ ⏸️ STANDBY
│   → Détection zones hachurées                   │
│   → Few-shot learning avec annotations          │
└─────────────────────────────────────────────────┘
  ↓
Calcul welding_perimeter = 2 × (longueur + largeur)
  ↓
JSON + Excel + Streamlit Display
```

### Pipeline Type A

```
PDF → PyMuPDF (300 DPI) → PNG
  ↓
Rotation 90° complète du document
  ↓
TextExtractorTesseract → Extraction texte STR/PART
  ↓
ComponentCounter → Détection composants
  ↓
[HachureDetector (KNN)] → Classification hachures ⏸️ STANDBY
  ↓
JSON + Excel
```

### 🔬 Détection de Hachures (Fonctionnalité en standby)

Deux approches développées mais actuellement désactivées :

#### Type P : Moondream 2 (Vision LLM)

- **Modèle** : `vikhyatk/moondream2` (1.6B paramètres)
- **Approche** : Few-shot learning avec exemples annotés
- **Fichier** : `agents/hachure_detector.py`
- **Données** : `data/hachure/annotations.json`
- **Avantages** : Compréhension contextuelle, pas besoin de beaucoup de données

#### Type A : KNN OpenCV (Machine Learning classique)

- **Modèle** : K-Nearest Neighbors avec features visuelles
- **Approche** : Classification supervisée après entraînement
- **Fichier** : `agents/train_knn_hachure.py` + `agents_A/hachure_detector.py`
- **Données** : `data/hachure/hachure/` et `data/hachure/non_hachure/`
- **Entraînement** : `python agents/train_knn_hachure.py`
- **Avantages** : Rapide, léger, fonctionne sans GPU

**Statut actuel** : Ces fonctionnalités sont complètement implémentées mais commentées dans le code principal. Elles peuvent être réactivées facilement si nécessaire.

---

## Installation

### Installation des dépendances

```bash
# Cloner le dépôt
git clone https://github.com/Khadija0203/projet-ia-pdf-extraction-ocr.git
cd projet-ia-pdf-extraction-ocr

# Créer un environnement virtuel
python -m venv venv
venv\Scripts\activate  # Windows

# Installer les dépendances
pip install -r requirements.txt
```

### Configuration Tesseract

Après installation de Tesseract, ajoutez le chemin dans `agents/dimension_extractor.py` si nécessaire :

```python
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
```

---

## Utilisation

### Interface Streamlit

```bash
streamlit run app.py
```

1. Ouvrez votre navigateur : http://localhost:8501
2. Uploadez vos fichiers PDF (Types P et A)
3. Pour les fichiers Type P : remplissez les données complémentaires (Cut A, Cut B, etc.)
4. Cliquez sur **"Lancer le traitement"**
5. Consultez les résultats et téléchargez l'Excel

### Script Python direct

```bash
python main.py
```

Les résultats seront dans :

- `output/` (Type P)
- `output_A/` (Type A)

---

## API REST

### Démarrer le serveur API

```bash
uvicorn api:app --reload --host 0.0.0.0 --port 8000
```

API disponible sur : http://localhost:8000

### Documentation interactive

- **Swagger UI** : http://localhost:8000/docs

### Endpoints principaux

#### 1. Traiter un fichier

```bash
POST /process/single
Content-Type: multipart/form-data

file: <fichier.pdf>
```

**Réponse** :

```json
{
  "job_id": "uuid-xxx",
  "status": "processing",
  "message": "Job created"
}
```

#### 2. Traiter plusieurs fichiers

```bash
POST /process/batch
Content-Type: multipart/form-data

files: [<fichier1.pdf>, <fichier2.pdf>]
```

#### 3. Récupérer les résultats

```bash
GET /results/{job_id}
```

**Réponse** :

```json
{
  "status": "completed",
  "result": {
    "source": "fichier.pdf",
    "pages": [...]
  }
}
```

#### 4. Télécharger l'Excel

```bash
GET /excel/{job_id}
```

Télécharge directement le fichier Excel généré.

#### 5. Santé de l'API

```bash
GET /health
```

---

## Docker

### Build et Run avec Docker Compose

```bash
# Build l'image
docker-compose build

# Démarrer le conteneur
docker-compose up

# En arrière-plan
docker-compose up -d
```

L'API sera disponible sur : http://localhost:8000

### Docker manuel

```bash
# Build
docker build -t pdf-extraction-api .

# Run
docker run -p 8000:8000 \
  -v $(pwd)/api_uploads:/app/api_uploads \
  -v $(pwd)/api_results:/app/api_results \
  pdf-extraction-api
```

### Volumes Docker

Les données persistantes sont stockées dans :

- `api_uploads/` : Fichiers uploadés
- `api_results/` : Résultats générés
- `output/` : Sorties Type P
- `output_A/` : Sorties Type A

---

## Structure du projet

```
Projet_IA/
├── agents/                          # Agents Type P
│   ├── image_preprocessor.py        # Découpage zones PDF
│   ├── dimension_extractor.py       # Extraction longueur + TAb
│   ├── width_extractor.py           # Extraction largeur
│   ├── text_extractor.py            # OCR PaddleOCR
│   ├── orchestrator.py              # Orchestrateur Type P
│   ├── hachure_detector.py          # Détection hachures (Moondream 2) - STANDBY
│   ├── train_knn_hachure.py         # Entraînement KNN hachures - STANDBY
│   └── others.py                    # Composants + welding_perimeter
├── agents_A/                        # Agents Type A
│   ├── text_extractor_tesseract.py  # OCR Tesseract
│   ├── component_counter.py         # Comptage composants
│   └── hachure_detector.py          # Détection hachures (KNN) - STANDBY
├── data/hachure/                    # Données d'entraînement hachures
│   ├── hachure/                     # Images avec hachures
│   ├── non_hachure/                 # Images sans hachures
│   └── annotations.json             # Annotations pour Moondream 2
├── models/                          # Modèles entraînés
│   └── knn_hachure.pkl             # Modèle KNN (si entraîné)
├── app.py                           # Interface Streamlit
├── api.py                           # API FastAPI
├── main.py                          # Script CLI Type P
├── main_A.py                        # Script CLI Type A
├── generate_excel.py                # Génération Excel
├── ui_config.py                     # Configuration UI + glossaire
├── requirements.txt                 # Dépendances Python
├── Dockerfile                       # Image Docker
├── docker-compose.yml               # Orchestration Docker
├── .dockerignore                    # Exclusions Docker
├── .gitignore                       # Exclusions Git
└── README.md
```

---

## Technologies

### Backend & IA

| Technologie        | Usage                                      |
| ------------------ | ------------------------------------------ |
| **Python 3.9+**    | Langage principal                          |
| **PyMuPDF (fitz)** | Conversion PDF → PNG (300 DPI)             |
| **Tesseract OCR**  | Extraction dimensions (Type P et A)        |
| **PaddleOCR**      | Extraction texte général (Type P)          |
| **OpenCV**         | Vision par ordinateur, rotation, découpage |
| **NumPy**          | Calculs matriciels                         |

### Frameworks Web

| Framework     | Usage                             |
| ------------- | --------------------------------- |
| **Streamlit** | Interface utilisateur interactive |
| **FastAPI**   | API REST asynchrone               |
| **Uvicorn**   | Serveur ASGI                      |

### Traitement de données

| Librairie    | Usage                           |
| ------------ | ------------------------------- |
| **Pandas**   | Manipulation données tabulaires |
| **openpyxl** | Génération fichiers Excel       |

### Déploiement

| Outil              | Usage                          |
| ------------------ | ------------------------------ |
| **Docker**         | Containerisation               |
| **Docker Compose** | Orchestration multi-conteneurs |

### IA & Vision (en standby)

| Technologie           | Usage                                                        | Statut     |
| --------------------- | ------------------------------------------------------------ | ---------- |
| **Moondream 2**       | Vision LLM pour détection de hachures (Type P)               | ⏸️ Standby |
| **KNN OpenCV**        | Classification hachures par apprentissage supervisé (Type A) | ⏸️ Standby |
| **Few-shot learning** | Apprentissage avec exemples annotés (Moondream)              | ⏸️ Standby |

> **Note** : Les fonctionnalités de détection de hachures sont développées mais actuellement en standby. Le système fonctionne sans elles.

---
