# CGA - Code, Growth, Alive

## 🎯 À propos

CGA (Code, Growth, Alive) est une startup technologique basée à Bukavu, RDC. Ce projet est une **application Django full-stack complète** comprenant :

- **Site web institutionnel** bilingue (Français/Anglais)
- **Système de gestion interne** pour clients, projets, finances, services
- **Module d'Intelligence Artificielle** pour l'analyse et les prédictions
- **Interface d'administration Django** personnalisée

## 🏗️ Architecture

Le projet est structuré en **8 applications Django modulaires** :

### Applications principales

1. **accounts** - Gestion des utilisateurs et authentification
   - Modèle User personnalisé avec rôles (admin, direction, project_manager, finance, marketing, employee)
   - Système de permissions
   - Login/Logout/Profile

2. **website** - Site web public
   - Page d'accueil dynamique
   - Services
   - Intelligence Artificielle  
   - À propos
   - Contact
   - Témoignages et équipe

3. **services** - Catalogue de services CGA
   - Développement Web & Mobile
   - ERP / CRM
   - Infrastructure & Réseaux
   - Design & Multimédia
   - Formation
   - Intelligence Artificielle

4. **clients** - Gestion des clients
   - Informations client (particuliers, entreprises, ONG, gouvernement)
   - Statuts (prospect, actif, inactif, archivé)
   - Documents clients
   - Historique des interactions

5. **projects** - Gestion de projets
   - Projets avec budget, dépenses, délais
   - Statuts (planning, in_progress, completed, on_hold, cancelled)
   - Priorités (low, medium, high, urgent)
   - Équipes et responsables
   - Jalons (milestones)
   - Documents de projet

6. **finance** - Gestion financière
   - Factures avec statuts et échéances
   - Paiements (cash, bank_transfer, mobile_money)
   - Dépenses par catégorie
   - Rapports financiers mensuels

7. **dashboard** - Tableau de bord de gestion
   - Widgets personnalisables
   - Notifications système
   - Logs d'activité
   - Statistiques et indicateurs

8. **ai_engine** - Intelligence Artificielle
   - Modèles de prédiction
   - Analyses IA
   - Alertes de risque

## 🚀 Installation et Configuration

### Prérequis

- Python 3.12+
- pip
- virtualenv

### Installation

```bash
# 1. Cloner le dépôt (si applicable)
cd /home/destin-biringanine/Projets/CGA_Backend

# 2. Créer et activer l'environnement virtuel
python -m venv venv
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate  # Windows

# 3. Installer les dépendances
pip install -r requirements.txt

# 4. Créer les migrations (déjà fait)
python manage.py makemigrations
python manage.py migrate

# 5. Créer un superuser (déjà fait - voir ci-dessous)
python create_superuser.py

# 6. Charger les données d'exemple (déjà fait)
python load_sample_data.py

# 7. Démarrer le serveur
python manage.py runserver 8001
```

### Accès à l'application

- **Site web**: http://127.0.0.1:8001/
- **Dashboard**: http://127.0.0.1:8001/dashboard/
- **Admin Django**: http://127.0.0.1:8001/admin/

### Comptes de test

#### Compte Administrateur
```
Username: admin
Email: admin@cga.cd
Password: admin123
Role: admin
```

#### Autres utilisateurs
```
Username: marie_cto (Direction)
Username: paul_pm (Project Manager)
Username: alice_finance (Finance)
Password pour tous: password123
```

## 🌐 Système Bilingue (i18n)

Le projet supporte le **Français** (par défaut) et l'**Anglais**.

### Changement de langue

La langue se change via le sélecteur dans la navbar du site web.

### Ajouter/Modifier des traductions

```bash
# 1. Générer les fichiers de traduction
python manage.py makemessages -l en

# 2. Éditer les fichiers .po dans locale/en/LC_MESSAGES/

# 3. Compiler les traductions
python manage.py compilemessages
```

## 🎨 Design & Thème

### Palette de couleurs

- **Noir primaire**: `#000000` (Fond principal)
- **Rouge primaire**: `#dc3545` (CTA, liens, accents)
- **Gris foncé**: `#1a1a1a` (Cards, sections)
- **Texte**: `#ffffff` (Sur fond noir), `#e0e0e0` (Secondaire)

### Composants

Le design utilise :
- Bootstrap 5.3.0 pour la structure responsive
- Font Awesome 6.4.0 pour les icônes
- Police Inter (Google Fonts)
- CSS personnalisé dans `static/css/main.css`

## 📊 Données d'exemple

Le script `load_sample_data.py` a créé :

- ✅ Page d'accueil configurée
- ✅ 4 services (Web, Mobile, IA, Consulting)
- ✅ 3 clients (BeeTech, EduTech, StartUp Hub)
- ✅ 4 utilisateurs (admin + 3 employés)
- ✅ 3 projets avec jalons
- ✅ 3 factures
- ✅ 2 témoignages clients

## 🔒 Système de Permissions

### Rôles et permissions

| Rôle | Accès Dashboard | Gestion Projets | Gestion Finance | Gestion Services |
|------|----------------|-----------------|-----------------|------------------|
| **admin** | ✅ Complet | ✅ | ✅ | ✅ |
| **direction** | ✅ Complet | ✅ | ✅ | ✅ |
| **project_manager** | ✅ Limité | ✅ | ❌ | ❌ |
| **finance** | ✅ Limité | ❌ | ✅ | ❌ |
| **marketing** | ✅ Limité | ❌ | ❌ | ✅ |
| **employee** | ✅ Lecture seule | ❌ | ❌ | ❌ |

## 📁 Structure du Projet

```
CGA_Backend/
├── accounts/           # Utilisateurs et authentification
├── ai_engine/          # Module IA
├── clients/            # Gestion clients
├── dashboard/          # Interface de gestion
├── finance/            # Finance et facturation
├── main/               # Configuration Django
├── projects/           # Gestion de projets
├── services/           # Catalogue de services
├── website/            # Site web public
├── static/             # Fichiers statiques (CSS, JS, images)
├── templates/          # Templates Django
│   ├── base.html
│   ├── website_base.html
│   ├── dashboard_base.html
│   ├── components/
│   ├── website/
│   ├── dashboard/
│   └── accounts/
├── locale/             # Fichiers de traduction (FR/EN)
├── media/              # Uploads utilisateur
├── venv/               # Environnement virtuel
├── db.sqlite3          # Base de données SQLite
├── manage.py
├── requirements.txt
├── create_superuser.py
├── load_sample_data.py
└── README.md
```

## 🛠️ Technologies Utilisées

### Backend
- Django 5.0
- Python 3.12
- SQLite (dev) / PostgreSQL (production recommandé)

### Frontend
- Bootstrap 5.3.0
- Font Awesome 6.4.0
- jQuery 3.6.0
- CSS personnalisé

### Fonctionnalités Django
- Django ORM
- Django Templates
- Django Forms
- Django Admin personnalisé
- Django i18n (Internationalisation)
- Django Auth avec User personnalisé
- Django Messages Framework
- Django Static Files

## 📱 Pages du Site Web

### Pages publiques
- **/** - Accueil avec hero, services, témoignages
- **/about/** - À propos de CGA
- **/services/** - Liste des services
- **/services/<slug>/** - Détail d'un service
- **/ai/** - Intelligence Artificielle
- **/contact/** - Formulaire de contact

### Pages Dashboard (authentification requise)
- **/dashboard/** - Vue d'ensemble
- **/dashboard/clients/** - Gestion clients
- **/dashboard/projects/** - Gestion projets
- **/dashboard/finance/** - Finances et factures
- **/dashboard/services/** - Gestion services
- **/dashboard/ai/** - Analyses IA
- **/dashboard/notifications/** - Notifications

### Authentification
- **/accounts/login/** - Connexion
- **/accounts/logout/** - Déconnexion
- **/accounts/profile/** - Profil utilisateur

## 🎯 Prochaines Étapes

### À développer
1. **Génération PDF des factures** avec ReportLab ou WeasyPrint
2. **Envoi d'emails** (confirmation commandes, rappels factures)
3. **API REST optionnelle** avec Django REST Framework
4. **Module de chat/messaging** pour communication équipe
5. **Système de notifications push**
6. **Export Excel/CSV** des données
7. **Graphiques et statistiques avancés** avec Chart.js
8. **Module IA fonctionnel** avec scikit-learn/TensorFlow
9. **Tests unitaires** avec pytest
10. **Déploiement production** (Gunicorn, Nginx, PostgreSQL)

### Optimisations
- Mise en cache avec Redis
- Recherche full-text avec Elasticsearch
- CDN pour les fichiers statiques
- Compression d'images automatique
- Lazy loading des composants

## 🚀 Déploiement Production

### Configuration recommandée

```python
# settings.py (production)
DEBUG = False
ALLOWED_HOSTS = ['cga.cd', 'www.cga.cd']

# Base de données PostgreSQL
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'cga_db',
        'USER': 'cga_user',
        'PASSWORD': 'secure_password',
        'HOST': 'localhost',
        'PORT': '5432',
    }
}

# Sécurité
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_BROWSER_XSS_FILTER = True
```

### Commandes de déploiement

```bash
# Collecter les fichiers statiques
python manage.py collectstatic --noinput

# Créer les migrations
python manage.py makemigrations
python manage.py migrate

# Créer le superuser
python manage.py createsuperuser
```

## 📞 Support & Contact

**CGA - Code, Growth, Alive**  
📍 Bukavu, République Démocratique du Congo  
📧 Email: contact@cga.cd  
🌐 Site: http://127.0.0.1:8001/ (dev)

---

**Développé avec ❤️ pour CGA**  
*Transformons vos idées en solutions numériques vivantes*
