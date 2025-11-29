"""
Agent pour extraire les quantités de composants spécifiques - Type A
Analyse les textes pour compter les occurrences de composants
"""

import re
from typing import Dict, List
from collections import Counter


class ComponentExtractorA:
    """Extrait les quantités de composants pour PDF type A"""
    
    def __init__(self):
        """Initialise l'extracteur avec les composants à chercher"""
        self.components = [
            'STR',      # Straps
            'PART',     # Parts
        ]
    
    def count_component_occurrences(self, lines: List[Dict[str, any]], component: str) -> int:
        """
        Compte le nombre de fois qu'un composant apparaît dans les lignes
        
        Args:
            lines: Liste de dicts avec 'text' et 'confidence'
            component: Nom du composant à chercher (ex: 'STR')
            
        Returns:
            Nombre d'occurrences
        """
        count = 0
        
        for line in lines:
            text = line.get('text', '')
            # Compter toutes les occurrences du composant dans la ligne
            # Utiliser word boundary pour éviter les faux positifs
            pattern = r'\b' + re.escape(component) + r'\b'
            matches = re.findall(pattern, text, re.IGNORECASE)
            count += len(matches)
        
        return count
    
    def extract_all_components(self, extracted_data: Dict) -> Dict[str, int]:
        """
        Extrait tous les composants depuis les données extraites
        
        Args:
            extracted_data: Dict contenant 'grouped_lines' ou 'lines'
        
        Returns:
            Dict avec les quantités de chaque composant
        """
        print("\n🔧 Extraction des composants (Type A)...")
        
        # Chercher 'grouped_lines' d'abord, puis 'lines' en fallback
        lines = extracted_data.get('grouped_lines', extracted_data.get('lines', []))
        
        results = {}
        
        # Traitement spécial pour STR : compter STR et STA séparément, puis les combiner
        str_count = self.count_component_occurrences(lines, 'STR')
        sta_count = self.count_component_occurrences(lines, 'STA')
        
        # STR = somme de STR + STA (car STA est une mauvaise lecture de STR)
        results['STR'] = str_count + sta_count
        
        if results['STR'] > 0:
            print(f"   ✅ STR: {results['STR']} occurrence(s) (STR:{str_count} + STA:{sta_count})")
        
        # Compter les autres composants normalement
        for component in self.components:
            if component == 'STR':
                continue  # Déjà traité ci-dessus
            count = self.count_component_occurrences(lines, component)
            results[component] = count
            if count > 0:
                print(f"   ✅ {component}: {count} occurrence(s)")
        
        total = sum([results['STR'], results.get('PART', 0)])  # Total significatif
        print(f"   📊 Total composants: {total}")
        
        return results
    
    def get_component_details(self, lines: List[Dict[str, any]], component: str) -> List[Dict]:
        """
        Obtient les détails des lignes contenant un composant spécifique
        
        Args:
            lines: Liste de dicts avec 'text' et 'confidence'
            component: Nom du composant
            
        Returns:
            Liste des lignes contenant le composant avec leur confiance
        """
        details = []
        
        for i, line in enumerate(lines):
            text = line.get('text', '')
            confidence = line.get('confidence', 0)
            
            pattern = r'\b' + re.escape(component) + r'\b'
            if re.search(pattern, text, re.IGNORECASE):
                details.append({
                    'line_number': i + 1,
                    'text': text,
                    'confidence': confidence
                })
        
        return details


def extract_components_A(extracted_data: Dict) -> Dict[str, int]:
    """
    Fonction utilitaire pour extraire les composants (Type A)
    
    Args:
        extracted_data: Données extraites avec 'lines'
    
    Returns:
        Dict avec les quantités par composant
    """
    extractor = ComponentExtractorA()
    return extractor.extract_all_components(extracted_data)


# Test unitaire
if __name__ == "__main__":
    import json
    from pathlib import Path
    
    print("=== TEST EXTRACTION COMPOSANTS TYPE A ===\n")
    
    # Charger les données extraites
    json_path = Path("../test_output_A/extracted_texts.json")
    
    if not json_path.exists():
        print(f"❌ Fichier non trouvé: {json_path}")
        print("   Exécutez d'abord: python test_A_extraction.py")
    else:
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Extraire les composants
        results = extract_components_A(data)
        
        print("\n" + "=" * 80)
        print("📊 RÉSULTATS")
        print("=" * 80)
        
        for component, count in results.items():
            print(f"{component}: {count}")
        
        # Afficher les détails pour STR
        print("\n" + "=" * 80)
        print("📋 DÉTAILS STR")
        print("=" * 80)
        
        extractor = ComponentExtractorA()
        str_details = extractor.get_component_details(data['lines'], 'STR')
        
        for detail in str_details:
            print(f"Ligne {detail['line_number']}: {detail['text']} (conf: {detail['confidence']}%)")
