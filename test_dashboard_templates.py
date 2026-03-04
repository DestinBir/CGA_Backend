#!/usr/bin/env python
"""
Script de test pour vérifier l'existence des templates du dashboard
"""
import os
from pathlib import Path

# Chemin de base du projet
BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / 'templates' / 'dashboard'

# Liste des templates attendus
EXPECTED_TEMPLATES = {
    'home.html': 'Dashboard principal',
    
    # Clients
    'clients/list.html': 'Liste des clients',
    'clients/detail.html': 'Détail d\'un client',
    'clients/form.html': 'Formulaire de création/édition',
    'clients/confirm_delete.html': 'Confirmation de suppression',
    
    # Projets
    'projects/list.html': 'Liste des projets',
    'projects/detail.html': 'Détail d\'un projet',
    'projects/form.html': 'Formulaire de création/édition',
    'projects/confirm_delete.html': 'Confirmation de suppression',
    
    # Finance
    'finance/overview.html': 'Vue d\'ensemble financière',
    'finance/invoices/list.html': 'Liste des factures',
    'finance/invoices/detail.html': 'Détail d\'une facture',
    'finance/invoices/form.html': 'Formulaire de facture',
    'finance/payments/list.html': 'Liste des paiements',
    'finance/payments/form.html': 'Formulaire de paiement',
    'finance/expenses/list.html': 'Liste des dépenses',
    'finance/expenses/form.html': 'Formulaire de dépense',
    'finance/reports/list.html': 'Liste des rapports',
    'finance/reports/generate.html': 'Génération de rapport',
    
    # Services
    'services/list.html': 'Liste des services',
    'services/detail.html': 'Détail d\'un service',
    'services/form.html': 'Formulaire de service',
    'services/confirm_delete.html': 'Confirmation de suppression',
    
    # AI & Analytics
    'ai/analytics.html': 'Analytiques IA',
    'ai/risk_alerts.html': 'Alertes de risque',
    
    # Contacts & Quotes
    'contacts/list.html': 'Liste des contacts',
    'contacts/detail.html': 'Détail d\'un contact',
    'quotes/list.html': 'Liste des devis',
    'quotes/detail.html': 'Détail d\'un devis',
    
    # Notifications
    'notifications/list.html': 'Liste des notifications',
    
    # Partenaires
    'partners/list.html': 'Liste des partenaires',
    'partners/form.html': 'Formulaire de partenaire',
    'partners/confirm_delete.html': 'Confirmation de suppression',
    
    # Profil
    'profile/edit.html': 'Édition du profil',
    
    # Paramètres
    'settings/site_settings.html': 'Paramètres du site',
}

def test_templates_exist():
    """Test si tous les templates existent"""
    print("=" * 70)
    print("TEST D'EXISTENCE DES TEMPLATES DU DASHBOARD")
    print("=" * 70)
    print(f"\nRépertoire des templates: {TEMPLATES_DIR}")
    print()
    
    total_templates = len(EXPECTED_TEMPLATES)
    found_templates = 0
    missing_templates = []
    
    for template_path, description in EXPECTED_TEMPLATES.items():
        full_path = TEMPLATES_DIR / template_path
        if full_path.exists():
            print(f"✅ {template_path:<45} ({description})")
            found_templates += 1
        else:
            print(f"❌ {template_path:<45} ({description}) - MANQUANT")
            missing_templates.append((template_path, description))
    
    # Résumé
    print("\n" + "=" * 70)
    print("📊 RÉSUMÉ DES TESTS DE TEMPLATES")
    print("=" * 70)
    print(f"Total de templates attendus: {total_templates}")
    print(f"✅ Trouvés: {found_templates}")
    print(f"❌ Manquants: {len(missing_templates)}")
    print(f"📈 Taux de réussite: {(found_templates/total_templates)*100:.1f}%")
    
    if missing_templates:
        print("\n⚠️  Templates manquants:")
        for template, desc in missing_templates:
            print(f"   - {template}: {desc}")
    else:
        print("\n🎉 Tous les templates sont présents!")
    
    return found_templates == total_templates

def scan_extra_templates():
    """Scanne le répertoire pour trouver des templates supplémentaires"""
    print("\n" + "=" * 70)
    print("SCAN DES TEMPLATES SUPPLÉMENTAIRES")
    print("=" * 70)
    
    if not TEMPLATES_DIR.exists():
        print(f"⚠️  Le répertoire {TEMPLATES_DIR} n'existe pas!")
        return
    
    all_templates = []
    for root, dirs, files in os.walk(TEMPLATES_DIR):
        for file in files:
            if file.endswith('.html'):
                rel_path = Path(root).relative_to(TEMPLATES_DIR) / file
                all_templates.append(str(rel_path))
    
    extra_templates = [t for t in all_templates if t not in EXPECTED_TEMPLATES.keys()]
    
    if extra_templates:
        print(f"\n📋 Templates supplémentaires trouvés ({len(extra_templates)}):")
        for template in sorted(extra_templates):
            print(f"   + {template}")
    else:
        print("\nℹ️  Aucun template supplémentaire trouvé (structure conforme)")
    
    print(f"\n📊 Total de templates HTML: {len(all_templates)}")

def main():
    print("\n" + "📄" * 35)
    print(" " * 15 + "TEST DES TEMPLATES DU DASHBOARD")
    print("📄" * 35 + "\n")
    
    templates_ok = test_templates_exist()
    scan_extra_templates()
    
    print("\n" + "=" * 70)
    print("🏁 RÉSULTAT FINAL")
    print("=" * 70)
    
    if templates_ok:
        print("✅ ✅ ✅  TOUS LES TEMPLATES SONT PRÉSENTS!  ✅ ✅ ✅")
        return True
    else:
        print("⚠️  CERTAINS TEMPLATES SONT MANQUANTS")
        print("   💡 Créez les templates manquants pour avoir un dashboard complet")
        return False

if __name__ == '__main__':
    success = main()
    exit(0 if success else 1)
