#!/usr/bin/env python3
"""
Script amélioré pour remplacer TOUS les {% trans %} par des conditionnels simples
"""
import re
import glob
import os

def process_file(filepath):
    """Process a single template file"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        original_content = content
        
        # Remplacer {% trans "texte" %} par le texte seul (pas de traduction inline)
        # On garde juste le texte français car c'est la langue par défaut
        def simple_replacer(match):
            text = match.group(1)
            # Remove escaped quotes
            text = text.replace('\\"', '"').replace("\\'", "'")
            return text
        
        # Match {% trans "..." %} or {% trans '...' %}
        pattern = r'{%\s*trans\s+["\']([^"\']+)["\']\s*%}'
        content = re.sub(pattern, simple_replacer, content)
        
        if content != original_content:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"✓ {filepath}")
            return True
        return False
    except Exception as e:
        print(f"✗ Error processing {filepath}: {e}")
        return False

def main():
    # Process all HTML templates recursively
    count = 0
    for root, dirs, files in os.walk('templates'):
        for file in files:
            if file.endswith('.html'):
                filepath = os.path.join(root, file)
                if process_file(filepath):
                    count += 1
    
    print(f"\n✅ Processed {count} template files!")

if __name__ == '__main__':
    main()
