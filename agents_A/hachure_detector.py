"""
Agent de détection de hachures pour les dessins techniques
Utilise le modèle KNN entraîné
"""

import cv2
import numpy as np
from pathlib import Path
from train_knn_hachure import HachureDetector


class HachureAnalyzer:
    """Analyse les hachures dans les zones d'un dessin technique"""
    
    def __init__(self, model_path='models/knn_hachure.pkl'):
        """
        Initialise l'analyseur
        
        Args:
            model_path: Chemin du modèle KNN entraîné
        """
        self.detector = HachureDetector()
        
        # Charger le modèle si disponible
        if Path(model_path).exists():
            self.detector.load_model(model_path)
            print("✅ Modèle de détection de hachures chargé")
        else:
            print(f"⚠️  Modèle non trouvé: {model_path}")
            print("   Entraînez d'abord le modèle avec: python train_knn_hachure.py")
    
    def detect_hachure_zones(self, image_path):
        """
        Détecte les zones hachurées dans une image
        
        Args:
            image_path: Chemin de l'image à analyser
            
        Returns:
            Dict avec zones détectées et statistiques
        """
        if not self.detector.is_trained:
            return {
                'has_hachure': False,
                'error': 'Modèle non entraîné'
            }
        
        # Charger l'image
        img = cv2.imread(image_path)
        if img is None:
            return {'has_hachure': False, 'error': 'Image non chargée'}
        
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # Détecter les contours potentiels de hachures
        edges = cv2.Canny(gray, 50, 150)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        closed = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
        
        # Trouver les contours
        contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Analyser chaque région
        hachure_regions = []
        
        for cnt in contours:
            x, y, w, h = cv2.boundingRect(cnt)
            
            # Filtrer les régions trop petites
            if w < 20 or h < 20:
                continue
            
            # Extraire la région
            region = img[y:y+h, x:x+w]
            
            # Prédire
            try:
                label, confidence = self.detector.predict(region)
                
                if label == 1 and confidence > 0.6:  # Seuil de confiance
                    hachure_regions.append({
                        'bbox': (x, y, w, h),
                        'confidence': confidence,
                        'area': w * h
                    })
            except:
                continue
        
        # Trier par confiance
        hachure_regions.sort(key=lambda x: x['confidence'], reverse=True)
        
        return {
            'has_hachure': len(hachure_regions) > 0,
            'num_regions': len(hachure_regions),
            'regions': hachure_regions[:10],  # Top 10
            'total_hachure_area': sum(r['area'] for r in hachure_regions),
            'image_area': img.shape[0] * img.shape[1]
        }
    
    def analyze_drawing(self, zone_paths):
        """
        Analyse les hachures dans toutes les zones d'un dessin
        
        Args:
            zone_paths: Dict des chemins des zones (main_drawing, etc.)
            
        Returns:
            Dict avec analyse complète
        """
        results = {}
        
        # Analyser la zone principale
        main_drawing = zone_paths.get('main_drawing')
        if main_drawing and Path(main_drawing).exists():
            print(f"\n🔍 Analyse des hachures...")
            results['main_drawing'] = self.detect_hachure_zones(main_drawing)
            
            if results['main_drawing']['has_hachure']:
                print(f"   ✅ {results['main_drawing']['num_regions']} zone(s) hachurée(s) détectée(s)")
            else:
                print(f"   ℹ️  Aucune hachure détectée")
        
        return results


# Test
if __name__ == "__main__":
    analyzer = HachureAnalyzer()
    
    # Test sur une image
    test_image = "data/hachure/Capture d'écran 2025-11-27 140938.png"
    
    if Path(test_image).exists():
        result = analyzer.detect_hachure_zones(test_image)
        
        print("\n" + "=" * 80)
        print(" RÉSULTAT DE L'ANALYSE")
        print("=" * 80)
        print(f"\nHachure détectée: {result['has_hachure']}")
        
        if result['has_hachure']:
            print(f"Nombre de régions: {result['num_regions']}")
            print(f"\nTop régions:")
            for i, region in enumerate(result['regions'][:5], 1):
                print(f"  {i}. Confiance: {region['confidence']:.2%}, Taille: {region['area']} px²")
