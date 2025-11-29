"""
Agent d'extraction de texte pour architecture A
ÉTAPE 1: Pivoter l'image de 90° dans le sens horaire
ÉTAPE 2: Extraire tout le texte avec Pytesseract
"""

import cv2
import numpy as np
import pytesseract
from pathlib import Path
from typing import Dict, List

# Configuration Tesseract
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'


class TextExtractorA:
    """Extracteur de texte pour PDF type A (avec rotation préalable)"""
    
    def __init__(self, config=None):
        """
        Initialise l'extracteur de texte
        
        Args:
            config: Configuration Tesseract
        """
        self.config = config or {
            'lang': 'eng',
            'config': '--psm 6',
            #'config': '--psm 6 -c tessedit_char_whitelist=STRA' ,  # Filter directement STR et STA

        }
        
        print(" Pytesseract configuré")
    
    def rotate_image(self, image_path, angle=90):
        """
        Pivote l'image de 90° dans le sens horaire
        
        Args:
            image_path: Chemin de l'image
            angle: Angle de rotation (90, 180, 270)
            
        Returns:
            Chemin de l'image pivotée
        """
        
        # Charger l'image
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Impossible de charger: {image_path}")
        
        # Pivoter selon l'angle
        if angle == 90:
            rotated = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
        elif angle == 180:
            rotated = cv2.rotate(img, cv2.ROTATE_180)
        elif angle == 270:
            rotated = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
        else:
            raise ValueError(f"Angle non supporté: {angle}")
        
        # Sauvegarder l'image pivotée
        output_path = Path(image_path).parent / f"{Path(image_path).stem}_rotated.png"
        cv2.imwrite(str(output_path), rotated)
        
        print(f" Image pivotée sauvegardée: {output_path}")
        return str(output_path)
    
    def extract_text_with_boxes(self, image_path):
        """
        Extrait le texte avec les boîtes englobantes (données détaillées)
        
        Args:
            image_path: Chemin de l'image
            
        Returns:
            Liste de dictionnaires avec texte, position et confiance
        """
        print(f"\n Extraction du texte avec Pytesseract...")
        
        try:
            # Charger l'image
            img = cv2.imread(image_path)
            
            # Extraire les données détaillées
            data = pytesseract.image_to_data(img, lang=self.config['lang'], 
                                            config=self.config['config'], 
                                            output_type=pytesseract.Output.DICT)
            
            # Parser les résultats
            extracted_texts = []
            n_boxes = len(data['text'])
            
            for i in range(n_boxes):
                text = data['text'][i].strip()
                confidence = int(data['conf'][i])
                
                # Filtrer texte vide et confiance faible
                if text and confidence > 0:
                    extracted_texts.append({
                        'text': text,
                        'confidence': confidence,
                        'x': data['left'][i],
                        'y': data['top'][i],
                        'w': data['width'][i],
                        'h': data['height'][i],
                        'level': data['level'][i],  # Niveau hiérarchique
                        'block_num': data['block_num'][i],
                        'par_num': data['par_num'][i],
                        'line_num': data['line_num'][i],
                        'word_num': data['word_num'][i]
                    })
            
            print(f"  {len(extracted_texts)} élément(s) de texte extrait(s)")
            return extracted_texts
            
        except Exception as e:
            print(f"  Erreur OCR: {e}")
            return []
    
    def extract_text_simple(self, image_path):
        """
        Extrait simplement tout le texte (mode rapide)
        
        Args:
            image_path: Chemin de l'image
            
        Returns:
            Texte brut extrait
        """
        print(f"\n Extraction texte simple...")
        
        try:
            img = cv2.imread(image_path)
            text = pytesseract.image_to_string(img, lang=self.config['lang'], 
                                              config=self.config['config'])
            
            lines = [line.strip() for line in text.split('\n') if line.strip()]
            print(f"   {len(lines)} ligne(s) extraite(s)")
            
            return text
            
        except Exception as e:
            print(f" Erreur OCR: {e}")
            return ""
    
    def group_text_by_lines(self, text_boxes):
        """
        Regroupe les textes par lignes (comme dans dimension_extractor)
        
        Args:
            text_boxes: Liste de dictionnaires avec texte et position
            
        Returns:
            Liste de textes regroupés par ligne
        """
        # Regrouper par ligne
        lines_dict = {}
        
        for box in text_boxes:
            line_id = f"{box['block_num']}_{box['par_num']}_{box['line_num']}"
            
            if line_id not in lines_dict:
                lines_dict[line_id] = {
                    'texts': [],
                    'confidence': [],
                    'y': box['y']
                }
            
            lines_dict[line_id]['texts'].append(box['text'])
            lines_dict[line_id]['confidence'].append(box['confidence'])
        
        # Convertir en liste de lignes
        grouped_lines = []
        for line_id, data in lines_dict.items():
            full_text = ' '.join(data['texts'])
            avg_conf = int(sum(data['confidence']) / len(data['confidence']))
            
            grouped_lines.append({
                'text': full_text,
                'confidence': avg_conf,
                'y': data['y']
            })
        
        # Trier par position verticale
        grouped_lines.sort(key=lambda x: x['y'])
        
        return grouped_lines
    
    def process_image(self, image_path, rotate=True, rotation_angle=90):
        """
        Pipeline complet: rotation + extraction
        
        Args:
            image_path: Chemin de l'image
            rotate: Appliquer rotation
            rotation_angle: Angle de rotation
            
        Returns:
            Dict avec textes extraits et chemin image pivotée
        """
        print("\n" + "=" * 80)
        print("🔍 EXTRACTION TEXTE - TYPE A (Pytesseract)")
        print("=" * 80)
        
        # Étape 1: Rotation
        if rotate:
            rotated_path = self.rotate_image(image_path, rotation_angle)
        else:
            rotated_path = image_path
        
        # Étape 2: Extraction avec détails
        text_boxes = self.extract_text_with_boxes(rotated_path)
        
        # Étape 3: Regrouper par lignes
        grouped_lines = self.group_text_by_lines(text_boxes)
        
        return {
            'original_image': image_path,
            'rotated_image': rotated_path,
            'text_boxes': text_boxes,  # Tous les mots individuels
            'grouped_lines': grouped_lines,  # Textes regroupés par ligne
            'total_words': len(text_boxes),
            'total_lines': len(grouped_lines)
        }


## Test unitaire
#if __name__ == "__main__":
#    import json
#    
#    extractor = TextExtractorA()
#    
#    # Chemin du PDF A01
#    pdf_path = r"C:\Users\xadee\OneDrive\Bureau\ESIGELEC\3A\Projet_IA\415W0435-74+A01++OD+20250220.pdf"
#    
#    # D'abord convertir le PDF en image
#    from image_preprocessor import ImagePreprocessorAgent
#    
#    preprocessor = ImagePreprocessorAgent()
#    images = preprocessor.pdf_to_images(pdf_path, output_dir='test_output_A/pages')
#    
#    print(f"\n📄 {len(images)} page(s) convertie(s)")
#    
#    # Traiter la première page
#    if images:
#        result = extractor.process_image(images[0])
#        
#        # Afficher les résultats
#        print("\n" + "=" * 80)
#        print("📊 RÉSULTATS")
#        print("=" * 80)
#        print(f"\n✅ {result['total_words']} mot(s) trouvé(s)")
#        print(f"✅ {result['total_lines']} ligne(s) regroupée(s)\n")
#        
#        # Afficher les lignes regroupées
#        print("📝 Lignes de texte extraites:")
#        for i, line_data in enumerate(result['grouped_lines'][:20]):
#            print(f"  {i+1}. {line_data['text']} (conf: {line_data['confidence']}%)")
#        
#        # Sauvegarder en JSON
#        output_file = Path('test_output_A') / 'extracted_texts.json'
#        output_file.parent.mkdir(exist_ok=True, parents=True)
#        
#        # Simplifier pour JSON (garder seulement grouped_lines)
#        simple_result = {
#            'original_image': result['original_image'],
#            'rotated_image': result['rotated_image'],
#            'total_words': result['total_words'],
#            'total_lines': result['total_lines'],
#            'lines': [{'text': l['text'], 'confidence': l['confidence']} for l in result['grouped_lines']]
#        }
#        
#        with open(output_file, 'w', encoding='utf-8') as f:
#            json.dump(simple_result, f, indent=2, ensure_ascii=False)
#        
#        print(f"\n💾 Résultats sauvegardés: {output_file}")
#