"""
Configuration de l'interface utilisateur Streamlit
Contient le glossaire, les styles et les textes d'aide
"""

# Glossaire des termes techniques
GLOSSAIRE = {
    "Part_Number": {
        "titre": "Part Number",
        "definition": "Identifiant unique de la pièce extraite du nom de fichier PDF. Format: XXX-XX (ex: 415W0435-74)",
        "exemple": "415W0435-74"
    },
    "Foil": {
        "titre": "Foil (Feuille)",
        "definition": "Feuille de matériau principal. Les fichiers Type P contiennent les plans de foils avec dimensions et périmètres de soudure.",
        "exemple": "P01, P02 = différentes feuilles d'une même pièce"
    },
    "Perimeter": {
        "titre": "Perimeter (Périmètre de soudure)",
        "definition": "Longueur totale du périmètre de soudure en millimètres. Calculé automatiquement à partir des dimensions.",
        "unite": "mm"
    },
    "Longueur": {
        "titre": "Longueur",
        "definition": "Dimension principale de la pièce dans le sens de la longueur.",
        "unite": "mm"
    },
    "Largeur": {
        "titre": "Largeur",
        "definition": "Dimension principale de la pièce dans le sens de la largeur.",
        "unite": "mm"
    },
    "STR": {
        "titre": "STR",
        "definition": "Composant technique détecté sur les plans Type A. Nombre d'occurrences comptées automatiquement.",
        "exemple": "5 STR détectés"
    },
    "PART": {
        "titre": "PART",
        "definition": "Composant PART détecté sur les plans Type A.",
        "exemple": "5 PART détectés"
    },
    "FOAM_DIVERTER": {
        "titre": "Foam Diverter",
        "definition": "Déflecteur de mousse. Composant détecté sur les plans Type P.",
        "exemple": "12 Foam Diverter"
    },
    "GARMENT_TAG": {
        "titre": "Garment Tag",
        "definition": "Étiquette de vêtement. Composant détecté sur les plans Type P.",
        "exemple": "22 Garment Tag"
    },
    "GROMMET": {
        "titre": "Grommet (Œillet)",
        "definition": "Œillet métallique ou plastique. Composant détecté sur les plans.",
        "exemple": "6 Grommet"
    },
    "HACHURE": {
        "titre": "Hachure",
        "definition": "Zone hachurée sur le plan. Détection actuellement en standby (valeur = 0).",
        "note": "Fonctionnalité en développement avec vision AI"
    },
    "Type_P": {
        "titre": "Type P (Plan Principal)",
        "definition": "Fichiers PDF contenant les plans principaux avec dimensions (longueur, largeur), périmètre de soudure et composants.",
        "format": "XXX+P01++XXX.pdf"
    },
    "Type_A": {
        "titre": "Type A (Plan Annexe)",
        "definition": "Fichiers PDF contenant les plans annexes avec composants spécifiques (STR, PART, HACHURE). Image pivotée à 90°.",
        "format": "XXX+A01++XXX.pdf"
    }
}

# Textes d'instructions
INSTRUCTIONS = {
    "upload": """
    ### 📤 Instructions d'upload
    
    1. **Sélectionnez vos fichiers PDF** (un ou plusieurs)
    2. **Format des noms de fichiers** :
       - Type P : `XXX+P01++XXX.pdf` (plans principaux)
       - Type A : `XXX+A01++XXX.pdf` (plans annexes)
    3. **Cliquez sur "Traiter les fichiers"**
    4. Attendez le traitement (barre de progression)
    5. Consultez les résultats dans l'onglet "Résultats"
    """,
    
    "resultats": """
    ### 📊 Interprétation des résultats
    
    - **Section Foils** : Tableau détaillé de chaque feuille (P01, P02...)
      - Dimensions extraites automatiquement
      - Périmètre de soudure calculé
      - Composants comptabilisés
    
    - **Section Composants (Total)** : Somme globale de tous les composants
      - Cumul des fichiers Type P et Type A
      - Affichage visuel par cartes métriques
    """,
    
    "excel": """
    ### 📑 Génération Excel
    
    Le rapport Excel contient :
    - Structure pivot avec en-têtes à deux niveaux
    - Cellules fusionnées pour les groupes "Foil"
    - Une ligne par Part_Number
    - Toutes les données extraites et calculées
    """
}

# Configuration des couleurs et styles
THEME = {
    "primary_color": "#4472C4",
    "secondary_color": "#ED7D31",
    "success_color": "#70AD47",
    "warning_color": "#FFC000",
    "error_color": "#E74C3C"
}

# Emojis pour améliorer la lisibilité
ICONS = {
    "foil": "🔷",
    "component": "🔧",
    "upload": "📤",
    "result": "📊",
    "excel": "📑",
    "help": "❓",
    "success": "✅",
    "processing": "⚙️",
    "warning": "⚠️",
    "package": "📦"
}

# Messages d'aide contextuels
TOOLTIPS = {
    "upload_button": "Accepte les fichiers PDF uniquement. Format: XXX+[P|A]XX++XXX.pdf",
    "process_button": "Lance l'extraction automatique des dimensions et composants",
    "excel_button": "Génère un fichier Excel avec structure pivot et en-têtes fusionnés",
    "perimeter": "Calculé automatiquement à partir de longueur et largeur",
    "components_total": "Somme de tous les composants des fichiers P et A pour ce Part_Number"
}

def get_custom_css():
    """Retourne le CSS personnalisé pour Streamlit"""
    return """
    <style>
    /* En-tête principal */
    .main-header {
        background: linear-gradient(90deg, #4472C4 0%, #5B9BD5 100%);
        padding: 2rem;
        border-radius: 10px;
        color: white;
        text-align: center;
        margin-bottom: 2rem;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    }
    
    .main-header h1 {
        margin: 0;
        font-size: 2.5rem;
        font-weight: 700;
    }
    
    .main-header p {
        margin: 0.5rem 0 0 0;
        font-size: 1.1rem;
        opacity: 0.9;
    }
    
    /* Cartes de glossaire */
    .glossary-card {
        background: #f8f9fa;
        border-left: 4px solid #4472C4;
        padding: 1rem;
        margin: 0.5rem 0;
        border-radius: 5px;
    }
    
    .glossary-card h4 {
        color: #4472C4;
        margin: 0 0 0.5rem 0;
    }
    
    .glossary-card p {
        margin: 0.25rem 0;
        color: #555;
    }
    
    .glossary-example {
        background: #e7f3ff;
        padding: 0.5rem;
        border-radius: 3px;
        margin-top: 0.5rem;
        font-family: monospace;
    }
    
    /* Sections de résultats */
    .result-section {
        background: white;
        padding: 1.5rem;
        border-radius: 8px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        margin: 1rem 0;
    }
    
    /* Métrics personnalisées */
    div[data-testid="stMetricValue"] {
        font-size: 2rem;
        color: #4472C4;
    }
    
    /* Boutons */
    .stButton>button {
        border-radius: 5px;
        font-weight: 600;
        transition: all 0.3s ease;
    }
    
    .stButton>button:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 8px rgba(0,0,0,0.2);
    }
    
    /* Dataframes */
    .dataframe {
        border-radius: 5px;
        overflow: hidden;
    }
    
    /* Sidebar */
    [data-testid="stSidebar"] {
        background-color: #f8f9fa;
    }
    
    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    
    .stTabs [data-baseweb="tab"] {
        border-radius: 5px 5px 0 0;
        padding: 10px 20px;
        font-weight: 600;
    }
    
    /* Progress bar */
    .stProgress > div > div {
        background-color: #4472C4;
    }
    </style>
    """
