"""
Agent d'extraction de texte général
Utilise Pytesseract pour extraire le texte des légendes, 
annotations et informations complémentaires
(Anciennement PaddleOCR - commenté pour performance)
"""

# ANCIEN CODE PADDLEOCR (EN STAND-BY - TROP LENT)
# from paddleocr import PaddleOCR

# NOUVEAU CODE PYTESSERACT (PLUS RAPIDE)
import pytesseract
from PIL import Image
import cv2
import numpy as np
from pathlib import Path
import re


class TextExtractorAgent:
    def __init__(self, config=None):
        """
        Initialise l'agent d'extraction de texte
        
        Args:
            config: Configuration Tesseract
        """
        # ANCIEN CODE PADDLEOCR (COMMENTÉ)
        # self.config = config or {
        #     'lang': 'en',
        #     'use_angle_cls': True
        # }
        # ocr_config = self.config.copy()
        # if 'max_side_len' not in ocr_config:
        #     ocr_config['det_limit_side_len'] = 10000
        # self.ocr = PaddleOCR(**ocr_config)
        
        # NOUVEAU CODE PYTESSERACT
        self.config = config or {
            'lang': 'eng',
            'config': '--psm 6'  # Assume a single uniform block of text
        }
        
        # Patterns pour extraire des informations spécifiques
        self.patterns = {
            'reference': r'(?:REF|Reference|Ref\.?)\s*:?\s*([A-Z0-9\-]+)',
            'material': r'(?:Material|Mat\.?|Matériau)\s*:?\s*([\w\s]+)',
            'scale': r'(?:Scale|Échelle)\s*:?\s*(1\s*:\s*\d+)',
            'date': r'(?:Date)\s*:?\s*(\d{2}[/-]\d{2}[/-]\d{4})',
            'drawing_number': r'(?:Drawing|Plan|DWG)\s*(?:No\.?|N°)?\s*:?\s*([A-Z0-9\-]+)',
        }
    
    def extract_text(self, image_path):
        """
        Extrait tout le texte d'une image avec Pytesseract
        
        Args:
            image_path: Chemin de l'image
            
        Returns:
            Liste de dictionnaires {text, bbox, confidence}
        """
        # ANCIEN CODE PADDLEOCR (COMMENTÉ - TROP LENT)
        # result = self.ocr.ocr(image_path)
        # if not result or not result[0]:
        #     return []
        # extracted = []
        # for line in result[0]:
        #     ...
        
        # NOUVEAU CODE PYTESSERACT (PLUS RAPIDE)
        try:
            # Charger l'image
            img = cv2.imread(str(image_path))
            if img is None:
                # Essayer avec PIL si OpenCV échoue
                img = np.array(Image.open(image_path))
            
            # Convertir en niveaux de gris
            if len(img.shape) == 3:
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            else:
                gray = img
            
            # Améliorer le contraste
            gray = cv2.equalizeHist(gray)
            
            # Extraire avec Tesseract (mode détaillé avec positions)
            data = pytesseract.image_to_data(gray, 
                                            lang=self.config.get('lang', 'eng'),
                                            config=self.config.get('config', '--psm 6'),
                                            output_type=pytesseract.Output.DICT)
            
            extracted = []
            n_boxes = len(data['text'])
            
            for i in range(n_boxes):
                text = data['text'][i].strip()
                conf = int(data['conf'][i])
                
                # Filtrer le texte vide et les faibles confidences
                if text and conf > 0:
                    x, y, w, h = data['left'][i], data['top'][i], data['width'][i], data['height'][i]
                    
                    # Format compatible avec l'ancien code (bbox en 4 points)
                    bbox = [
                        [x, y],           # Top-left
                        [x + w, y],       # Top-right
                        [x + w, y + h],   # Bottom-right
                        [x, y + h]        # Bottom-left
                    ]
                    
                    extracted.append({
                        'text': text,
                        'bbox': bbox,
                        'confidence': conf / 100.0,  # Normaliser 0-1
                        'x': float(x),
                        'y': float(y),
                    })
            
            return extracted
            
        except Exception as e:
            print(f"   ⚠️ Erreur extraction texte: {e}")
            return []
    
    def extract_metadata(self, text_list):
        """
        Extrait les métadonnées structurées du texte
        
        Args:
            text_list: Liste de dictionnaires avec 'text'
            
        Returns:
            Dictionnaire des métadonnées trouvées
        """
        metadata = {}
        
        # Concaténer tout le texte pour la recherche
        all_text = ' '.join([item['text'] for item in text_list])
        
        # Chercher chaque pattern
        for key, pattern in self.patterns.items():
            match = re.search(pattern, all_text, re.IGNORECASE)
            if match:
                metadata[key] = match.group(1).strip()
        
        return metadata
    
    def extract_annotations(self, text_list):
        """
        Extrait les annotations et notes du texte
        
        Args:
            text_list: Liste de dictionnaires avec texte et position
            
        Returns:
            Liste d'annotations triées
        """
        annotations = []
        
        for item in text_list:
            text = item['text'].strip()
            
            # Filtrer le texte significatif (au moins 3 caractères)
            if len(text) >= 3:
                annotations.append({
                    'text': text,
                    'position': (item['x'], item['y']),
                    'confidence': item['confidence']
                })
        
        # Trier par position (haut → bas, gauche → droite)
        annotations.sort(key=lambda x: (x['position'][1], x['position'][0]))
        
        return annotations
    
    def process_zone(self, image_path, zone_name):
        """
        Traite une zone spécifique
        
        Args:
            image_path: Chemin de l'image
            zone_name: Nom de la zone (header, legend, etc.)
            
        Returns:
            Résultats d'extraction pour cette zone
        """
        print(f"\n📝 Analyse: {Path(image_path).name}")
        
        # Extraire le texte
        text_list = self.extract_text(image_path)
        print(f"   ✓ {len(text_list)} ligne(s) de texte détectée(s)")
        
        # Extraire les métadonnées
        metadata = self.extract_metadata(text_list)
        
        # Extraire les annotations
        annotations = self.extract_annotations(text_list)
        
        return {
            'zone': zone_name,
            'raw_text': text_list,
            'metadata': metadata,
            'annotations': annotations
        }
    
    def process_zones(self, zone_paths):
        """
        Traite toutes les zones
        
        Args:
            zone_paths: Dictionnaire {zone_name: path}
            
        Returns:
            Résultats pour chaque zone
        """
        results = {}
        
        # Zones prioritaires pour l'extraction de texte
        priority_zones = ['header', 'legend', 'footer']
        
        for zone_name, path in zone_paths.items():
            if any(pz in zone_name for pz in priority_zones):
                results[zone_name] = self.process_zone(path, zone_name)
        
        return results


if __name__ == "__main__":
    # Test de l'agent
    agent = TextExtractorAgent()
    
    # Exemple avec une zone de légende
    test_image = r"output/zones/page_1_legend.png"
    
    if Path(test_image).exists():
        print("\n📄 AGENT EXTRACTION DE TEXTE")
        print("=" * 80)
        
        result = agent.process_zone(test_image, 'legend')
        
        print("\n📊 RÉSULTATS:")
        
        if result['metadata']:
            print("\n  ℹ️  MÉTADONNÉES:")
            for key, value in result['metadata'].items():
                print(f"     • {key}: {value}")
        
        if result['annotations']:
            print(f"\n  📝 ANNOTATIONS ({len(result['annotations'])}):")
            for ann in result['annotations'][:10]:  # Limiter à 10
                print(f"     • {ann['text']} (conf: {ann['confidence']:.2f})")
        
        if not result['metadata'] and not result['annotations']:
            print("\n  ⚠️  Aucune information extraite")
    else:
        print(f"❌ Fichier test non trouvé: {test_image}")
        print("   Exécutez d'abord image_preprocessor.py")
