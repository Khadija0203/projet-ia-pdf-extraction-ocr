"""
Script principal pour traiter les PDFs de type A
Architecture: Rotation 90° + Extraction texte + Composants
"""

import sys
import json
from pathlib import Path

# Ajouter agents_A au path
sys.path.insert(0, str(Path(__file__).parent / 'agents_A'))

from image_preprocessor import ImagePreprocessorAgent
from text_extractor_tesseract import TextExtractorA
from agents_A.others import extract_components_A

# Importer le détecteur de hachures (EN STAND-BY - DÉVELOPPEMENT)
# sys.path.insert(0, str(Path(__file__).parent / 'agents'))
# from hachure_detector import HachureAnalyzer


class OrchestratorA:
    """Orchestrateur pour PDFs de type A"""
    
    def __init__(self):
        """Initialise les agents"""
        self.preprocessor = ImagePreprocessorAgent()
        self.text_extractor = TextExtractorA()
        # self.hachure_analyzer = HachureAnalyzer()  # EN STAND-BY
    
    def process_document(self, pdf_path, output_dir='output_A'):
        """
        Pipeline complet pour PDF type A
        
        Args:
            pdf_path: Chemin du PDF
            output_dir: Dossier de sortie
            
        Returns:
            Résultats consolidés
        """
        print(" TRAITEMENT PDF TYPE A")
        print(f" Source: {pdf_path}\n")
        
        # Créer les dossiers de sortie
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True, parents=True)
        
        results = {
            'source': pdf_path,
            'type': 'A',
            'pages': []
        }
        
        # ÉTAPE 1: Convertir PDF en images
        print("ÉTAPE 1/3: Conversion PDF → Images")
        
        temp_dir = output_path / 'temp_pages'
        images = self.preprocessor.pdf_to_images(pdf_path, temp_dir)
        
        #print(f"\n {len(images)} page(s) convertie(s)")
        
        # ÉTAPE 2: Pour chaque page - Découper zones + Rotation + Extraction texte
        print("\n" + "=" * 80)
        print("ÉTAPE 2/4: Découpage en zones")
        print("=" * 80)
        
        for i, img_path in enumerate(images):
            page_num = i + 1
            #print(f"\n📄 Page {page_num}:")
            
            # NOUVEAU: Découper l'image en zones
            print(f"\n✂️  Découpage de l'image en zones...")
            zones = self.preprocessor.split_image_into_zones(img_path)
            
            # Sauvegarder les zones
            zones_dir = output_path / 'zones'
            zone_paths = self.preprocessor.save_zones(zones, zones_dir, f'page_{page_num}')
            
            # IMPORTANT: Utiliser la zone centrale (main_drawing) pour l'extraction
            central_zone_path = zone_paths.get('main_drawing')
            if not central_zone_path:
                print("   ⚠️  Zone centrale non trouvée, utilisation de l'image complète")
                central_zone_path = img_path
            
            print(f"   ✅ Zone centrale: {central_zone_path}")
            
            # ÉTAPE 3: Rotation + Extraction texte de la zone centrale
            #print(f"\n🔄 Rotation 90° + Extraction texte (zone centrale uniquement)...")
            extracted_data = self.text_extractor.process_image(central_zone_path, rotate=True)
            
            # Extraire les composants
            #print(f"\n🔧 Extraction des composants...")
            components = extract_components_A(extracted_data)
            
            # Ajouter TAb aux composants
            if 'TAb' in extracted_data and extracted_data['TAb'] is not None:
                components['TAb'] = extracted_data['TAb']
                print(f"   📊 TAb détecté: {extracted_data['TAb']}")
            
            # Détecter les hachures avec Moondream 2 (EN STAND-BY - DÉVELOPPEMENT)
            # print(f"\n🎨 Détection des hachures avec vision LLM...")
            # num_hachures = self.hachure_analyzer.count_hachures(central_zone_path)
            # components['HACHURE'] = num_hachures
            
            # Valeur par défaut temporaire
            num_hachures = 0  # TODO: Réactiver la détection automatique
            components['HACHURE'] = num_hachures
            print(f"\n🎨 Détection des hachures: {num_hachures} (valeur par défaut - détection en développement)")
            
            # Consolider les résultats de la page
            page_results = {
                'page_num': page_num,
                'original_image': img_path,
                'central_zone': central_zone_path,
                'rotated_image': extracted_data['rotated_image'],
                'total_words': extracted_data['total_words'],
                'total_lines': extracted_data['total_lines'],
                'components': components,
                'zone_paths': zone_paths,
                'lines': [{'text': l['text'], 'confidence': l['confidence']} 
                         for l in extracted_data['grouped_lines']]
            }
            
            results['pages'].append(page_results)
            
            # Afficher résumé
            print(f"\n✅ Page {page_num} - Résumé:")
            print(f"   📝 {extracted_data['total_lines']} lignes de texte")
            for comp, count in components.items():
                if count > 0:
                    print(f"   🔧 {comp}: {count}")
        
        # ÉTAPE 3: Sauvegarder les résultats
        print("\n" + "=" * 80)
        print("ÉTAPE 4/4: Sauvegarde des résultats")
        print("=" * 80)
        
        # Sauvegarder results.json (complet)
        results_path = output_path / 'results.json'
        with open(results_path, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2, ensure_ascii=False)
        
        print(f"\n✅ Résultats complets: {results_path}")
        
        # Créer rapport_propre.json
        self._save_clean_report(results, output_path / 'rapport_propre.json')
        
        print("\n" + "=" * 80)
        print("✅ TRAITEMENT TERMINÉ")
        print("=" * 80)
        
        return results
    
    def _save_clean_report(self, results, output_path):
        """
        Crée un rapport propre avec uniquement les composants
        
        Args:
            results: Résultats complets
            output_path: Chemin du fichier de sortie
        """
        clean_report = {
            'source': Path(results['source']).name,
            'type': results['type'],
            'pages': []
        }
        
        for page in results['pages']:
            page_report = {
                'page': page['page_num']
            }
            
            # Ajouter les composants (incluant HACHURE)
            for comp, count in page['components'].items():
                # Remplacer espaces par underscores
                comp_key = comp.replace(' ', '_')
                page_report[comp_key] = count
            
            clean_report['pages'].append(page_report)
        
        # Sauvegarder
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(clean_report, f, indent=2, ensure_ascii=False)
        
        print(f" Rapport propre: {output_path}")
    
    def get_summary(self, results):
        """
        Génère un résumé lisible des résultats
        
        Args:
            results: Résultats du traitement
            
        Returns:
            Dict avec résumé
        """
        summary = {
            'total_pages': len(results['pages']),
            'pages': []
        }
        
        for page in results['pages']:
            page_sum = {
                'page': page['page_num'],
                'total_lines': page['total_lines'],
                'components': page['components']
            }
            summary['pages'].append(page_sum)
        
        return summary


def main():
    # Chemin du PDF à analyser (Type A)
    #pdf_path = r"C:\Users\xadee\OneDrive\Bureau\ESIGELEC\3A\Projet_IA\415W0435-52+A01++OD+20250127.pdf"
    pdf_path = r"C:\Users\xadee\OneDrive\Bureau\ESIGELEC\3A\Projet_IA\415W0435-74+A01++OD+20250220.pdf"

    # Vérifier que le fichier existe
    if not Path(pdf_path).exists():
        print(f"❌ Fichier non trouvé: {pdf_path}")
        return
    
    # Créer l'orchestrateur
    orchestrator = OrchestratorA()
    
    # Traiter le document
    results = orchestrator.process_document(pdf_path, output_dir='output_A')
    
    # Afficher le résumé
    summary = orchestrator.get_summary(results)
    
    print("\n" + "=" * 80)
    print(" RÉSUMÉ FINAL")
    print("=" * 80)
    print(f"\n Pages traitées: {summary['total_pages']}")
    
    for page_sum in summary['pages']:
        print(f"\n PAGE {page_sum['page']}:")
        print(f"    {page_sum['total_lines']} lignes de texte")
        
        if page_sum['components']:
            print("   🔧 Composants:")
            for comp, count in page_sum['components'].items():
                if count > 0:
                    print(f"      • {comp}: {count}")
    
    print("\n" + "=" * 80)
    print("Traitement terminé!")
    print(f" Résultats complets: output_A/results.json")
    print(f" Rapport propre: output_A/rapport_propre.json")
    print("=" * 80)


if __name__ == "__main__":
    main()
