#!/usr/bin/env python
"""
Script de test pour envoyer une newsletter exemple
Utilisation: python test_newsletter.py
"""

import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'main.settings')
django.setup()

from website.models import Newsletter, NewsletterSubscription
from accounts.models import User
from django.utils import timezone
from core.notifications import send_newsletter_to_subscribers

def create_test_newsletter():
    """Crée une newsletter de test"""
    
    # Vérifier qu'il y a des abonnés
    active_subs = NewsletterSubscription.objects.filter(is_active=True).count()
    print(f"✓ Abonnés actifs: {active_subs}")
    
    if active_subs == 0:
        print("⚠️  Aucun abonné trouvé!")
        return
    
    # Créer une newsletter
    newsletter = Newsletter.objects.create(
        title="Newsletter Test - " + timezone.now().strftime("%d/%m/%Y %H:%M"),
        subject="🎉 Newsletter Test CGA - Bienvenue!",
        content_html="""
        <h1>Bienvenue dans la Newsletter CGA!</h1>
        
        <p>Bonjour,</p>
        
        <p>Ceci est votre première newsletter du système CGA avec une vraie fonctionnalité d'envoi de masse!</p>
        
        <h2>📌 Au programme</h2>
        <ul>
            <li><strong>System de newsletter complet</strong> - Modèles, Admin, Templates</li>
            <li><strong>Envoi de masse</strong> - À tous les abonnés en un seul clic</li>
            <li><strong>Suivi des envois</strong> - Logs détaillés pour chaque email</li>
            <li><strong>Stats en temps réel</strong> - Successs/Failed counts</li>
        </ul>
        
        <h2>🚀 Prochaines étapes</h2>
        
        <blockquote>
            "La communication est la clé du succès"
        </blockquote>
        
        <p>Vous pouvez maintenant:</p>
        <ol>
            <li>Créer des newsletters via l'admin Django</li>
            <li>Ajouter du HTML riche (images, liens, formatage)</li>
            <li>Envoyer à tous les abonnés actifs</li>
            <li>Suivre chaque envoi via les logs</li>
        </ol>
        
        <hr/>
        
        <p style="text-align: center; font-size: 12px; color: #666;">
            Vous recevez cet email car vous êtes abonné à notre newsletter.<br/>
            Pour vous désabonner, contactez-nous directement.
        </p>
        """,
        status='draft',
        created_by=User.objects.filter(role='admin').first() or User.objects.first(),
    )
    
    print(f"\n✓ Newsletter créée: {newsletter.title}")
    print(f"  - Status: {newsletter.status}")
    print(f"  - Subject: {newsletter.subject}")
    
    # Envoyer la newsletter
    print(f"\n📧 Envoi en cours...")
    try:
        sent_count = send_newsletter_to_subscribers(newsletter)
        print(f"✅ Newsletter envoyée avec succès!")
        print(f"  - Emails envoyés: {sent_count}")
        print(f"  - Status mis à jour: {newsletter.status}")
        print(f"  - Timestamp: {newsletter.sent_at}")
        
        # Afficher les logs
        from website.models import NewsletterLog
        logs = NewsletterLog.objects.filter(newsletter=newsletter)
        success = logs.filter(status='success').count()
        failed = logs.filter(status='failed').count()
        
        print(f"\n📊 Résultats:")
        print(f"  - Succès: {success}")
        print(f"  - Échecs: {failed}")
        
        if failed > 0:
            print(f"\n⚠️  Détails des échecs:")
            for log in logs.filter(status='failed'):
                print(f"  - {log.email}: {log.error_message}")
        
    except Exception as e:
        print(f"❌ Erreur lors de l'envoi: {str(e)}")
        newsletter.status = 'failed'
        newsletter.save()

if __name__ == '__main__':
    print("=" * 60)
    print("🧪 TEST NEWSLETTER CGA")
    print("=" * 60)
    create_test_newsletter()
    print("\n✓ Test terminé!")
