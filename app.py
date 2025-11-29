"""
Application Streamlit qui aide à extraire automatiquement des données PDF pour calculer le temps de production
Détecte automatiquement le type de PDF (A ou P) et applique le bon pipeline
"""

import streamlit as st
import sys
from pathlib import Path
import json
import re
from datetime import datetime

# Ajouter le dossier racine au path en premier
root_dir = Path(__file__).parent
sys.path.insert(0, str(root_dir))
sys.path.insert(0, str(root_dir / 'agents'))
sys.path.insert(0, str(root_dir / 'agents_A'))

# Import des orchestrateurs
from orchestrator import OrchestratorAgent
from main_A import OrchestratorA

# Import de la configuration UI
from ui_config import (
    GLOSSAIRE, INSTRUCTIONS, THEME, ICONS, TOOLTIPS, get_custom_css
)

def detect_pdf_type(filename):
    """
    Détecte le type de PDF basé sur le nom du fichier
    
    Args:
        filename: Nom du fichier PDF
        
    Returns:
        'A' si le nom contient A01, A02, etc., sinon 'P'
    """
    # Pattern pour détecter A01, A02, A03, etc.
    pattern = r'[+\-]A\d{2}[+\-]'
    
    if re.search(pattern, filename, re.IGNORECASE):
        return 'A'
    else:
        return 'P'


def process_pdf_type_P(pdf_path, output_dir='output'):
    """Traite un PDF de type P"""
    # Charger la configuration
    config_path = Path("agents/config.json")
    config = None
    if config_path.exists():
        with open(config_path, 'r') as f:
            config = json.load(f)
    
    # Créer l'orchestrateur et traiter
    orchestrator = OrchestratorAgent(config)
    results = orchestrator.process_document(pdf_path, output_dir=output_dir)
    
    return results


def process_pdf_type_A(pdf_path, output_dir='output_A'):
    """Traite un PDF de type A"""
    orchestrator = OrchestratorA()
    results = orchestrator.process_document(pdf_path, output_dir=output_dir)
    
    return results


def render_glossary_sidebar():
    """Affiche le glossaire dans la sidebar"""
    with st.sidebar:
        st.header(f"{ICONS['help']} Glossaire")
        
        # Organiser par catégories
        categories = {
            "Identifiants": ["Part_Number"],
            "Plans": ["Type_P", "Type_A"],
            "Dimensions": ["Longueur", "Largeur", "Perimeter"],
            "Composants": ["FOAM_DIVERTER", "GARMENT_TAG", "GROMMET", "STR", "HACHURE"]
        }
        
        for category, terms in categories.items():
            with st.expander(f"📚 {category}"):
                for term in terms:
                    if term in GLOSSAIRE:
                        info = GLOSSAIRE[term]
                        st.markdown(f"**{info['titre']}**")
                        st.caption(info['definition'])
                        if 'exemple' in info:
                            st.code(info['exemple'], language=None)
                        if 'unite' in info:
                            st.caption(f"Unité: {info['unite']}")
                        if 'note' in info:
                            st.info(info['note'])
                        st.markdown("---")


def main():
    # Configuration de la page
    st.set_page_config(
        page_title="IA pour l'Analyse de Pland Industriels",
        page_icon="📄",
        layout="wide"
    )

    # Initialiser l'état de la session
    if 'last_uploaded_files' not in st.session_state:
        st.session_state.last_uploaded_files = []
    if 'results_summary' not in st.session_state:
        st.session_state.results_summary = None
    if 'p_file_extra_data' not in st.session_state:
        st.session_state.p_file_extra_data = {}
    
    # Injecter le CSS personnalisé
    st.markdown(get_custom_css(), unsafe_allow_html=True)
    
    # En-tête principal stylisé
    st.markdown("""
    <div class="main-header">
        <h1>📄 IA pour l'Analyse de Plans Industriels</h1>
        <p>Extraction automatique de dimensions et composants avec IA</p>
    </div>
    """, unsafe_allow_html=True)
    
    # Afficher le glossaire dans la sidebar
    render_glossary_sidebar()
    
    # Zone de téléchargement (sans onglets)
    st.header(f"{ICONS['upload']} Téléchargez vos fichiers PDF")
    
    uploaded_files = st.file_uploader(
        "Vous pouvez uploader un ou plusieurs fichiers",
        type=['pdf'],
        accept_multiple_files=True,
        help="Vous pouvez télécharger plusieurs fichiers à la fois"
    )

    current_filenames = sorted([f.name for f in uploaded_files]) if uploaded_files else []
    
    if uploaded_files:
        st.success(f"{ICONS['success']} {len(uploaded_files)} fichier(s) téléchargé(s)")
        
        # Afficher un aperçu des fichiers
        with st.expander(" Fichiers à traiter", expanded=True):
            for f in uploaded_files:
                pdf_type = detect_pdf_type(f.name)
                type_badge = "🔵 Type P" if pdf_type == "P" else "🟢 Type A"
                st.write(f"{type_badge} - {f.name}")
        
        # Déclenchement automatique si les fichiers ont changé
        if current_filenames != st.session_state.last_uploaded_files:
            st.session_state.last_uploaded_files = current_filenames
            st.session_state.results_summary = None  # Réinitialiser les anciens résultats
            st.session_state.p_file_extra_data = {} # Réinitialiser les données supplémentaires

            # Créer dossier temporaire pour les uploads
            temp_dir = Path("temp_uploads")
            temp_dir.mkdir(exist_ok=True)
            
            # Barre de progression globale
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            with st.spinner("Traitement automatique en cours..."):
                results_summary = []
                
                for idx, uploaded_file in enumerate(uploaded_files):
                    progress = (idx + 1) / len(uploaded_files)
                    progress_bar.progress(progress)
                    status_text.text(f"{ICONS['processing']} Traitement: {uploaded_file.name} ({idx + 1}/{len(uploaded_files)})")
                    
                    pdf_path = temp_dir / uploaded_file.name
                    with open(pdf_path, 'wb') as f:
                        f.write(uploaded_file.getbuffer())
                    
                    pdf_type = detect_pdf_type(uploaded_file.name)
                    
                    with st.expander(f"📄 {uploaded_file.name} (Type {pdf_type})", expanded=False):
                        col1, col2 = st.columns([1, 3])
                        with col1:
                            st.metric("Type détecté", pdf_type)
                        with col2:
                            log_placeholder = st.empty()
                            log_placeholder.info(f"🔄 Traitement en cours avec pipeline Type {pdf_type}...")
                        
                        try:
                            file_stem = Path(uploaded_file.name).stem
                            if pdf_type == 'A':
                                output_dir = f"output_A_{file_stem}"
                                results = process_pdf_type_A(str(pdf_path), output_dir)
                            else:
                                output_dir = f"output_P_{file_stem}"
                                results = process_pdf_type_P(str(pdf_path), output_dir)

                            log_placeholder.success(" Traitement terminé!")
                            
                            rapport_path = Path(output_dir) / 'rapport_propre.json'
                            if rapport_path.exists():
                                with open(rapport_path, 'r', encoding='utf-8') as f:
                                    rapport = json.load(f)
                                
                                st.subheader(" Résultats")
                                for page in rapport['pages']:
                                    page_num = page['page']
                                    st.markdown(f"**Page {page_num}:**")
                                    cols = st.columns(4)
                                    col_idx = 0
                                    for key, value in page.items():
                                        if key != 'page':
                                            with cols[col_idx % 4]:
                                                display_name = key.replace('_', ' ').title()
                                                st.metric(display_name, value)
                                            col_idx += 1
                                
                                results_summary.append({
                                    'filename': uploaded_file.name,
                                    'type': pdf_type,
                                    'rapport': rapport
                                })
                            
                        except Exception as e:
                            log_placeholder.error(f"❌ Erreur: {str(e)}")
                            st.exception(e)

                st.session_state.results_summary = results_summary
                progress_bar.progress(1.0)
                status_text.text(f"{ICONS['success']} Tous les fichiers traités!")
        
        # Section pour la saisie de données supplémentaires pour les fichiers de Type P
        p_files = [f for f in uploaded_files if detect_pdf_type(f.name) == 'P']
        if p_files:
            st.markdown("---")
            st.header("Saisie de données supplémentaires pour les fichiers de Type P")
            
            for p_file in p_files:
                with st.expander(f"Données pour {p_file.name}", expanded=True):
                    with st.form(key=f"form_{p_file.name}"):
                        st.write("Veuillez renseigner les valeurs suivantes:")
                        
                        # Get existing values from session state to pre-fill the form
                        existing_data = st.session_state.p_file_extra_data.get(p_file.name, {})
                        
                        cut_a = st.number_input("Cut A", min_value=0, value=existing_data.get("Cut A", 0), key=f"cut_a_{p_file.name}")
                        cut_b = st.number_input("Cut B", min_value=0, value=existing_data.get("Cut B", 0), key=f"cut_b_{p_file.name}")
                        cut_c = st.number_input("Cut C", min_value=0, value=existing_data.get("Cut C", 0), key=f"cut_c_{p_file.name}")
                        cut_d = st.number_input("Cut D", min_value=0, value=existing_data.get("Cut D", 0), key=f"cut_d_{p_file.name}")
                        closures = st.number_input("Closures", min_value=0, value=existing_data.get("Closures", 0), key=f"closures_{p_file.name}")
                        vent_flap = st.number_input("Vent flap", min_value=0, value=existing_data.get("Vent flap", 0), key=f"vent_flap_{p_file.name}")
                        
                        submitted = st.form_submit_button("Sauvegarder")
                        if submitted:
                            st.session_state.p_file_extra_data[p_file.name] = {
                                "Cut A": cut_a,
                                "Cut B": cut_b,
                                "Cut C": cut_c,
                                "Cut D": cut_d,
                                "Closures": closures,
                                "Vent flap": vent_flap,
                            }
                            st.success(f"Données pour {p_file.name} sauvegardées!")

        # Toujours afficher le résumé et le bouton Excel si des résultats existent
        if st.session_state.results_summary:
            results_summary = st.session_state.results_summary
            
            st.markdown("---")
            st.success(f"{ICONS['success']} Traitement terminé pour {len(results_summary)} fichier(s)!")
            
            if results_summary:
                st.header(f"{ICONS['result']} Récapitulatif")
                
                from collections import defaultdict
                data_by_part = defaultdict(dict)
                
                for item in results_summary:
                    import re
                    filename = item['filename']
                    pattern = re.compile(r"^(?P<part>[^+]+)\+(?P<type>[AP])(?P<number>\d{2})\+\+.*\.pdf$", re.IGNORECASE)
                    m = pattern.match(filename)
                    if not m: continue
                    
                    part_num = m.group("part")
                    file_type = m.group("type").upper()
                    file_number = int(m.group("number"))
                    file_key = f"{file_type}{file_number:02d}"
                    
                    file_data = {"Number": file_number}
                    for page in item['rapport']['pages']:
                        if file_type == "P":
                            wp = page.get("welding_perimeter", 0)
                            file_data["welding_perimeter"] = file_data.get("welding_perimeter", 0) + wp
                            if "longueur" not in file_data or not file_data.get("longueur"):
                                file_data["longueur"] = page.get("longueur", "")
                            if "largeur" not in file_data or not file_data.get("largeur"):
                                file_data["largeur"] = page.get("largeur", "")
                        
                        for k, v in page.items():
                            if k in ("page", "longueur", "largeur", "welding_perimeter"): continue
                            if isinstance(v, (int, float)):
                                file_data[k] = file_data.get(k, 0) + v
                    
                    # Ajouter les données supplémentaires saisies par l'utilisateur
                    if filename in st.session_state.p_file_extra_data:
                        file_data.update(st.session_state.p_file_extra_data[filename])
                        
                    data_by_part[part_num][file_key] = file_data
                
                for part_num in sorted(data_by_part.keys()):
                    st.subheader(f" {part_num}")
                    part_data = data_by_part[part_num]
                    
                    p_files = {k: v for k, v in part_data.items() if k.startswith("P")}
                    if p_files:
                        #st.markdown(f"**{ICONS['foil']} Foils**")
                        
                        # Déterminer dynamiquement les colonnes à partir des données
                        p_all_keys = set()
                        for p_data in p_files.values():
                            p_all_keys.update(p_data.keys())
                        
                        base_columns = ["Fichier", "Number", "Perimeter (mm)", "Longueur (mm)", "Largeur (mm)", "TAb (mm)"]
                        
                        # Extraire les autres clés (composants et données manuelles) et les trier
                        other_keys = sorted([
                            k for k in p_all_keys if k not in ("Number", "welding_perimeter", "longueur", "largeur", "TAb")
                        ])
                        
                        foil_rows = []
                        for p_key in sorted(p_files.keys()):
                            p_data = p_files[p_key]
                            row = {
                                "Fichier": p_key,
                                "Number": p_data.get("Number", ""),
                                "Perimeter (mm)": p_data.get("welding_perimeter", ""),
                                "Longueur (mm)": p_data.get("longueur", ""),
                                "Largeur (mm)": p_data.get("largeur", ""),
                                "TAb (mm)": p_data.get("TAb", "")
                            }
                            # Ajouter les autres colonnes dynamiquement
                            for key in other_keys:
                                row[key.replace('_', ' ').title()] = p_data.get(key, "")
                            foil_rows.append(row)
                        
                        if foil_rows:
                            st.dataframe(foil_rows, use_container_width=True, hide_index=True)

                    st.markdown(f"**{ICONS['component']} Composants (Total)**")
                    st.caption(TOOLTIPS['components_total'])
                    
                    all_components = set()
                    for file_data in part_data.values():
                        for k in file_data.keys():
                            if k not in ("Number", "welding_perimeter", "longueur", "largeur", "TAb"):
                                all_components.add(k)
                    
                    component_totals = {}
                    for comp in sorted(all_components):
                        # Exclure TAb des composants (c'est une dimension, pas un composant)
                        if comp == "TAb":
                            continue
                        total = sum(file_data.get(comp, 0) for file_data in part_data.values())
                        if total > 0:
                            component_totals[comp.replace('_', ' ').title()] = total
                    
                    if component_totals:
                        cols = st.columns(min(len(component_totals), 4))
                        for idx, (comp_name, total) in enumerate(component_totals.items()):
                            with cols[idx % len(cols)]:
                                st.metric(comp_name, total)
                    else:
                        st.info("Aucun composant détecté")
                    st.markdown("---")

                st.markdown("---")
                st.subheader(f"{ICONS['excel']} Génération du rapport Excel")
                #st.markdown(INSTRUCTIONS['excel'])
                
                if st.button(f"{ICONS['excel']} Générer le rapport Excel", type="primary", help=TOOLTIPS['excel_button']):
                    with st.spinner("Génération du rapport Excel en cours..."):
                        try:
                            from generate_excel import generate_excel
                            excel_path = generate_excel(Path("output/rapport_final.xlsx"), data_by_part)
                            with open(excel_path, 'rb') as f:
                                excel_data = f.read()
                            st.success(f"{ICONS['success']} Rapport Excel généré: {excel_path}")
                            st.download_button(
                                label=" Télécharger rapport_final.xlsx",
                                data=excel_data,
                                file_name=f"rapport_final_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                            )
                        except Exception as e:
                            st.error(f"{ICONS['error']} Erreur lors de la génération Excel: {e}")
                            st.exception(e)
    
    else:
        # Réinitialiser si aucun fichier n'est uploadé
        st.session_state.last_uploaded_files = []
        st.session_state.results_summary = None
        st.session_state.p_file_extra_data = {}
        st.info(f" Commencez par télécharger un ou plusieurs fichiers PDF dans l'onglet ci-dessus")
        
if __name__ == "__main__":
    main()
