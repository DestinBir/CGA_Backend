#!/usr/bin/env python
"""
Script pour mettre à jour automatiquement les fichiers de traduction .po
avec les traductions personnalisées de CGA
"""

import os
import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from translations_helper import TRANSLATIONS
from additional_translations import ADDITIONAL_TRANSLATIONS

# Fusionner toutes les traductions
ALL_TRANSLATIONS = {**TRANSLATIONS, **ADDITIONAL_TRANSLATIONS}

def update_po_file(po_file_path, translations_dict):
    """
    Met à jour un fichier .po avec les traductions fournies
    """
    try:
        with open(po_file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        updated = False
        lines = content.split('\n')
        new_lines = []
        i = 0
        
        while i < len(lines):
            line = lines[i]
            new_lines.append(line)
            
            # Si on trouve une ligne msgid
            if line.startswith('msgid "') and not line.startswith('msgid ""'):
                # Extraire le texte entre guillemets
                msgid_text = line[7:-1]  # Enlever 'msgid "' et le guillemet final
                
                # Vérifier si on a une traduction pour ce texte
                if msgid_text in translations_dict:
                    # Regarder la ligne suivante (msgstr)
                    if i + 1 < len(lines) and lines[i + 1].startswith('msgstr '):
                        msgstr_line = lines[i + 1]
                        # Si msgstr est vide
                        if msgstr_line == 'msgstr ""':
                            # Remplacer par la traduction
                            new_lines.append(f'msgstr "{translations_dict[msgid_text]}"')
                            i += 2  # Sauter la ligne msgstr originale
                            updated = True
                            print(f"✓ Translated: {msgid_text[:50]}...")
                            continue
            
            i += 1
        
        if updated:
            # Écrire le fichier mis à jour
            with open(po_file_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(new_lines))
            print(f"\n✓ Updated {po_file_path}")
            return True
        else:
            print(f"ℹ No updates needed for {po_file_path}")
            return False
            
    except Exception as e:
        print(f"✗ Error updating {po_file_path}: {e}")
        return False

def main():
    locale_dir = project_root / 'locale'
    
    if not locale_dir.exists():
        print("✗ Locale directory not found!")
        return
    
    print(f"\n📚 Total translations to process: {len(ALL_TRANSLATIONS)}")
    
    # Mettre à jour le fichier .po anglais
    en_po_file = locale_dir / 'en' / 'LC_MESSAGES' / 'django.po'
    if en_po_file.exists():
        print("\n🌍 Updating English translations...")
        update_po_file(en_po_file, ALL_TRANSLATIONS)
    else:
        print(f"✗ English .po file not found at {en_po_file}")
    
    print("\n✅ Translation update complete!")
    print("\nNext steps:")
    print("  1. Run: python manage.py compilemessages")
    print("  2. Restart the Django server")

if __name__ == "__main__":
    main()
