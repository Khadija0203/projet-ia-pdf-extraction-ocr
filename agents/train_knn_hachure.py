"""
Module d'entraînement KNN pour la détection de hachures
Utilise les données de data/hachure pour entraîner un modèle KNN OpenCV
"""

import cv2
import numpy as np
from pathlib import Path
import pickle
import os


class HachureDetector:
    """Détecteur de hachures utilisant KNN"""
    
    def __init__(self, data_dir='data/hachure'):
        """
        Initialise le détecteur
        
        Args:
            data_dir: Répertoire contenant les images d'entraînement
        """
        self.data_dir = Path(data_dir)
        self.knn = cv2.ml.KNearest_create()
        self.feature_size = (20, 30)  # Taille standard pour les features
        self.is_trained = False
    
    def preprocess_image(self, image):
        """
        Prétraite une image pour extraction de features
        
        Args:
            image: Image BGR ou niveaux de gris
            
        Returns:
            Image prétraitée et redimensionnée
        """
        # Convertir en niveaux de gris si nécessaire
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()
        
        # Débruitage
        denoised = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)
        
        # Seuillage adaptatif
        thresh = cv2.adaptiveThreshold(
            denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV, 11, 3
        )
        
        # Redimensionner à la taille standard
        resized = cv2.resize(thresh, self.feature_size)
        
        return resized
    
    def extract_features(self, image):
        """
        Extrait les features d'une image
        
        Args:
            image: Image prétraitée
            
        Returns:
            Vecteur de features (array 1D)
        """
        # Flatten l'image en vecteur 1D
        features = image.flatten().astype(np.float32)
        return features
    
    def load_training_data(self):
        """
        Charge les images d'entraînement depuis data/hachure
        
        Returns:
            Tuple (features, labels)
        """
        print(f"\n📂 Chargement des données depuis {self.data_dir}...")
        
        if not self.data_dir.exists():
            raise ValueError(f"Dossier non trouvé: {self.data_dir}")
        
        image_files = list(self.data_dir.glob('*.png'))
        
        if not image_files:
            raise ValueError(f"Aucune image PNG trouvée dans {self.data_dir}")
        
        features_list = []
        labels_list = []
        
        for idx, img_path in enumerate(image_files):
            # Charger l'image avec support Unicode
            img_array = np.fromfile(str(img_path), dtype=np.uint8)
            img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
            
            if img is None:
                print(f"   ⚠️  Impossible de charger: {img_path.name}")
                continue
            
            # Prétraiter
            preprocessed = self.preprocess_image(img)
            
            # Extraire features
            features = self.extract_features(preprocessed)
            features_list.append(features)
            
            # Label = 1 si c'est une hachure (toutes les images sont des hachures)
            labels_list.append(1)
            
            if (idx + 1) % 5 == 0:
                print(f"   ✅ {idx + 1}/{len(image_files)} images chargées")
        
        features = np.array(features_list, dtype=np.float32)
        labels = np.array(labels_list, dtype=np.int32)
        
        print(f"\n✅ {len(features)} échantillons chargés")
        print(f"   Taille des features: {features.shape}")
        
        return features, labels
    
    def train(self, k=5):
        """
        Entraîne le modèle KNN
        
        Args:
            k: Nombre de voisins pour KNN
        """
        print("\n🚀 Entraînement du modèle KNN...")
        
        # Charger les données
        features, labels = self.load_training_data()
        
        # Entraîner KNN
        self.knn.setDefaultK(k)
        self.knn.train(features, cv2.ml.ROW_SAMPLE, labels)
        
        self.is_trained = True
        
        print(f"✅ Modèle KNN entraîné avec k={k}")
    
    def predict(self, image):
        """
        Prédit si une image contient une hachure
        
        Args:
            image: Image à analyser
            
        Returns:
            Tuple (label, confidence)
        """
        if not self.is_trained:
            raise ValueError("Le modèle n'est pas entraîné. Appelez train() d'abord.")
        
        # Prétraiter
        preprocessed = self.preprocess_image(image)
        
        # Extraire features
        features = self.extract_features(preprocessed)
        features = features.reshape(1, -1)
        
        # Prédire
        ret, result, neighbours, dist = self.knn.findNearest(features, k=5)
        
        label = int(result[0][0])
        confidence = 1.0 - (np.mean(dist) / 255.0)  # Normaliser la distance
        
        return label, confidence
    
    def save_model(self, filepath='models/knn_hachure.yml'):
        """
        Sauvegarde le modèle entraîné
        
        Args:
            filepath: Chemin du fichier de sauvegarde
        """
        if not self.is_trained:
            raise ValueError("Le modèle n'est pas entraîné.")
        
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        # Sauvegarder le modèle KNN avec OpenCV
        self.knn.save(str(filepath))
        
        # Sauvegarder les métadonnées séparément
        metadata_path = filepath.with_suffix('.metadata.pkl')
        metadata = {
            'feature_size': self.feature_size
        }
        
        with open(metadata_path, 'wb') as f:
            pickle.dump(metadata, f)
        
        print(f"💾 Modèle sauvegardé: {filepath}")
        print(f"💾 Métadonnées sauvegardées: {metadata_path}")
    
    def load_model(self, filepath='models/knn_hachure.yml'):
        """
        Charge un modèle entraîné
        
        Args:
            filepath: Chemin du fichier de sauvegarde
        """
        filepath = Path(filepath)
        
        if not filepath.exists():
            raise ValueError(f"Fichier non trouvé: {filepath}")
        
        # Charger le modèle KNN
        self.knn = cv2.ml.KNearest_load(str(filepath))
        
        # Charger les métadonnées
        metadata_path = filepath.with_suffix('.metadata.pkl')
        if metadata_path.exists():
            with open(metadata_path, 'rb') as f:
                metadata = pickle.load(f)
            self.feature_size = metadata['feature_size']
        else:
            # Valeurs par défaut si pas de métadonnées
            self.feature_size = (20, 30)
        
        self.is_trained = True
        
        print(f"📂 Modèle chargé: {filepath}")


# Script d'entraînement
if __name__ == "__main__":
    print("=" * 80)
    print(" ENTRAÎNEMENT KNN - DÉTECTION DE HACHURES")
    print("=" * 80)
    
    # Créer le détecteur
    detector = HachureDetector(data_dir='data/hachure')
    
    # Entraîner
    detector.train(k=5)
    
    # Sauvegarder
    detector.save_model('models/knn_hachure.yml')
    
    # Test sur une image d'entraînement
    print("\n" + "=" * 80)
    print(" TEST DU MODÈLE")
    print("=" * 80)
    
    test_images = list(Path('data/hachure').glob('*.png'))[:3]
    
    for test_img_path in test_images:
        img_array = np.fromfile(str(test_img_path), dtype=np.uint8)
        img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
        label, confidence = detector.predict(img)
        
        print(f"\n📄 {test_img_path.name}")
        print(f"   Prédiction: {'HACHURE' if label == 1 else 'SANS HACHURE'}")
        print(f"   Confiance: {confidence:.2%}")
    
    print("\n" + "=" * 80)
    print("✅ Entraînement terminé!")
    print("=" * 80)
