#!/usr/bin/env python3
import re

# Lire le fichier
with open('dashboard/views.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Remplacer tous les _('...') par le texte direct
# Pattern pour capturer le contenu entre les guillemets dans _('...')
content = re.sub(r"_\('([^']+)'\)", r"'\1'", content)
content = re.sub(r'_\("([^"]+)"\)', r'"\1"', content)

# Pour les cas avec concaténation comme _('Message de') + f' {var}'
# On remplace _('Message de') par 'Message de'
content = re.sub(r"_\('([^']+)'\)\s*\+", r"'\1' +", content)

# Écrire le fichier
with open('dashboard/views.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("✓ Tous les _('...') ont été remplacés dans dashboard/views.py")
