"""
Agent pour extraire les quantités de composants spécifiques
Analyse les textes pour trouver les patterns "X COMPOSANT"
"""

import re
from typing import Dict, List, Optional


class ComponentExtractor:
    """Extrait les quantités de composants spécifiques"""
    
    def __init__(self):
        """Initialise l'extracteur avec les composants à chercher"""
        self.components = [
            'GARMENT TAG',
            'FOAM DIVERTER',
            'GROMMET'
        ]
        
        # Pattern pour capturer: "7 X GARMENT TAG 1 INCH"
        # Groupe 1: quantité (7)
        # Groupe 2: composant (GARMENT TAG)
        self.pattern = re.compile(
            r'(\d+)\s*X\s*(' + '|'.join(self.components) + r')',
            re.IGNORECASE
        )
    
    def extract_from_text(self, text: str) -> Optional[Dict[str, int]]:
        """
        Extrait la quantité d'un composant depuis un texte
        
        Args:
            text: Texte à analyser (ex: "7 X GARMENT TAG 1 INCH")
            
        Returns:
            Dict avec composant et quantité, ou None si rien trouvé
            Exemple: {'component': 'GARMENT TAG', 'quantity': 7}
        """
        match = self.pattern.search(text)
        if match:
            quantity = int(match.group(1))
            component = match.group(2).strip().upper()
            return {
                'component': component,
                'quantity': quantity,
                'raw_text': text
            }
        return None
    
    def extract_from_text_list(self, text_list: List[Dict[str, any]]) -> Dict[str, int]:
        """
        Extrait toutes les quantités depuis une liste de textes
        
        Args:
            text_list: Liste de dicts avec 'text' et 'confidence'
                      Exemple: [{"text": "7 X GARMENT TAG 1 INCH", "confidence": 96}, ...]
        
        Returns:
            Dict avec les composants et leurs quantités
            Exemple: {'GARMENT TAG': 7, 'GROMMET': 3, 'FOAM DIVERTER': 6}
        """
        results = {}
        
        for item in text_list:
            text = item.get('text', '')
            extracted = self.extract_from_text(text)
            
            if extracted:
                component = extracted['component']
                quantity = extracted['quantity']
                
                # Si le composant existe déjà, prendre la valeur maximale
                # (au cas où il y aurait plusieurs détections)
                if component in results:
                    results[component] = max(results[component], quantity)
                else:
                    results[component] = quantity
                
                print(f"   ✅ Trouvé: {quantity} × {component}")
        
        return results
    
    def extract_all_components(self, dimensions_data: Dict) -> Dict[str, any]:
        """
        Extrait tous les composants depuis les données de dimensions
        
        Args:
            dimensions_data: Dict contenant 'texte_zone_dessin'
        
        Returns:
            Dict avec les quantités de chaque composant
        """
        print("\n🔧 Extraction des composants...")
        
        text_list = dimensions_data.get('texte_zone_dessin', [])
        components = self.extract_from_text_list(text_list)
        
        # Ajouter les composants manquants avec valeur 0
        result = {
            'GARMENT TAG': components.get('GARMENT TAG', 0),
            'FOAM DIVERTER': components.get('FOAM DIVERTER', 0),
            'GROMMET': components.get('GROMMET', 0)
        }
        
        print(f"   📊 Résumé: {sum(result.values())} composants trouvés")
        
        return result


def calcul_welding_perimeter(longueur: float, largeur: float) -> float:
    """
    Calcule le périmètre de soudure (welding perimeter)
    
    Le périmètre de soudure correspond au périmètre du rectangle formé 
    par la longueur et la largeur de la pièce.
    
    
    Args:
        longueur: Longueur de la pièce (en mm ou autre unité)
        largeur: Largeur de la pièce (même unité que longueur)
    
    Returns:
        Périmètre total en mm (ou unité donnée)
    """
    if longueur <= 0 or largeur <= 0:
        raise ValueError("La longueur et la largeur doivent être positives")
    
    perimeter = 2 * (longueur + largeur)
    return perimeter

def extract_components(dimensions_data: Dict) -> Dict[str, int]:
    """
    Fonction utilitaire pour extraire les composants
    
    Args:
        dimensions_data: Données des dimensions avec texte_zone_dessin
    
    Returns:
        Dict avec les quantités par composant
    """
    extractor = ComponentExtractor()
    return extractor.extract_all_components(dimensions_data)


# Test unitaire
if __name__ == "__main__":
    # Données de test
    test_data = {
        'texte_zone_dessin': [
            {"text": "7 X GARMENT TAG 1 INCH", "confidence": 96},
            {"text": "6 X FOAM DIVERTER / WASSERABLEITER", "confidence": 96},
            {"text": "3 X GROMMET 0,5 INCH", "confidence": 96},
            {"text": "DETAIL 220", "confidence": 96},
        ]
    }
    
    print("=== TEST EXTRACTION COMPOSANTS ===\n")
    results = extract_components(test_data)
    
    print("\n=== RÉSULTATS ===")
    for component, quantity in results.items():
        print(f"{component}: {quantity}")
