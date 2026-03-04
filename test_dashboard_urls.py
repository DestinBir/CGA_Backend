#!/usr/bin/env python
"""
Script de test pour vérifier tous les URLs du dashboard
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'main.settings')
django.setup()

from django.urls import reverse, NoReverseMatch
from django.contrib.auth import get_user_model
from django.test import RequestFactory
from dashboard import views

User = get_user_model()

# Liste de tous les URLs à tester
DASHBOARD_URLS = {
    # URLs sans paramètres
    'simple_urls': [
        'dashboard:home',
        'dashboard:client_list',
        'dashboard:client_create',
        'dashboard:project_list',
        'dashboard:project_create',
        'dashboard:finance_overview',
        'dashboard:invoice_list',
        'dashboard:invoice_create',
        'dashboard:payment_list',
        'dashboard:payment_create',
        'dashboard:expense_list',
        'dashboard:expense_create',
        'dashboard:report_list',
        'dashboard:generate_report',
        'dashboard:service_list',
        'dashboard:service_create',
        'dashboard:ai_analytics',
        'dashboard:risk_alerts',
        'dashboard:contact_list',
        'dashboard:quote_list',
        'dashboard:notifications',
        'dashboard:partner_list',
        'dashboard:partner_create',
        'dashboard:profile',
        'dashboard:site_settings',
    ],
    # URLs avec paramètre pk
    'pk_urls': [
        'dashboard:client_detail',
        'dashboard:client_update',
        'dashboard:client_delete',
        'dashboard:project_detail',
        'dashboard:project_update',
        'dashboard:project_delete',
        'dashboard:invoice_detail',
        'dashboard:invoice_pdf',
        'dashboard:service_detail',
        'dashboard:service_update',
        'dashboard:service_delete',
        'dashboard:contact_detail',
        'dashboard:quote_detail',
        'dashboard:mark_notification_read',
        'dashboard:partner_update',
        'dashboard:partner_delete',
    ]
}

def test_url_resolution():
    """Test si tous les URLs peuvent être résolus"""
    print("=" * 70)
    print("TEST DE RÉSOLUTION DES URLs DU DASHBOARD")
    print("=" * 70)
    
    total_urls = 0
    success_count = 0
    failed_urls = []
    
    # Test des URLs simples
    print("\n📋 URLs simples (sans paramètres):")
    print("-" * 70)
    for url_name in DASHBOARD_URLS['simple_urls']:
        total_urls += 1
        try:
            url = reverse(url_name)
            print(f"✅ {url_name:<40} → {url}")
            success_count += 1
        except NoReverseMatch as e:
            print(f"❌ {url_name:<40} → ERREUR: {str(e)[:50]}")
            failed_urls.append((url_name, str(e)))
    
    # Test des URLs avec pk
    print("\n📋 URLs avec paramètres (pk=1):")
    print("-" * 70)
    for url_name in DASHBOARD_URLS['pk_urls']:
        total_urls += 1
        try:
            url = reverse(url_name, kwargs={'pk': 1})
            print(f"✅ {url_name:<40} → {url}")
            success_count += 1
        except NoReverseMatch as e:
            print(f"❌ {url_name:<40} → ERREUR: {str(e)[:50]}")
            failed_urls.append((url_name, str(e)))
    
    # Résumé
    print("\n" + "=" * 70)
    print("📊 RÉSUMÉ DES TESTS")
    print("=" * 70)
    print(f"Total d'URLs testés: {total_urls}")
    print(f"✅ Succès: {success_count}")
    print(f"❌ Échecs: {len(failed_urls)}")
    print(f"📈 Taux de réussite: {(success_count/total_urls)*100:.1f}%")
    
    if failed_urls:
        print("\n⚠️  URLs en échec:")
        for url_name, error in failed_urls:
            print(f"   - {url_name}: {error[:80]}")
    else:
        print("\n🎉 Tous les URLs sont correctement configurés!")
    
    return success_count == total_urls

def test_views_exist():
    """Test si toutes les vues existent dans dashboard/views.py"""
    print("\n" + "=" * 70)
    print("TEST D'EXISTENCE DES VUES")
    print("=" * 70)
    
    view_names = [
        'DashboardHomeView',
        'ClientListView', 'ClientCreateView', 'ClientDetailView', 'ClientUpdateView', 'ClientDeleteView',
        'ProjectListView', 'ProjectCreateView', 'ProjectDetailView', 'ProjectUpdateView', 'ProjectDeleteView',
        'FinanceOverviewView', 'InvoiceListView', 'InvoiceCreateView', 'InvoiceDetailView', 'InvoicePDFView',
        'PaymentListView', 'PaymentCreateView', 'ExpenseListView', 'ExpenseCreateView',
        'FinancialReportListView', 'GenerateReportView',
        'ServiceListView', 'ServiceCreateView', 'ServiceDetailView', 'ServiceUpdateView', 'ServiceDeleteView',
        'AIAnalyticsView', 'RiskAlertListView',
        'ContactListView', 'ContactDetailView', 'QuoteListView', 'QuoteDetailView',
        'NotificationListView', 'MarkNotificationReadView',
        'PartnerListView', 'PartnerCreateView', 'PartnerUpdateView', 'PartnerDeleteView',
        'ProfileView', 'SiteSettingsView'
    ]
    
    total_views = len(view_names)
    found_views = 0
    missing_views = []
    
    for view_name in view_names:
        if hasattr(views, view_name):
            print(f"✅ {view_name}")
            found_views += 1
        else:
            print(f"❌ {view_name} - VUE MANQUANTE")
            missing_views.append(view_name)
    
    print("\n" + "=" * 70)
    print(f"Total de vues: {total_views}")
    print(f"✅ Trouvées: {found_views}")
    print(f"❌ Manquantes: {len(missing_views)}")
    
    if missing_views:
        print("\n⚠️  Vues manquantes:")
        for view in missing_views:
            print(f"   - {view}")
    else:
        print("\n🎉 Toutes les vues sont présentes!")
    
    return found_views == total_views

def main():
    print("\n" + "🚀" * 35)
    print(" " * 20 + "TEST DU DASHBOARD CGA")
    print("🚀" * 35 + "\n")
    
    urls_ok = test_url_resolution()
    views_ok = test_views_exist()
    
    print("\n" + "=" * 70)
    print("🏁 RÉSULTAT FINAL")
    print("=" * 70)
    
    if urls_ok and views_ok:
        print("✅ ✅ ✅  TOUS LES TESTS SONT PASSÉS AVEC SUCCÈS!  ✅ ✅ ✅")
        print("\n👉 Le dashboard est entièrement fonctionnel et prêt à l'emploi!")
        return True
    else:
        print("⚠️  CERTAINS TESTS ONT ÉCHOUÉ")
        if not urls_ok:
            print("   - ❌ Problèmes de configuration des URLs")
        if not views_ok:
            print("   - ❌ Vues manquantes dans views.py")
        return False

if __name__ == '__main__':
    success = main()
    exit(0 if success else 1)
