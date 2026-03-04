#!/usr/bin/env python
"""
Rapport complet du dashboard CGA
"""
import os
import django
from pathlib import Path

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'main.settings')
django.setup()

from django.urls import reverse
from dashboard import views

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / 'templates' / 'dashboard'

# Mapping exact des URLs, vues et templates
DASHBOARD_STRUCTURE = [
    {
        'section': 'Dashboard Principal',
        'routes': [
            {
                'url_name': 'dashboard:home',
                'view': 'DashboardHomeView',
                'template': 'dashboard/home.html',
                'description': 'Page d\'accueil du dashboard'
            }
        ]
    },
    {
        'section': 'Gestion des Clients',
        'routes': [
            {
                'url_name': 'dashboard:client_list',
                'view': 'ClientListView',
                'template': 'dashboard/clients/list.html',
                'description': 'Liste des clients'
            },
            {
                'url_name': 'dashboard:client_create',
                'view': 'ClientCreateView',
                'template': 'dashboard/clients/form.html',
                'description': 'Création d\'un client'
            },
            {
                'url_name': 'dashboard:client_detail',
                'view': 'ClientDetailView',
                'template': 'dashboard/clients/detail.html',
                'description': 'Détail d\'un client'
            },
            {
                'url_name': 'dashboard:client_update',
                'view': 'ClientUpdateView',
                'template': 'dashboard/clients/form.html',
                'description': 'Modification d\'un client'
            },
            {
                'url_name': 'dashboard:client_delete',
                'view': 'ClientDeleteView',
                'template': None,
                'description': 'Suppression d\'un client'
            }
        ]
    },
    {
        'section': 'Gestion des Projets',
        'routes': [
            {
                'url_name': 'dashboard:project_list',
                'view': 'ProjectListView',
                'template': 'dashboard/projects/list.html',
                'description': 'Liste des projets'
            },
            {
                'url_name': 'dashboard:project_create',
                'view': 'ProjectCreateView',
                'template': 'dashboard/projects/form.html',
                'description': 'Création d\'un projet'
            },
            {
                'url_name': 'dashboard:project_detail',
                'view': 'ProjectDetailView',
                'template': 'dashboard/projects/detail.html',
                'description': 'Détail d\'un projet'
            },
            {
                'url_name': 'dashboard:project_update',
                'view': 'ProjectUpdateView',
                'template': 'dashboard/projects/form.html',
                'description': 'Modification d\'un projet'
            },
            {
                'url_name': 'dashboard:project_delete',
                'view': 'ProjectDeleteView',
                'template': None,
                'description': 'Suppression d\'un projet'
            }
        ]
    },
    {
        'section': 'Gestion Financière',
        'routes': [
            {
                'url_name': 'dashboard:finance_overview',
                'view': 'FinanceOverviewView',
                'template': 'dashboard/finance/overview.html',
                'description': 'Vue d\'ensemble financière'
            },
            {
                'url_name': 'dashboard:invoice_list',
                'view': 'InvoiceListView',
                'template': 'dashboard/finance/invoice_list.html',
                'description': 'Liste des factures'
            },
            {
                'url_name': 'dashboard:invoice_create',
                'view': 'InvoiceCreateView',
                'template': 'dashboard/finance/invoice_form.html',
                'description': 'Création d\'une facture'
            },
            {
                'url_name': 'dashboard:invoice_detail',
                'view': 'InvoiceDetailView',
                'template': 'dashboard/finance/invoice_detail.html',
                'description': 'Détail d\'une facture'
            },
            {
                'url_name': 'dashboard:invoice_pdf',
                'view': 'InvoicePDFView',
                'template': None,
                'description': 'Export PDF de facture'
            },
            {
                'url_name': 'dashboard:payment_list',
                'view': 'PaymentListView',
                'template': 'dashboard/finance/payment_list.html',
                'description': 'Liste des paiements'
            },
            {
                'url_name': 'dashboard:payment_create',
                'view': 'PaymentCreateView',
                'template': 'dashboard/finance/payment_form.html',
                'description': 'Enregistrement d\'un paiement'
            },
            {
                'url_name': 'dashboard:expense_list',
                'view': 'ExpenseListView',
                'template': 'dashboard/finance/expense_list.html',
                'description': 'Liste des dépenses'
            },
            {
                'url_name': 'dashboard:expense_create',
                'view': 'ExpenseCreateView',
                'template': 'dashboard/finance/expense_form.html',
                'description': 'Enregistrement d\'une dépense'
            },
            {
                'url_name': 'dashboard:report_list',
                'view': 'FinancialReportListView',
                'template': 'dashboard/finance/report_list.html',
                'description': 'Liste des rapports financiers'
            },
            {
                'url_name': 'dashboard:generate_report',
                'view': 'GenerateReportView',
                'template': None,
                'description': 'Génération d\'un rapport'
            }
        ]
    },
    {
        'section': 'Gestion des Services',
        'routes': [
            {
                'url_name': 'dashboard:service_list',
                'view': 'ServiceListView',
                'template': 'dashboard/services/list.html',
                'description': 'Liste des services'
            },
            {
                'url_name': 'dashboard:service_create',
                'view': 'ServiceCreateView',
                'template': 'dashboard/services/form.html',
                'description': 'Création d\'un service'
            },
            {
                'url_name': 'dashboard:service_detail',
                'view': 'ServiceDetailView',
                'template': 'dashboard/services/detail.html',
                'description': 'Détail d\'un service'
            },
            {
                'url_name': 'dashboard:service_update',
                'view': 'ServiceUpdateView',
                'template': 'dashboard/services/form.html',
                'description': 'Modification d\'un service'
            },
            {
                'url_name': 'dashboard:service_delete',
                'view': 'ServiceDeleteView',
                'template': 'dashboard/services/confirm_delete.html',
                'description': 'Suppression d\'un service'
            }
        ]
    },
    {
        'section': 'IA & Analytiques',
        'routes': [
            {
                'url_name': 'dashboard:ai_analytics',
                'view': 'AIAnalyticsView',
                'template': 'dashboard/ai/analytics.html',
                'description': 'Tableau de bord IA'
            },
            {
                'url_name': 'dashboard:risk_alerts',
                'view': 'RiskAlertListView',
                'template': 'dashboard/ai/risk_alerts.html',
                'description': 'Alertes de risque'
            }
        ]
    },
    {
        'section': 'Contacts & Devis',
        'routes': [
            {
                'url_name': 'dashboard:contact_list',
                'view': 'ContactListView',
                'template': 'dashboard/contacts/list.html',
                'description': 'Liste des contacts'
            },
            {
                'url_name': 'dashboard:contact_detail',
                'view': 'ContactDetailView',
                'template': 'dashboard/contacts/detail.html',
                'description': 'Détail d\'un contact'
            },
            {
                'url_name': 'dashboard:quote_list',
                'view': 'QuoteListView',
                'template': 'dashboard/quotes/list.html',
                'description': 'Liste des devis'
            },
            {
                'url_name': 'dashboard:quote_detail',
                'view': 'QuoteDetailView',
                'template': 'dashboard/quotes/detail.html',
                'description': 'Détail d\'un devis'
            }
        ]
    },
    {
        'section': 'Partenaires',
        'routes': [
            {
                'url_name': 'dashboard:partner_list',
                'view': 'PartnerListView',
                'template': 'dashboard/partners/list.html',
                'description': 'Liste des partenaires'
            },
            {
                'url_name': 'dashboard:partner_create',
                'view': 'PartnerCreateView',
                'template': 'dashboard/partners/form.html',
                'description': 'Création d\'un partenaire'
            },
            {
                'url_name': 'dashboard:partner_update',
                'view': 'PartnerUpdateView',
                'template': 'dashboard/partners/form.html',
                'description': 'Modification d\'un partenaire'
            },
            {
                'url_name': 'dashboard:partner_delete',
                'view': 'PartnerDeleteView',
                'template': 'dashboard/partners/confirm_delete.html',
                'description': 'Suppression d\'un partenaire'
            }
        ]
    },
    {
        'section': 'Configuration',
        'routes': [
            {
                'url_name': 'dashboard:notifications',
                'view': 'NotificationListView',
                'template': 'dashboard/notifications.html',
                'description': 'Liste des notifications'
            },
            {
                'url_name': 'dashboard:mark_notification_read',
                'view': 'MarkNotificationReadView',
                'template': None,
                'description': 'Marquer notification comme lue'
            },
            {
                'url_name': 'dashboard:profile',
                'view': 'ProfileView',
                'template': 'dashboard/profile/edit.html',
                'description': 'Édition du profil'
            },
            {
                'url_name': 'dashboard:site_settings',
                'view': 'SiteSettingsView',
                'template': 'dashboard/settings/site_settings.html',
                'description': 'Paramètres du site'
            }
        ]
    }
]

def generate_report():
    """Génère un rapport complet du dashboard"""
    print("\n" + "🎯" * 35)
    print(" " * 18 + "RAPPORT COMPLET DU DASHBOARD CGA")
    print("🎯" * 35 + "\n")
    
    total_routes = 0
    total_views_ok = 0
    total_templates_ok = 0
    total_urls_ok = 0
    
    missing_items = []
    
    for section_data in DASHBOARD_STRUCTURE:
        print("=" * 70)
        print(f"📦 {section_data['section'].upper()}")
        print("=" * 70)
        
        for route in section_data['routes']:
            total_routes += 1
            print(f"\n🔹 {route['description']}")
            print(f"   Route: {route['url_name']}")
            
            # Test URL
            try:
                if 'pk' in route['url_name'] or 'detail' in route['url_name'] or 'update' in route['url_name'] or 'delete' in route['url_name']:
                    url = reverse(route['url_name'], kwargs={'pk': 1})
                else:
                    url = reverse(route['url_name'])
                print(f"   ✅ URL: {url}")
                total_urls_ok += 1
            except Exception as e:
                print(f"   ❌ URL: Erreur - {str(e)[:40]}")
                missing_items.append(('URL', route['url_name'], route['description']))
            
            # Test Vue
            if hasattr(views, route['view']):
                print(f"   ✅ Vue: {route['view']}")
                total_views_ok += 1
            else:
                print(f"   ❌ Vue: {route['view']} - MANQUANTE")
                missing_items.append(('Vue', route['view'], route['description']))
            
            # Test Template
            if route['template']:
                template_path = BASE_DIR / 'templates' / route['template']
                if template_path.exists():
                    print(f"   ✅ Template: {route['template']}")
                    total_templates_ok += 1
                else:
                    print(f"   ❌ Template: {route['template']} - MANQUANT")
                    missing_items.append(('Template', route['template'], route['description']))
            else:
                print(f"   ℹ️  Template: N/A (pas de template requis)")
        
        print()
    
    # Résumé global
    print("\n" + "=" * 70)
    print("📊 RÉSUMÉ GLOBAL DU DASHBOARD")
    print("=" * 70)
    
    print(f"\n📈 Routes totales: {total_routes}")
    print(f"   ✅ URLs fonctionnelles: {total_urls_ok}/{total_routes} ({(total_urls_ok/total_routes)*100:.1f}%)")
    print(f"   ✅ Vues disponibles: {total_views_ok}/{total_routes} ({(total_views_ok/total_routes)*100:.1f}%)")
    
    templates_with_requirement = sum(1 for s in DASHBOARD_STRUCTURE for r in s['routes'] if r['template'])
    print(f"   ✅ Templates présents: {total_templates_ok}/{templates_with_requirement} ({(total_templates_ok/templates_with_requirement)*100:.1f}%)")
    
    if missing_items:
        print(f"\n⚠️  Éléments manquants ({len(missing_items)}):")
        for item_type, item_name, description in missing_items:
            print(f"   - {item_type}: {item_name}")
            print(f"     └─ Pour: {description}")
    else:
        print("\n✅ ✅ ✅  TOUT EST PARFAITEMENT CONFIGURÉ!  ✅ ✅ ✅")
    
    # État général
    print("\n" + "=" * 70)
    print("🏆 ÉTAT GÉNÉRAL DU DASHBOARD")
    print("=" * 70)
    
    completion_rate = ((total_urls_ok + total_views_ok + total_templates_ok) / 
                       (total_routes * 2 + templates_with_requirement)) * 100
    
    print(f"\n📊 Taux de complétion: {completion_rate:.1f}%")
    
    if completion_rate >= 95:
        print("🏆 EXCELLENT - Dashboard pleinement opérationnel!")
    elif completion_rate >= 80:
        print("✅ TRÈS BON - Dashboard largement fonctionnel")
    elif completion_rate >= 60:
        print("⚠️  BON - Quelques éléments à compléter")
    else:
        print("🚧 EN DÉVELOPPEMENT - Plusieurs éléments manquants")
    
    print("\n" + "=" * 70)

if __name__ == '__main__':
    generate_report()
