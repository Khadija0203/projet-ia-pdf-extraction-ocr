"""
Agent de prétraitement d'image
Responsable de découper l'image PDF en zones distinctes:
- Partie centrale (dessin technique)
- Légendes (généralement en bas)
- En-tête (haut de page)
- Pied de page (bas de page)
"""

import cv2
import numpy as np
from PIL import Image
import fitz  # PyMuPDF
from pathlib import Path


class ImagePreprocessorAgent:
    def __init__(self, config=None):
        """
        Initialise l'agent de prétraitement
        
        Args:
            config: Dictionnaire de configuration avec les zones de découpage
        """
        self.config = config or {
            'header_height_ratio': 0.10,  # 10% du haut = en-tête
            'footer_height_ratio': 0.08,  # 8% du bas = pied de page
            'legend_height_ratio': 0.15,  # 15% du bas (après footer) = légendes
            'dpi': 300,  # Résolution pour conversion PDF
        }
    
    def pdf_to_images(self, pdf_path, output_dir='output'):
        """
        Convertit un PDF en images haute résolution
        
        Args:
            pdf_path: Chemin vers le fichier PDF
            output_dir: Dossier de sortie
            
        Returns:
            Liste des chemins des images générées
        """
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True, parents=True)
        
        pdf_document = fitz.open(pdf_path)
        image_paths = []
        
        # Calculer le zoom pour obtenir la résolution souhaitée
        zoom = self.config['dpi'] / 72  # 72 DPI est la valeur par défaut
        matrix = fitz.Matrix(zoom, zoom)
        
        for page_num in range(len(pdf_document)):
            page = pdf_document[page_num]
            pix = page.get_pixmap(matrix=matrix)
            
            img_path = output_path / f"page_{page_num + 1}.png"
            pix.save(str(img_path))
            image_paths.append(str(img_path))
            
            print(f"✓ Page {page_num + 1} convertie: {img_path}")
        
        pdf_document.close()
        return image_paths
    
    def detect_drawing_area(self, image):
        """
        Détecte automatiquement la zone du dessin technique
        en trouvant le rectangle le plus grand dans l'image
        
        Args:
            image: Image OpenCV (numpy array)
            
        Returns:
            Coordonnées (x, y, w, h) de la zone de dessin
        """
        # Convertir en niveaux de gris
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Détecter les contours avec Canny
        edges = cv2.Canny(gray, 50, 150)
        
        # Trouver les contours
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Trouver le plus grand rectangle
        max_area = 0
        best_rect = None
        
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            area = w * h
            
            # Filtrer les petits rectangles et ceux qui touchent les bords
            if area > max_area and w > 100 and h > 100:
                max_area = area
                best_rect = (x, y, w, h)
        
        return best_rect
    
    def split_image_into_zones(self, image_path):
        """
        Découpe une image en zones distinctes
        
        Args:
            image_path: Chemin de l'image
            
        Returns:
            Dictionnaire avec les zones découpées:
            {
                'header': image,
                'main_drawing': image,
                'legend': image,
                'footer': image,
                'full': image
            }
        """
        # Charger l'image
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Impossible de charger l'image: {image_path}")
        
        height, width = img.shape[:2]
        
        # Calculer les zones
        header_h = int(height * self.config['header_height_ratio'])
        footer_h = int(height * self.config['footer_height_ratio'])
        legend_h = int(height * self.config['legend_height_ratio'])
        
        # Découper les zones
        zones = {
            'full': img,
            'header': img[0:header_h, :],
            'footer': img[height - footer_h:height, :],
            'legend': img[height - footer_h - legend_h:height - footer_h, :],
            'main_drawing': img[header_h:height - footer_h - legend_h, :]
        }
        
        # Optionnel: détecter automatiquement la zone de dessin
        drawing_rect = self.detect_drawing_area(zones['main_drawing'])
        if drawing_rect:
            x, y, w, h = drawing_rect
            zones['main_drawing_auto'] = zones['main_drawing'][y:y+h, x:x+w]
        
        return zones
    
    def save_zones(self, zones, output_dir, page_name):
        """
        Sauvegarde les zones découpées
        
        Args:
            zones: Dictionnaire des zones
            output_dir: Dossier de sortie
            page_name: Nom de la page (ex: 'page_1')
            
        Returns:
            Dictionnaire des chemins des fichiers sauvegardés
        """
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True, parents=True)
        
        saved_paths = {}
        
        for zone_name, zone_img in zones.items():
            if zone_img is not None and zone_img.size > 0:
                file_path = output_path / f"{page_name}_{zone_name}.png"
                cv2.imwrite(str(file_path), zone_img)
                saved_paths[zone_name] = str(file_path)
                print(f"  └─ {zone_name}: {file_path}")
        
        return saved_paths
    
    def preprocess_image(self, image, enhance=True):
        """
        Prétraite une image pour améliorer la qualité OCR
        
        Args:
            image: Image OpenCV
            enhance: Appliquer des améliorations
            
        Returns:
            Image prétraitée
        """
        if not enhance:
            return image
        
        # Convertir en niveaux de gris
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Augmenter le contraste avec CLAHE
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)
        
        # Débruitage
        denoised = cv2.fastNlMeansDenoising(enhanced, None, 10, 7, 21)
        
        # Seuillage adaptatif
        binary = cv2.adaptiveThreshold(
            denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
            cv2.THRESH_BINARY, 11, 2
        )
        
        return binary
    
    def process_pdf(self, pdf_path, output_dir='output/zones'):
        """
        Pipeline complet: PDF → Images → Zones découpées
        
        Args:
            pdf_path: Chemin du PDF
            output_dir: Dossier de sortie
            
        Returns:
            Liste de dictionnaires avec les zones de chaque page
        """
        print(f"\n🔧 AGENT PRÉTRAITEMENT D'IMAGE")
        print("=" * 80)
        
        # Étape 1: Convertir PDF en images
        print("\n📄 Conversion PDF en images...")
        # Créer temp_pages à côté de output_dir, pas dedans
        base_dir = Path(output_dir).parent
        temp_dir = base_dir / 'temp_pages'
        image_paths = self.pdf_to_images(pdf_path, temp_dir)
        
        # Étape 2: Découper chaque image
        print(f"\n✂️  Découpage en zones...")
        all_zones = []
        
        for i, img_path in enumerate(image_paths):
            print(f"\n Page {i + 1}:")
            zones = self.split_image_into_zones(img_path)
            
            # Sauvegarder les zones
            page_name = f"page_{i + 1}"
            saved_paths = self.save_zones(zones, output_dir, page_name)
            
            all_zones.append({
                'page_num': i + 1,
                'original': img_path,
                'zones': zones,
                'zone_paths': saved_paths
            })
        
        print(f"\n✅ Prétraitement terminé: {len(all_zones)} page(s) traitée(s)")
        return all_zones

    def split_image_into_zones(self, image_path):
        """
        Découpe une image en zones distinctes
        
        Args:
            image_path: Chemin de l'image
            
        Returns:
            Dictionnaire avec les zones découpées:
            {
                'header': image,
                'main_drawing': image,
                'legend': image,
                'footer': image,
                'full': image
            }
        """
        # Charger l'image
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Impossible de charger l'image: {image_path}")
        
        height, width = img.shape[:2]
        
        # Calculer les zones
        header_h = int(height * self.config['header_height_ratio'])
        footer_h = int(height * self.config['footer_height_ratio'])
        legend_h = int(height * self.config['legend_height_ratio'])
        
        # Découper les zones
        zones = {
            'full': img,
            'header': img[0:header_h, :],
            'footer': img[height - footer_h:height, :],
            'legend': img[height - footer_h - legend_h:height - footer_h, :],
            'main_drawing': img[header_h:height - footer_h - legend_h, :]
        }
        
        # Optionnel: détecter automatiquement la zone de dessin
        drawing_rect = self.detect_drawing_area(zones['main_drawing'])
        if drawing_rect:
            x, y, w, h = drawing_rect
            zones['main_drawing_auto'] = zones['main_drawing'][y:y+h, x:x+w]
        
        return zones
    
    def save_zones(self, zones, output_dir, page_name):
        """
        Sauvegarde les zones découpées
        
        Args:
            zones: Dictionnaire des zones
            output_dir: Dossier de sortie
            page_name: Nom de la page (ex: 'page_1')
            
        Returns:
            Dictionnaire des chemins des fichiers sauvegardés
        """
        output_path = Path(output_dir)
        output_path.mkdir(exist_ok=True, parents=True)
        
        saved_paths = {}
        
        for zone_name, zone_img in zones.items():
            if zone_img is not None and zone_img.size > 0:
                file_path = output_path / f"{page_name}_{zone_name}.png"
                cv2.imwrite(str(file_path), zone_img)
                saved_paths[zone_name] = str(file_path)
                print(f"  └─ {zone_name}: {file_path}")
        
        return saved_paths 

#if __name__ == "__main__":
#    # Test de l'agent
#    agent = ImagePreprocessorAgent()
#    
#    pdf_path = r"C:\Users\xadee\OneDrive\Bureau\ESIGELEC\3A\Projet_IA\415W0435-74+P02++OD+20250220.pdf"
#    
#    results = agent.process_pdf(pdf_path)
#    
#    print("\n" + "=" * 80)
#    print(f"📊 RÉSUMÉ:")
#    for page_data in results:
#        print(f"\n Page {page_data['page_num']}:")
#        for zone_name, path in page_data['zone_paths'].items():
#            print(f"   ✓ {zone_name}: {path}")
