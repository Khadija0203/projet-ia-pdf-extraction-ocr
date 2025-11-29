"""
Agent d'extraction de dimensions
Utilise Pytesseract pour détecter les dimensions dans les zones de dessin technique
"""

import pytesseract
import cv2
import re
from pathlib import Path

# Configuration du chemin Tesseract pour Windows
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'


class DimensionExtractorAgent:
    def __init__(self, config=None):
        """
        Initialise l'agent d'extraction de dimensions
        
        Args:
            config: Configuration Pytesseract
        """
        self.config = config or {
            'tesseract_config': '--psm 6 --oem 3',  # PSM 6 = bloc uniforme de texte
            'min_dimension': 1,
            'max_dimension': 10000,
        }
        
        # Patterns de recherche pour les dimensions
        self.dimension_patterns = [
            # Avec unités
            r'(\d+\.?\d*)\s*(mm|cm|m|inch|in|")',
            # Fractions
            r'(\d+)\s*/\s*(\d+)\s*(mm|cm|m|inch|in|")?',
            # Nombres seuls (contextualisés par position)
            r'\b(\d+\.?\d*)\b',
        ]
    
    def preprocess_for_ocr(self, image_path):
        """
        Prétraite l'image pour optimiser la détection de dimensions
        
        Args:
            image_path: Chemin de l'image
            
        Returns:
            Image prétraitée (numpy array)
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
    
    def extract_text_with_boxes(self, image_path):
        """
        Extrait le texte avec les coordonnées des boîtes englobantes
        
        Args:
            image_path: Chemin de l'image
            
        Returns:
            Liste de dictionnaires {text, x, y, w, h, confidence}
        """
        img = self.preprocess_for_ocr(image_path)
        
        # Utiliser pytesseract pour obtenir les détails PAR LIGNE (level 3 ou 4)
        # level 2 = paragraph, 3 = line, 4 = word
        data = pytesseract.image_to_data(
            img, 
            config=self.config['tesseract_config'] + ' --psm 6',
            output_type=pytesseract.Output.DICT
        )
        
        # Regrouper par ligne (level 3) au lieu de par mot
        lines = {}
        n_boxes = len(data['text'])
        
        for i in range(n_boxes):
            text = data['text'][i].strip()
            conf = int(data['conf'][i])
            level = data['level'][i]
            
            # Filtrer les résultats vides ou de faible confiance
            if not text or conf < 30:
                continue
            
            # Identifier la ligne (par block_num, par_num, line_num)
            line_id = f"{data['block_num'][i]}_{data['par_num'][i]}_{data['line_num'][i]}"
            
            # Regrouper les mots de la même ligne
            if line_id not in lines:
                lines[line_id] = {
                    'text': text,
                    'x': data['left'][i],
                    'y': data['top'][i],
                    'w': data['width'][i],
                    'h': data['height'][i],
                    'confidence': conf,
                    'x_max': data['left'][i] + data['width'][i],
                    'y_max': data['top'][i] + data['height'][i]
                }
            else:
                # Fusionner le texte et étendre la bounding box
                lines[line_id]['text'] += ' ' + text
                lines[line_id]['x'] = min(lines[line_id]['x'], data['left'][i])
                lines[line_id]['y'] = min(lines[line_id]['y'], data['top'][i])
                lines[line_id]['x_max'] = max(lines[line_id]['x_max'], data['left'][i] + data['width'][i])
                lines[line_id]['y_max'] = max(lines[line_id]['y_max'], data['top'][i] + data['height'][i])
                lines[line_id]['confidence'] = max(lines[line_id]['confidence'], conf)
        
        # Recalculer w et h pour chaque ligne
        results = []
        for line_data in lines.values():
            line_data['w'] = line_data['x_max'] - line_data['x']
            line_data['h'] = line_data['y_max'] - line_data['y']
            del line_data['x_max']
            del line_data['y_max']
            results.append(line_data)
        
        # Trier par position (haut → bas, gauche → droite)
        results.sort(key=lambda x: (x['y'], x['x']))
        
        return results
    
    def parse_dimensions(self, text_boxes):
        """
        Parse les dimensions à partir des textes détectés
        
        Args:
            text_boxes: Liste de dictionnaires avec texte et position
            
        Returns:
            Dictionnaire des dimensions trouvées
        """
        dimensions = {
            'horizontal': [],  # Largeur
            'vertical': [],    # Longueur/Hauteur
            'all': []
        }
        
        for box in text_boxes:
            text = box['text']
            
            # Chercher des dimensions dans le texte
            for pattern in self.dimension_patterns:
                matches = re.finditer(pattern, text, re.IGNORECASE)
                
                for match in matches:
                    # Extraire la valeur et l'unité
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
                    
                    # Déterminer l'orientation basée sur la position du texte
                    # Si la boîte est plus large que haute → horizontal
                    # Si la boîte est plus haute que large → vertical
                    orientation = 'ambiguous'
                    if box['w'] > box['h'] * 1.2:
                        orientation = 'horizontal'
                        dimensions['horizontal'].append({
                            'value': measurement,
                            'raw_value': value,
                            'unit': unit,
                            'position': (box['x'], box['y']),
                            'confidence': box['confidence'],
                            'orientation': orientation
                        })
                    elif box['h'] > box['w'] * 1.2:
                        orientation = 'vertical'
                        dimensions['vertical'].append({
                            'value': measurement,
                            'raw_value': value,
                            'unit': unit,
                            'position': (box['x'], box['y']),
                            'confidence': box['confidence'],
                            'orientation': orientation
                        })
                    
                    dimensions['all'].append({
                        'value': measurement,
                        'raw_value': value,
                        'unit': unit,
                        'position': (box['x'], box['y']),
                        'confidence': box['confidence'],
                        'orientation': orientation
                    })
        
        # Trier par confiance
        dimensions['horizontal'].sort(key=lambda x: x['confidence'], reverse=True)
        dimensions['vertical'].sort(key=lambda x: x['confidence'], reverse=True)
        dimensions['all'].sort(key=lambda x: x['confidence'], reverse=True)
        
        return dimensions
    
    def extract_rightmost_value(self, image_path):
        """
        Extrait la valeur TAb (dimension verticale qui devient horizontale après rotation 90°)
        Pour les fichiers Type P - cherche parmi les NOMBRES VALIDES celui le plus à droite
        
        Args:
            image_path: Chemin de l'image
            
        Returns:
            Valeur TAb (nombre) ou None
        """
        # Charger et faire pivoter l'image de 90°
        img = cv2.imread(image_path)
        if img is None:
            return None
        
        # Rotation 90° horaire
        rotated = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
        
        # Sauvegarder temporairement
        temp_path = Path(image_path).parent / f"{Path(image_path).stem}_temp_rotated.png"
        cv2.imwrite(str(temp_path), rotated)
        
        # Extraire les boîtes de texte sur l'image pivotée
        text_boxes = self.extract_text_with_boxes(str(temp_path))
        
        # Supprimer le fichier temporaire
        temp_path.unlink(missing_ok=True)
        
        if not text_boxes:
            return None
        
        # ÉTAPE 1: Filtrer uniquement les boîtes contenant des NOMBRES VALIDES
        valid_numbers = []
        for box in text_boxes:
            text = box['text'].strip()
            # Parser avec les patterns de dimensions
            for pattern in self.dimension_patterns:
                matches = re.finditer(pattern, text)
                for match in matches:
                    try:
                        value = float(match.group(1))
                        # Exclure les valeurs trop petites (probablement pas des dimensions principales)
                        if value >= 10:  # TAb devrait être >= 10 (ex: 229)
                            valid_numbers.append({
                                'value': value,
                                'x': box['x'],
                                'w': box['w'],
                                'confidence': box['confidence'],
                                'text': text
                            })
                    except:
                        continue
        
        # AFFICHER TOUS LES NOMBRES VALIDES TROUVÉS
        print(f"\n   🔍 DEBUG TAb - Nombres valides trouvés après rotation (≥10):")
        if valid_numbers:
            for i, num in enumerate(sorted(valid_numbers, key=lambda n: n['x']), 1):
                print(f"      {i}. Valeur: {num['value']}, Position X: {num['x']}, Confiance: {num['confidence']}%, Texte: '{num['text']}'")
        else:
            print(f"      ⚠️ Aucun nombre valide trouvé!")
        
        if not valid_numbers:
            print(f"   ⚠️ TAb: Aucun nombre valide trouvé après rotation")
            return None
        
        # ÉTAPE 2: Trouver le nombre le plus à DROITE (x maximum)
        # Après rotation 90° horaire, TAb (229) se retrouve à l'extrémité droite
        rightmost = max(valid_numbers, key=lambda n: n['x'])
        
        print(f"   📊 TAb extrait: {rightmost['value']} (confiance: {rightmost['confidence']}%, texte: '{rightmost['text']}')")
        return rightmost['value']
    
    def extract_dimensions(self, image_path):
        """
        Pipeline d'extraction de la LONGUEUR (plus grande dimension horizontale)
        Lit l'image SANS rotation pour trouver les dimensions horizontales du dessin
        
        Args:
            image_path: Chemin de l'image
            
        Returns:
            Dictionnaire avec la longueur (plus grande valeur trouvée)
        """
        #print(f"\n Analyse LONGUEUR: {Path(image_path).name}")
        
        # Charger l'image
        img = cv2.imread(image_path)
        if img is None:
            print("    Impossible de charger l'image")
            return {'horizontal': [], 'vertical': [], 'all': []}
        
        # Extraire TOUTES les dimensions (sans rotation)
        #print(f"   📖 Lecture de l'image normale (pas de rotation)...")
        text_boxes = self.extract_text_with_boxes(image_path)
        dimensions = self.parse_dimensions(text_boxes)
        
        # La LONGUEUR = la plus grande valeur numérique trouvée
        # (peu importe l'orientation de la boîte de texte qui la contient)
        all_dims = dimensions['all']
        
        if all_dims:
            # Trier par valeur numérique décroissante
            all_dims_sorted = sorted(all_dims, key=lambda x: x['raw_value'], reverse=True)
            
            # Afficher les top 5 pour debug
            print(f" Top 5 dimensions trouvées:")
            for i, d in enumerate(all_dims_sorted[:5]):
                print(f"      {i+1}. {d['value']} (conf: {d['confidence']}%)")
            
            #print(f"   ✅ LONGUEUR identifiée: {all_dims_sorted[0]['value']}")
        else:
            print(f"     Aucune dimension trouvée")
        
        return {
            'horizontal': all_dims,  # Toutes les dimensions trouvées
            'vertical': [],  # N'extrait pas les verticales (c'est le rôle de width_extractor)
            'all': all_dims
        }
    
    def process_zones(self, zone_paths):
        """
        Traite toutes les zones d'une page
        
        Args:
            zone_paths: Dictionnaire {zone_name: path}
            
        Returns:
            Résultats pour chaque zone
        """
        results = {}
        
        for zone_name, path in zone_paths.items():
            if 'drawing' in zone_name or 'main' in zone_name:
                # Focus sur les zones de dessin pour les dimensions
                results[zone_name] = self.extract_dimensions(path)
        
        return results


#if __name__ == "__main__":
#    # Test de l'agent
#    agent = DimensionExtractorAgent()
#    
#    # Exemple avec une zone de dessin
#    test_image = r"output/zones/page_1_main_drawing.png"
#    
#    if Path(test_image).exists():
#        print("\n📏 AGENT EXTRACTION DE DIMENSIONS")
#        print("=" * 80)
#        
#        dims = agent.extract_dimensions(test_image)
#        
#        print("\n RÉSULTATS:")
#        print(f"\n   LARGEUR (horizontal): {len(dims['horizontal'])}")
#        for d in dims['horizontal']:
#            print(f"     • {d['value']} (confiance: {d['confidence']}%)")
#        
#        print(f"\n   LONGUEUR (vertical): {len(dims['vertical'])}")
#        for d in dims['vertical']:
#            print(f"     • {d['value']} (confiance: {d['confidence']}%)")
#        
#        if dims['horizontal']:
#            print(f"\n   LARGEUR PROBABLE: {dims['horizontal'][0]['value']}")
#        if dims['vertical']:
#            print(f"   LONGUEUR PROBABLE: {dims['vertical'][0]['value']}")
#    else:
#        print(f" Fichier test non trouvé: {test_image}")
#        print("   Exécutez d'abord image_preprocessor.py")
