"""
Orchestrateur multi-agents
Coordonne les 3 agents pour une extraction complète:
1. ImagePreprocessorAgent: Découpe l'image
2. DimensionExtractorAgent: Extrait les dimensions (Pytesseract)
3. TextExtractorAgent: Extrait le texte général (PaddleOCR)
"""

from pathlib import Path
import json
import sys

# Ajouter le dossier parent au path pour les imports
sys.path.insert(0, str(Path(__file__).parent))

from image_preprocessor import ImagePreprocessorAgent
from dimension_extractor import DimensionExtractorAgent
from text_extractor import TextExtractorAgent
from width_extractor import WidthExtractorAgent
from others import extract_components, calcul_welding_perimeter


class OrchestratorAgent:
    def __init__(self, config=None):
        """
        Initialise l'orchestrateur avec les 3 agents
        
        Args:
            config: Configuration globale
        """
        self.config = config or {}
        
        # Initialiser les agents
        self.preprocessor = ImagePreprocessorAgent(self.config.get('preprocessor'))
        self.dimension_extractor = DimensionExtractorAgent(self.config.get('dimension'))
        self.width_extractor = WidthExtractorAgent(self.config.get('dimension'))  # Nouvel agent
        self.text_extractor = TextExtractorAgent(self.config.get('text'))
    
    def process_document(self, pdf_path, output_dir='output'):
        """
        Pipeline complet de traitement
        
        Args:
            pdf_path: Chemin du PDF
            output_dir: Dossier de sortie
            
        Returns:
            Résultats consolidés
        """

        
        results = {
            'source': pdf_path,
            'pages': []
        }
        
        # ÉTAPE 1: Prétraitement et découpage
        
        zones_dir = Path(output_dir) / 'zones'
        pages_data = self.preprocessor.process_pdf(pdf_path, zones_dir)
        
        # ÉTAPE 2 & 3: Extraction pour chaque page
        for page_data in pages_data:
            page_num = page_data['page_num']
            zone_paths = page_data['zone_paths']
            
            # ÉTAPE 2: Extraction de dimensions (Pytesseract)
            
            dimensions = {}
            all_text_from_drawing = []
            
            # Traiter uniquement main_drawing (pas auto)
            for zone_name, zone_path in zone_paths.items():
                if 'main_drawing' in zone_name and 'auto' not in zone_name:
                    print(f"\n🔍 Analyse: {zone_name}")
                    
                    # Extraire les dimensions normales (longueur)
                    dims = self.dimension_extractor.extract_dimensions(zone_path)
                    
                    # Extraire la LARGEUR avec l'agent spécialisé
                    best_width = self.width_extractor.get_best_width(zone_path)
                    
                    # Extraire aussi tout le texte de la zone de dessin
                    text_boxes = self.dimension_extractor.extract_text_with_boxes(zone_path)
                    all_text_from_drawing = text_boxes
                    
                    # Calculer la LONGUEUR (plus grande dimension horizontale)
                    sorted_dims = sorted(dims['horizontal'], key=lambda x: x['raw_value'], reverse=True) if dims['horizontal'] else []
                    longueur = sorted_dims[0] if sorted_dims else None
                    
                    # Extraire TAb (valeur la plus à droite après rotation)
                    tab_value = self.dimension_extractor.extract_rightmost_value(zone_path)
                    
                    dimensions = {
                        'longueur': longueur['value'] if longueur else None,
                        'longueur_confiance': longueur['confidence'] if longueur else None,
                        'largeur': best_width['value'] if best_width else None,
                        'largeur_confiance': best_width['confidence'] if best_width else None,
                        'TAb': tab_value,
                        'toutes_dimensions': [d['value'] for d in dims['all'][:10]],
                        'texte_zone_dessin': [{'text': t['text'], 'confidence': t['confidence']} for t in all_text_from_drawing]
                    }
                    
                    # Extraire les composants (GARMENT TAG, FOAM DIVERTER, etc.)
                    components = extract_components(dimensions)
                    dimensions['composants'] = components
                    
                    if longueur:
                        print(f"  LONGUEUR: {longueur['value']} (conf: {longueur['confidence']}%)")
                    if best_width:
                        print(f"  LARGEUR: {best_width['value']} (conf: {best_width['confidence']}%)")
                    #print(f"  📋 {len(all_text_from_drawing)} ligne(s) de texte extraites")
            
            # ÉTAPE 3: Extraction de texte (PaddleOCR)
            text_info = {}
            for zone_name, zone_path in zone_paths.items():
                if any(z in zone_name for z in ['header', 'legend', 'footer']):
                    zone_type = zone_name.split('_')[-1]
                    print(f"\n Analyse: {zone_type}")
                    result = self.text_extractor.process_zone(zone_path, zone_type)
                    text_info[zone_type] = result
                    
                    if result.get('metadata'):
                        print(f"  {len(result['metadata'])} métadonnée(s)")
                    if result.get('annotations'):
                        print(f"  {len(result['annotations'])} annotation(s)")
            
            # Consolider les résultats
            page_results = {
                'page_num': page_num,
                'dimensions': dimensions,
                'text_info': text_info,
                'zone_paths': zone_paths
            }
            
            results['pages'].append(page_results)
            
            # Afficher le résumé de la page
            self._print_page_summary(page_results)
        
        # Sauvegarder les résultats
        output_path = Path(output_dir) / 'results.json'
        self._save_results(results, output_path)
        
        # Générer le rapport propre
        clean_report_path = Path(output_dir) / 'rapport_propre.json'
        self._generate_clean_report(results, clean_report_path)
        
        print(f" Résultats complets: {output_path}")
        print(f" Rapport propre: {clean_report_path}")
        
        return results
    
    def _print_page_summary(self, page_results):
        """Affiche un résumé des résultats d'une page"""
        print("\n" + "─" * 80)
        print(f"📊 RÉSUMÉ PAGE {page_results['page_num']}")
        print("─" * 80)
        
        # Dimensions
        dims = page_results['dimensions']
        print("\n📏 DIMENSIONS DÉTECTÉES:")
        
        if dims.get('longueur'):
            print(f"  LONGUEUR: {dims['longueur']} (confiance: {dims.get('longueur_confiance', 0)}%)")
        
        if dims.get('largeur'):
            print(f"  LARGEUR: {dims['largeur']} (confiance: {dims.get('largeur_confiance', 0)}%)")
        
        if dims.get('texte_zone_dessin'):
            print(f"  {len(dims['texte_zone_dessin'])} ligne(s) de texte du dessin")
        
        # Métadonnées
        print("\n INFORMATIONS TEXTUELLES:")
        for zone_name, text_data in page_results['text_info'].items():
            if text_data.get('metadata'):
                print(f"\n  Zone {zone_name}:")
                for key, value in text_data['metadata'].items():
                    print(f"    • {key}: {value}")
    
    def _save_results(self, results, output_path):
        """Sauvegarde les résultats en JSON"""
        # Convertir les numpy arrays en listes pour JSON
        def convert_to_serializable(obj):
            if hasattr(obj, 'tolist'):
                return obj.tolist()
            elif isinstance(obj, dict):
                return {k: convert_to_serializable(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_to_serializable(item) for item in obj]
            else:
                return obj
        
        serializable_results = convert_to_serializable(results)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(serializable_results, f, indent=2, ensure_ascii=False)
    
    def _generate_clean_report(self, results, output_path):
        """
        Génère un rapport propre avec uniquement les infos essentielles
        
        Args:
            results: Résultats complets
            output_path: Chemin du fichier rapport_propre.json
        """
        clean_report = {
            'source': Path(results['source']).name,
            'pages': []
        }
        
        for page in results['pages']:
            dims = page['dimensions']
            
            # Nettoyer les valeurs (enlever les lettres parasites)
            longueur = dims.get('longueur', 'N/A')
            largeur = dims.get('largeur', 'N/A')
            
            if longueur and longueur != 'N/A':
                longueur = ''.join(c for c in str(longueur) if c.isdigit() or c == '.')
            if largeur and largeur != 'N/A':
                largeur = ''.join(c for c in str(largeur) if c.isdigit() or c == '.')
            
            # Extraire les composants
            components = dims.get('composants', {})
            
            # Récupérer TAb
            tab_value = dims.get('TAb')
            
            # Calculer le périmètre de soudure si longueur et largeur disponibles
            welding_perimeter = None
            try:
                if longueur and longueur != 'N/A' and largeur and largeur != 'N/A':
                    longueur_num = float(longueur)
                    largeur_num = float(largeur)
                    welding_perimeter = calcul_welding_perimeter(longueur_num, largeur_num)
            except (ValueError, TypeError):
                welding_perimeter = None
            
            page_clean = {
                'page': page['page_num'],
                'longueur': longueur,
                'largeur': largeur,
                'welding_perimeter': welding_perimeter,
                'TAb': tab_value,
                'GARMENT_TAG': components.get('GARMENT TAG', 0),
                'FOAM_DIVERTER': components.get('FOAM DIVERTER', 0),
                'GROMMET': components.get('GROMMET', 0)
            }
            
            clean_report['pages'].append(page_clean)
        
        # Sauvegarder
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(clean_report, f, indent=2, ensure_ascii=False)
        
        # Afficher le rapport propre
        print("\n" + "=" * 80)
        print("📄 RAPPORT PROPRE")
        print("=" * 80)
        for page in clean_report['pages']:
            print(f"\nPAGE {page['page']}:")
            print(f"  Longueur: {page['longueur']}")
            print(f"  Largeur: {page['largeur']}")
            if page.get('welding_perimeter'):
                print(f"  Périmètre de soudure: {page['welding_perimeter']}")
            if page.get('TAb') is not None:
                print(f"  TAb: {page['TAb']}")
            print(f"  GARMENT TAG: {page['GARMENT_TAG']}")
            print(f"  FOAM DIVERTER: {page['FOAM_DIVERTER']}")
            print(f"  GROMMET: {page['GROMMET']}")
    
    def get_summary(self, results):
        """
        Génère un résumé structuré des résultats
        
        Args:
            results: Résultats du traitement
            
        Returns:
            Dictionnaire résumé
        """
        summary = {
            'source_pdf': results['source'],
            'total_pages': len(results['pages']),
            'pages': []
        }
        
        for page in results['pages']:
            page_num = page['page_num']
            dims = page['dimensions']
            
            page_summary = {
                'page': page_num,
                'longueur': dims.get('longueur'),
                'largeur': dims.get('largeur'),
                'metadata': {},
                'annotations_count': 0
            }
            
            # Collecter les métadonnées
            for zone_name, text_data in page['text_info'].items():
                if text_data.get('metadata'):
                    page_summary['metadata'].update(text_data['metadata'])
                if text_data.get('annotations'):
                    page_summary['annotations_count'] += len(text_data['annotations'])
            
            summary['pages'].append(page_summary)
        
        return summary


#if __name__ == "__main__":
#    # Test de l'orchestrateur
#    orchestrator = OrchestratorAgent()
#    
#    pdf_path = r"C:\Users\xadee\OneDrive\Bureau\ESIGELEC\3A\Projet_IA\415W0435-74+P02++OD+20250220.pdf"
#    
#    # Traiter le document
#    results = orchestrator.process_document(pdf_path, output_dir='output')
#    
#    # Afficher le résumé final
#    summary = orchestrator.get_summary(results)
#    
#    print("\n" + "=" * 80)
#    print("📋 RÉSUMÉ FINAL")
#    print("=" * 80)
#    print(f"\n📄 Pages traitées: {summary['total_pages']}")
#    
#    print("\n📏 DIMENSIONS:")
#    for key, value in summary['dimensions_found'].items():
#        print(f"   • {key}: {value}")
#    
#    print("\n📝 MÉTADONNÉES:")
#    for key, value in summary['metadata_found'].items():
#        print(f"   • {key}: {value}")
#