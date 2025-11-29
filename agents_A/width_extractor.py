"""
Agent d'extraction de LARGEUR
Spécialisé dans la détection de la largeur en pivotant l'image de 90°
pour que Pytesseract puisse lire les dimensions verticales
"""

import pytesseract
import cv2
import re
from pathlib import Path

# Configuration du chemin Tesseract pour Windows
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'


class WidthExtractorAgent:
    def __init__(self, config=None):
        """
        Initialise l'agent d'extraction de largeur
        
        Args:
            config: Configuration Pytesseract
        """
        self.config = config or {
            'tesseract_config': '--psm 6 --oem 3',
            'min_dimension': 1,
            'max_dimension': 10000,
        }
        
        # Patterns de recherche pour les dimensions
        self.dimension_patterns = [
            r'(\d+\.?\d*)\s*(mm|cm|m|inch|in|")',
            r'(\d+)\s*/\s*(\d+)\s*(mm|cm|m|inch|in|")?',
            r'\b(\d+\.?\d*)\b',
        ]
    
    def rotate_image(self, image_path, angle=90):
        """
        Pivote l'image pour rendre les dimensions verticales lisibles
        
        Args:
            image_path: Chemin de l'image
            angle: Angle de rotation (90 par défaut)
            
        Returns:
            Chemin de l'image pivotée
        """
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Impossible de charger: {image_path}")
        
        # Pivoter de 90° dans le sens horaire
        if angle == 90:
            rotated = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
        elif angle == -90 or angle == 270:
            rotated = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
        elif angle == 180:
            rotated = cv2.rotate(img, cv2.ROTATE_180)
        else:
            rotated = img
        
        # Sauvegarder l'image pivotée
        rotated_path = str(Path(image_path).parent / f"{Path(image_path).stem}_rotated_90.png")
        cv2.imwrite(rotated_path, rotated)
        
        return rotated_path
    
    def preprocess_for_ocr(self, image_path):
        """
        Prétraite l'image pour optimiser la détection
        """
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Impossible de charger: {image_path}")
        
        # Convertir en niveaux de gris
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Augmenter le contraste
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        
        # Binarisation
        _, binary = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        return binary
    
    def extract_width_dimensions(self, image_path):
        """
        Extrait la largeur en pivotant l'image
        
        Args:
            image_path: Chemin de l'image originale
            
        Returns:
            Liste des largeurs détectées avec confiance
        """
        #print(f"\n📐 Agent LARGEUR - Analyse: {Path(image_path).name}")
        
        # Étape 1: Pivoter l'image de 90°
        #print("   🔄 Rotation de l'image (90°)...")
        rotated_path = self.rotate_image(image_path, angle=90)
        
        # Étape 2: Prétraiter l'image pivotée
        img_preprocessed = self.preprocess_for_ocr(rotated_path)
        
        # Étape 3: OCR sur l'image pivotée
        #print("   📖 Lecture OCR de l'image pivotée...")
        data = pytesseract.image_to_data(
            img_preprocessed,
            config=self.config['tesseract_config'],
            output_type=pytesseract.Output.DICT
        )
        
        # Étape 4: Regrouper par ligne et extraire les dimensions
        lines = {}
        n_boxes = len(data['text'])
        
        for i in range(n_boxes):
            text = data['text'][i].strip()
            conf = int(data['conf'][i])
            
            if not text or conf < 30:
                continue
            
            line_id = f"{data['block_num'][i]}_{data['par_num'][i]}_{data['line_num'][i]}"
            
            if line_id not in lines:
                lines[line_id] = {
                    'text': text,
                    'x': data['left'][i],
                    'y': data['top'][i],
                    'confidence': conf
                }
            else:
                lines[line_id]['text'] += ' ' + text
                lines[line_id]['confidence'] = max(lines[line_id]['confidence'], conf)
        
        # Étape 5: Parser les dimensions de largeur
        width_dimensions = []
        
        for line_data in lines.values():
            text = line_data['text']
            
            for pattern in self.dimension_patterns:
                matches = re.finditer(pattern, text, re.IGNORECASE)
                
                for match in matches:
                    if '/' in match.group(0):  # Fraction
                        num = int(match.group(1))
                        denom = int(match.group(2))
                        value = num / denom
                        unit = match.group(3) if match.lastindex >= 3 else ''
                    else:
                        value = float(match.group(1))
                        unit = match.group(2) if match.lastindex >= 2 else ''
                    
                    # Filtrer les valeurs aberrantes
                    if value < self.config['min_dimension'] or value > self.config['max_dimension']:
                        continue
                    
                    measurement = f"{value}{unit}".strip()
                    
                    width_dimensions.append({
                        'value': measurement,
                        'raw_value': value,
                        'unit': unit,
                        'confidence': line_data['confidence'],
                        'source': 'rotated_image'
                    })
        
        # Trier par confiance
        width_dimensions.sort(key=lambda x: x['confidence'], reverse=True)
        
        # Nettoyer l'image temporaire
        Path(rotated_path).unlink(missing_ok=True)
        
        print(f"   ✓ {len(width_dimensions)} largeur(s) détectée(s)")
        
        return width_dimensions
    
    def get_best_width(self, image_path):
        """
        Retourne la meilleure largeur détectée
        
        Args:
            image_path: Chemin de l'image
            
        Returns:
            Dictionnaire avec la meilleure largeur
        """
        widths = self.extract_width_dimensions(image_path)
        
        if not widths:
            return None
        
        # Retourner la largeur avec la meilleure confiance
        best = widths[0]
        
        print(f"\n   ✅ LARGEUR DÉTECTÉE: {best['value']}")
        print(f"      • Confiance: {best['confidence']}%")
        print(f"      • Valeur numérique: {best['raw_value']}")
        
        return best


#if __name__ == "__main__":
#    # Test de l'agent
#    agent = WidthExtractorAgent()
#    
#    test_image = r"test_output/zones/page_1_main_drawing.png"
#    
#    if Path(test_image).exists():
#        print("\n📐 AGENT EXTRACTION DE LARGEUR")
#        print("=" * 80)
#        
#        # Extraire toutes les largeurs
#        widths = agent.extract_width_dimensions(test_image)
#        
#        print("\n RÉSULTATS:")
#        print(f"\n LARGEURS DÉTECTÉES (top 10):")
#        for i, w in enumerate(widths[:10], 1):
#            print(f"     {i}. {w['value']} (confiance: {w['confidence']}%)")
#        
#        # Meilleure largeur
#        best_width = agent.get_best_width(test_image)
#        
#    else:
#        print(f"❌ Fichier test non trouvé: {test_image}")
#        print("   Exécutez d'abord: python test_1_preprocessor.py")
