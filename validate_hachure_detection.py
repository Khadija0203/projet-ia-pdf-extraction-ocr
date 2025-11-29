"""
Validation du détecteur de hachures sur le dataset annoté
Compare les prédictions avec les annotations manuelles
"""

import json
from pathlib import Path
from agents.hachure_detector import HachureAnalyzer

def validate_detection():
    """Valide la détection sur le dataset annoté"""
    
    # Charger les annotations
    annotations_file = Path("data/hachure/annotations.json")
    with open(annotations_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    annotations = data['annotations']
    
    print("=" * 80)
    print(" VALIDATION DÉTECTION DE HACHURES")
    print("=" * 80)
    print(f"\n📊 Dataset: {len(annotations)} images annotées\n")
    
    # Tester avec et sans few-shot
    for use_few_shot in [False, True]:
        mode = "FEW-SHOT" if use_few_shot else "ZERO-SHOT"
        print("\n" + "=" * 80)
        print(f" MODE: {mode}")
        print("=" * 80)
        
        analyzer = HachureAnalyzer(use_few_shot=use_few_shot, num_examples=3)
        
        if analyzer.model is None:
            print("❌ Modèle non chargé")
            return
        
        results = []
        correct = 0
        total = 0
        
        for i, ann in enumerate(annotations, 1):
            img_path = Path("data/hachure") / ann['image']
            expected = ann['num_hachures']
            
            if not img_path.exists():
                print(f"\n[{i}/{len(annotations)}] ⚠️  {ann['image']} - fichier non trouvé")
                continue
            
            print(f"\n[{i}/{len(annotations)}] 📄 {ann['image']}")
            print(f"   📌 Attendu: {expected} hachure(s)")
            
            predicted = analyzer.count_hachures(str(img_path))
            
            is_correct = (predicted == expected)
            if is_correct:
                correct += 1
                status = "✅ CORRECT"
            else:
                status = f"❌ ERREUR (différence: {predicted - expected:+d})"
            
            print(f"   {status}")
            
            results.append({
                'image': ann['image'],
                'expected': expected,
                'predicted': predicted,
                'correct': is_correct,
                'error': abs(predicted - expected)
            })
            
            total += 1
        
        # Statistiques
        print("\n" + "=" * 80)
        print(f" RÉSULTATS - {mode}")
        print("=" * 80)
        
        if total > 0:
            accuracy = (correct / total) * 100
            print(f"\n📊 Précision: {correct}/{total} ({accuracy:.1f}%)")
            
            # Erreur moyenne
            avg_error = sum(r['error'] for r in results) / len(results)
            print(f"📏 Erreur moyenne: {avg_error:.2f} hachure(s)")
            
            # Distribution des erreurs
            errors = [r['error'] for r in results]
            print(f"\n📉 Distribution des erreurs:")
            print(f"   • Parfaites (0): {errors.count(0)}")
            print(f"   • Légères (±1): {sum(1 for e in errors if 0 < e <= 1)}")
            print(f"   • Moyennes (±2-3): {sum(1 for e in errors if 1 < e <= 3)}")
            print(f"   • Importantes (>3): {sum(1 for e in errors if e > 3)}")
            
            # Détails des erreurs
            if correct < total:
                print(f"\n❌ Images avec erreurs:")
                for r in results:
                    if not r['correct']:
                        print(f"   • {r['image']:50s} attendu={r['expected']}, prédit={r['predicted']}")
        
        print("\n" + "=" * 80)
    
    print("\n✅ VALIDATION TERMINÉE")


if __name__ == "__main__":
    validate_detection()
