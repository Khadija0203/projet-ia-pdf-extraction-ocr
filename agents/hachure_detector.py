"""
Agent de détection de hachures pour les dessins techniques
Utilise Moondream 2 (modèle vision léger) pour compter les zones hachurées
Avec apprentissage few-shot sur exemples annotés
"""

from pathlib import Path
from PIL import Image
import re
import json
import random
from transformers import AutoModelForCausalLM, AutoTokenizer
import torch # Required for device_map


class HachureAnalyzer:
    """Analyse les hachures dans les zones d'un dessin technique en utilisant Moondream 2"""

    def __init__(self, use_few_shot=True, num_examples=3):
        """
        Initialise l'analyseur avec Moondream 2
        
        Args:
            use_few_shot: Utiliser l'apprentissage few-shot avec exemples annotés
            num_examples: Nombre d'exemples à utiliser (2-4 recommandé)
        """
        self.model = None
        self.tokenizer = None
        self.use_few_shot = use_few_shot
        self.num_examples = num_examples
        self.annotations = self._load_annotations() if use_few_shot else []
        self._load_model()

    def _load_model(self):
        """Charge le modèle Moondream 2"""
        try:
            print("📥 Chargement de Moondream 2 (peut prendre quelques minutes la première fois)...")

            model_id = "vikhyatk/moondream2"
            revision = "2025-06-21" # Adopt revision from HF example

            self.model = AutoModelForCausalLM.from_pretrained(
                model_id,
                revision=revision,
                trust_remote_code=True,
                device_map="cpu" # Forcer l'exécution sur le CPU
            )
            self.tokenizer = AutoTokenizer.from_pretrained( # Add tokenizer loading
                model_id,
                revision=revision
            )

            print("✅ Modèle Moondream 2 chargé")
        except Exception as e:
            print(f"⚠️  Impossible de charger Moondream 2: {e}")
            print("   Installation: pip install transformers torch einops pillow")
            self.model = None
            self.tokenizer = None
    
    def _load_annotations(self):
        """Charge les annotations du dataset pour few-shot learning"""
        annotations_file = Path("data/hachure/annotations.json")
        
        if not annotations_file.exists():
            print("⚠️  Fichier d'annotations non trouvé, few-shot désactivé")
            return []
        
        try:
            with open(annotations_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            annotations = data.get('annotations', [])
            print(f"📚 {len(annotations)} exemples chargés pour few-shot learning")
            return annotations
        except Exception as e:
            print(f"⚠️  Erreur de chargement des annotations: {e}")
            return []

    def count_hachures(self, image_path):
        """
        Compte le nombre de hachures dans une image avec Moondream 2
        
        Args:
            image_path: Chemin de l'image à analyser
            
        Returns:
            int: Nombre de hachures détectées
        """
        if self.model is None:
            print("⚠️  Modèle non chargé, retour valeur par défaut: 0")
            return 0
        
        try:
            # Charger l'image cible
            image = Image.open(image_path)
            
            # Construire le prompt (avec ou sans few-shot)
            if self.use_few_shot and self.annotations:
                prompt = self._build_few_shot_prompt()
            else:
                # Prompt simple sans exemples
                prompt = "Look carefully at this technical drawing. Count ALL the rectangular zones that contain diagonal hatching lines (parallel slanted lines filling an area). Include even small hatched rectangles. Answer with only the number."
            
            # Using the model.query() method as per Hugging Face example
            answer = self.model.query(image, prompt)["answer"]
            
            # Extraire le nombre
            numbers = re.findall(r'\d+', answer)
            if numbers:
                count = int(numbers[0])
                mode = "few-shot" if self.use_few_shot else "zero-shot"
                print(f"   🤖 Moondream 2 ({mode}): {count} hachure(s) détectée(s) (réponse: '{answer}')")
                return count
            else:
                print(f"   ⚠️  Réponse: '{answer}' - pas de nombre trouvé")
                return 0

        except Exception as e:
            print(f"   ❌ Erreur Moondream: {e}")
            return 0
    
    def _build_few_shot_prompt(self):
        """
        Construit un prompt few-shot avec exemples du dataset
        Format: Montre 2-3 exemples puis demande de compter sur la nouvelle image
        
        Returns:
            str: Prompt avec exemples
        """
        # Sélectionner des exemples variés (différents nombres de hachures)
        examples = self._select_diverse_examples()
        
        if not examples:
            return "Count all hatched zones (diagonal lines) in this technical drawing. Answer with only the number."
        
        # Construire le prompt avec description des exemples
        prompt_parts = ["Here are some examples of hatched zones in technical drawings:\n"]
        
        for i, ex in enumerate(examples, 1):
            count = ex['num_hachures']
            prompt_parts.append(f"- Example {i}: {count} hatched zone{'s' if count != 1 else ''} (rectangular area{'s' if count != 1 else ''} filled with diagonal parallel lines)")
        
        prompt_parts.append("\nNow, count ALL the hatched zones in THIS technical drawing. Include all rectangular areas with diagonal hatching, even small ones. Answer with only the total number.")
        
        return "\n".join(prompt_parts)
    
    def _select_diverse_examples(self):
        """
        Sélectionne des exemples diversifiés pour few-shot
        Prend des exemples avec différents nombres de hachures
        
        Returns:
            List[dict]: Liste d'exemples sélectionnés
        """
        if not self.annotations:
            return []
        
        # Grouper par nombre de hachures
        by_count = {}
        for ann in self.annotations:
            count = ann['num_hachures']
            if count not in by_count:
                by_count[count] = []
            by_count[count].append(ann)
        
        # Sélectionner 1 exemple de chaque groupe (max num_examples)
        selected = []
        for count in sorted(by_count.keys()):
            if len(selected) >= self.num_examples:
                break
            selected.append(random.choice(by_count[count]))
        
        # Si pas assez, compléter aléatoirement
        if len(selected) < self.num_examples:
            remaining = [a for a in self.annotations if a not in selected]
            needed = min(self.num_examples - len(selected), len(remaining))
            selected.extend(random.sample(remaining, needed))
        
        return selected[:self.num_examples]

if __name__ == "__main__":
    print("=" * 80)
    print(" TEST DE DÉTECTION DE HACHURES (Moondream 2)")
    print("=" * 80)

    analyzer = HachureAnalyzer()

    if analyzer.model is None:
        print("❌ Le modèle n'a pas pu être chargé. Fin du test.")
    else:
        # Test sur une image
        test_image = r"data\hachure\Capture d'écran 2025-11-27 140938.png"

        if Path(test_image).exists():
            print(f"\n📄 Analyse de: {Path(test_image).name}\n")

            # Utilisation simple : juste le nombre
            num_hachures = analyzer.count_hachures(test_image)

            print("\n" + "=" * 80)
            print(f" RÉSULTAT FINAL: {num_hachures} hachure(s) détectée(s)")
            print("=" * 80)
        else:
            print(f"❌ Image non trouvée: {test_image}")
