#!/usr/bin/env python3
"""
Script pour nettoyer les templates et garder uniquement le français
"""
import re
import os
from pathlib import Path

def clean_template_file(file_path):
    """Nettoie un fichier template"""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    original_content = content
    
    # Pattern 1: {% if LANGUAGE_CODE == 'fr' %}TEXTE{% else %}TEXTE{% endif %}
    # Remplacer par juste TEXTE
    pattern1 = r"{%\s*if\s+LANGUAGE_CODE\s*==\s*['\"]fr['\"]\s*%}(.*?){%\s*else\s*%}.*?{%\s*endif\s*%}"
    content = re.sub(pattern1, r'\1', content, flags=re.DOTALL)
    
    # Pattern 2: Pour les conditions sur une ligne
    pattern2 = r"{%\s*if\s+LANGUAGE_CODE\s*==\s*['\"]fr['\"]\s*%}([^{]*?){%\s*else\s*%}[^{]*?{%\s*endif\s*%}"
    content = re.sub(pattern2, r'\1', content)
    
    # Pattern 3: {{ var.field_fr }}{% else %}{{ var.field_en }}
    # Garder juste _fr
    pattern3 = r"{%\s*if\s+LANGUAGE_CODE\s*==\s*['\"]fr['\"]\s*%}\{\{\s*(\w+)\.(\w+)_fr\s*\}\}{%\s*else\s*%}\{\{\s*\w+\.\w+_en\s*\}\}{%\s*endif\s*%}"
    content = re.sub(pattern3, r'{{ \1.\2_fr }}', content)
    
    # Pattern 4: {{ var.field_fr|filter }}{% else %}{{ var.field_en|filter }}
    pattern4 = r"{%\s*if\s+LANGUAGE_CODE\s*==\s*['\"]fr['\"]\s*%}\{\{\s*(\w+)\.(\w+)_fr(\|[^}]+)?\s*\}\}{%\s*else\s*%}\{\{\s*\w+\.\w+_en[^}]*\}\}{%\s*endif\s*%}"
    content = re.sub(pattern4, r'{{ \1.\2_fr\3 }}', content)
    
    if content != original_content:
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return True
    return False

def main():
    templates_dir = Path('templates')
    modified_count = 0
    
    for template_file in templates_dir.rglob('*.html'):
        try:
            if clean_template_file(template_file):
                print(f"✓ Modifié: {template_file}")
                modified_count += 1
        except Exception as e:
            print(f"✗ Erreur avec {template_file}: {e}")
    
    print(f"\n{modified_count} fichiers modifiés")

if __name__ == '__main__':
    main()
