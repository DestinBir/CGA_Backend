#!/usr/bin/env python3
"""
Script pour remplacer les balises {% trans %} par des conditionnels bilingues
"""
import re
import glob

# Dictionnaire des traductions FR → EN
TRANSLATIONS = {
    "Résultats Mesurables": "Measurable Results",
    "Nos solutions ont permis à nos clients d'augmenter leur productivité de 40% en moyenne et de réduire leurs coûts opérationnels.": "Our solutions have enabled our clients to increase their productivity by 40% on average and reduce their operationalcosts.",
    "Expertise Technique": "Technical Expertise",
    "Maîtrise des dernières technologies : IA, Cloud, développement web/mobile, ERP/CRM, cybersécurité.": "Mastery of the latest technologies: AI, Cloud, web/mobile development, ERP/CRM, cybersecurity.",
    "Support & Formation": "Support & Training",
    "Accompagnement complet : formation des équipes, maintenance, assistance technique et évolution continue.": "Complete support: team training, maintenance, technical assistance and continuous evolution.",
    "Ce que nous": "What we",
    "Offrons": "Offer",
    "Des solutions technologiques complètes pour propulser votre entreprise vers le succès": "Complete technological solutions to propel your business to success",
    "En savoir plus": "Learn more",
    "Voir tous les services": "View all services",
    "Pourquoi travailler": "Why work",
    "avec nous?": "with us?",
    "Innovation Continue": "Continuous Innovation",
    "Nous adoptons les dernières technologies pour vous offrir des solutions d'avant-garde": "We adopt the latest technologies to offer you cutting-edge solutions",
    "Équipe Experte": "Expert Team",
    "Des professionnels qualifiés et passionnés à votre service": "Qualified and passionate professionals at your service",
    "Qualité Garantie": "Quality Guaranteed",
    "Nous livrons des projets de haute qualité dans les délais convenus": "We deliver high-quality projects on agreed deadlines",
    "Support 24/7": "24/7 Support",
    "Une assistance technique disponible à tout moment pour vous accompagner": "Technical assistance available at any time to support you",
    "Réalisations": "Achievements",
    "Récentes": "Recent",
    "Découvrez quelques-uns de nos projets réussis": "Discover some of our successful projects",
    "Voir le projet": "View project",
    "Tous nos projets": "All our projects",
    "Témoignages": "Testimonials",
    "Clients": "Clients",
    "Ce que disent": "What say",
    "nos clients": "our clients",
    "de nous": "about us",
    "Commencer": "Start",
    "Votre Projet": "Your Project",
    "Prêt à transformer vos idées en réalité ?": "Ready to turn your ideas into reality?",
    "Contactez-nous": "Contact us",
    "Demander un devis": "Request a quote",
}

def replace_trans_tags(content):
    """Replace {% trans "text" %} with bilingual conditional"""
    
    def replacer(match):
        text = match.group(1)
        # Remove escaped quotes
        text = text.replace('\\"', '"').replace("\\'", "'")
        
        # Get translation or use same text
        en_text = TRANSLATIONS.get(text, text)
        
        # Return bilingual conditional
        return f"{{% if LANGUAGE_CODE == 'fr' %}}{text}{{% else %}}{en_text}{{% endif %}}"
    
    # Match {% trans "..." %} or {% trans '...' %}
    pattern = r'{%\s*trans\s+["\']([^"\']+)["\']\s*%}'
    content = re.sub(pattern, replacer, content)
    
    return content

def process_file(filepath):
    """Process a single template file"""
    print(f"Processing: {filepath}")
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Replace {% load i18n %} with {% load translation_helpers %}
    content = content.replace('{% load i18n %}', '{% load translation_helpers %}')
    
    # Replace all {% trans %} tags
    content = replace_trans_tags(content)
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)
    
    print(f"  ✓ Done")

def main():
    # Process all HTML templates
    templates = glob.glob('templates/**/*.html', recursive=True)
    
    print(f"Found {len(templates)} template files")
    
    for template in templates:
        if '{% trans' in open(template, 'r', encoding='utf-8').read():
            process_file(template)
    
    print("\n✓ All templates processed!")

if __name__ == '__main__':
    main()
