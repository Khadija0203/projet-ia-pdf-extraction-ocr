"""
Script principal pour lancer le système multi-agents
"""

from agents.orchestrator import OrchestratorAgent
from pathlib import Path
import json
import sys

# Ajouter le dossier agents au path
sys.path.insert(0, str(Path(__file__).parent / 'agents'))

def main():
    # Chemin du PDF à analyser
    pdf_path = r"C:\Users\xadee\OneDrive\Bureau\ESIGELEC\3A\Projet_IA\415W0435-74+P02++OD+20250220.pdf"
    
    # Vérifier que le fichier existe
    if not Path(pdf_path).exists():
        print(f"❌ Fichier non trouvé: {pdf_path}")
        return
    
    # Charger la configuration (optionnel)
    config_path = Path("agents/config.json")
    config = None
    if config_path.exists():
        with open(config_path, 'r') as f:
            config = json.load(f)
    
    # Créer l'orchestrateur
    orchestrator = OrchestratorAgent(config)
    
    # Traiter le document
    results = orchestrator.process_document(pdf_path, output_dir='output')
    
    # Afficher le résumé
    summary = orchestrator.get_summary(results)
    
    print("\n" + "=" * 80)
    print(" RÉSUMÉ FINAL")
    print("=" * 80)
    print(f"\n Pages traitées: {summary['total_pages']}")
    
    for page_sum in summary['pages']:
        print(f"\n PAGE {page_sum['page']}:")
        if page_sum['longueur']:
            print(f"    Longueur: {page_sum['longueur']}")
        if page_sum['largeur']:
            print(f"    Largeur: {page_sum['largeur']}")
        
        if page_sum['metadata']:
            print("    Métadonnées:")
            for key, value in page_sum['metadata'].items():
                print(f"      • {key}: {value}")
        
        if page_sum['annotations_count'] > 0:
            print(f"    {page_sum['annotations_count']} annotations")
    
    print("\n" + "=" * 80)
    print("Traitement terminé!")
    print(f"Résultats complets: output/results.json")
    print("=" * 80)

if __name__ == "__main__":
    main()
