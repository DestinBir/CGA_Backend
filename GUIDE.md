# 📖 GUIDE D'UTILISATION - CGA BACKEND

## 🎯 Vue d'ensemble

Ce guide vous explique comment utiliser toutes les fonctionnalités de l'application CGA Backend.

## 🚀 Démarrage Rapide

### Méthode 1: Script automatique
```bash
./start.sh
```

### Méthode 2: Commandes manuelles
```bash
source venv/bin/activate
python manage.py runserver 8001
```

## 🔐 Connexion

### Accéder au site
1. Ouvrir: http://127.0.0.1:8001/
2. Cliquer sur "Connexion" dans la navbar
3. Utiliser les identifiants:
   - **Username**: `admin`
   - **Password**: `admin123`

### Autres comptes de test
- **marie_cto** (Direction) - password123
- **paul_pm** (Project Manager) - password123
- **alice_finance** (Finance) - password123

## 🌐 SITE WEB PUBLIC

### Page d'accueil (/)
- **Hero section** avec titre et CTA
- **Services** présentés sous forme de cards
- **Témoignages** clients
- **Call-to-action** pour démarrer un projet

### Services (/services/)
- **Liste complète** des services CGA
- **Filtrage** par catégorie
- **Détails** de chaque service (cliquer sur une card)

### Intelligence Artificielle (/ai/)
- **Présentation** du module IA
- **Cas d'usage**:
  - Prédiction de délais projet
  - Analyse de rentabilité
  - Détection de risques
  - Recommandations

### À propos (/about/)
- **Histoire** de CGA
- **Mission et vision**
- **Équipe** (si ajoutée)
- **Valeurs**

### Contact (/contact/)
- **Formulaire** de contact
- **Informations** de contact:
  - Email: contact@cga.cd
  - Téléphone: +243 XXX XXX XXX
  - Adresse: Bukavu, RDC

### 🌍 Changement de langue
Cliquer sur le drapeau dans la navbar:
- 🇫🇷 **Français** (par défaut)
- 🇬🇧 **English**

## 📊 DASHBOARD (Interface de gestion)

### Accès au Dashboard
- URL: http://127.0.0.1:8001/dashboard/
- **Authentification requise**
- Permissions selon le rôle

### Vue d'ensemble (/dashboard/)

#### Statistiques principales
- **Projets actifs** - Nombre de projets en cours
- **Clients actifs** - Nombre de clients
- **Revenus du mois** - Total facturé
- **Tâches en retard** - Jalons dépassés

#### Alertes de risque
- Projets en retard
- Budgets dépassés
- Factures impayées

#### Projets récents
- 5 derniers projets
- Statut, progression, budget

#### Notifications
- Activités récentes
- Messages système

### 👥 Gestion Clients (/dashboard/clients/)

#### Liste des clients
- **Vue tableau** avec recherche
- **Colonnes**: Nom, Type, Email, Téléphone, Statut, Actions
- **Filtres**: Par statut (prospect, actif, inactif)

#### Ajouter un client
1. Cliquer "Nouveau Client"
2. Remplir le formulaire:
   - Nom
   - Type (Particulier, Entreprise, ONG, Institution)
   - Email et téléphone
   - Adresse complète
   - Personne de contact
   - Statut initial
   - Notes internes
3. Cliquer "Enregistrer"

#### Modifier un client
1. Cliquer sur l'icône "✏️" dans la liste
2. Modifier les champs
3. Enregistrer

#### Supprimer un client
1. Cliquer sur l'icône "🗑️"
2. Confirmer la suppression
⚠️ **Attention**: Supprime aussi les projets associés!

#### Voir le détail d'un client
- Informations complètes
- Projets en cours
- Historique des factures
- Documents associés

### 📋 Gestion Projets (/dashboard/projects/)

#### Liste des projets
- **Vue tableau** avec toutes les colonnes
- **Badges de statut** colorés:
  - 🟡 Planning
  - 🔵 En cours
  - 🟢 Terminé
  - 🟠 En pause
  - 🔴 Annulé

#### Créer un projet
1. Cliquer "Nouveau Projet"
2. Formulaire:
   - **Nom du projet**
   - **Client** (sélection)
   - **Service** (sélection)
   - **Description** complète
   - **Budget** initial
   - **Dépenses** actuelles
   - **Statut** et **Priorité**
   - **Dates**: Début, échéance, fin
   - **Responsable** du projet
   - **Équipe** (multi-sélection)
   - **Notes** internes
3. Enregistrer

#### Filtres et recherche
- **Par statut**: Planning, En cours, Terminé, etc.
- **Par priorité**: Faible, Moyenne, Élevée, Urgente
- **Par client**: Rechercher par nom de client
- **Par responsable**: Filtrer par chef de projet

#### Jalons (Milestones)
Vue détaillée projet → Onglet "Jalons":
- Ajouter un jalon
- Marquer comme complété
- Modifier date d'échéance
- Suivre la progression

#### Documents projet
- Uploader des fichiers
- Propositions commerciales
- Cahiers des charges
- Livrables
- Rapports

### 💰 Gestion Finance (/dashboard/finance/)

#### Factures (/dashboard/finance/invoices/)

##### Liste des factures
- Numéro de facture
- Client
- Montant HT
- TVA (16%)
- Montant TTC
- Date d'émission
- Date d'échéance
- Statut:
  - 📝 Brouillon
  - 📤 Envoyée
  - ✅ Payée
  - ⚠️ En retard
  - ❌ Annulée

##### Créer une facture
1. "Nouvelle Facture"
2. Formulaire:
   - **Numéro** (auto-généré ou manuel)
   - **Client**
   - **Projet** (optionnel)
   - **Montant** HT
   - **Taux TVA** (défaut 16%)
   - **Dates** émission et échéance
   - **Notes** (conditions de paiement)
3. Enregistrer

##### États de facture
- **Brouillon** → **Envoyée** → **Payée**
- Marquer comme payée
- Générer PDF (à développer)
- Envoyer par email (à développer)

#### Paiements (/dashboard/finance/payments/)

##### Enregistrer un paiement
1. "Nouveau Paiement"
2. Formulaire:
   - **Facture** associée
   - **Montant** reçu
   - **Méthode**:
     - 💵 Espèces
     - 🏦 Virement bancaire
     - 📱 Mobile Money (M-Pesa, Airtel Money)
   - **Date** du paiement
   - **Référence** transaction
   - **Notes**
3. Enregistrer

La facture passe automatiquement à "Payée" si montant = total.

#### Dépenses (/dashboard/finance/expenses/)

##### Catégories de dépenses
- 💼 Salaires
- 🏢 Loyer et charges
- 💻 Matériel informatique
- 📱 Marketing et publicité
- 🚗 Transport et déplacements
- 🍽️ Restauration
- 📚 Formation
- 🔧 Autres

##### Enregistrer une dépense
1. "Nouvelle Dépense"
2. Formulaire:
   - **Catégorie**
   - **Description**
   - **Montant**
   - **Date**
   - **Projet** associé (optionnel)
   - **Reçu** (upload fichier)
3. Enregistrer

#### Rapports Financiers (/dashboard/finance/reports/)

##### Rapport mensuel
- **Revenus** du mois
- **Dépenses** du mois
- **Bénéfice net**
- **Marges** par projet
- **Graphiques** (à développer)

##### Export
- CSV
- Excel (à développer)
- PDF (à développer)

### 🛠️ Gestion Services (/dashboard/services/)

#### Liste des services
- Tous les services CGA
- Catégories, prix, statut

#### Ajouter/Modifier un service
- **Nom** FR et EN
- **Slug** unique (pour URL)
- **Catégorie**
- **Description** FR et EN
- **Icône** Font Awesome
- **Image** (optionnel)
- **Prix** indicatif
- **Ordre** d'affichage
- **Actif** oui/non

#### Caractéristiques
Chaque service peut avoir plusieurs features:
- Exemple: "Responsive design", "SEO", "Backend robuste"
- Bilingue FR/EN

### 🤖 Analyses IA (/dashboard/ai/)

#### Prédictions
- **Délais projet** - Prédire date de fin
- **Risques** - Identifier projets à risque
- **Rentabilité** - Analyser marges

#### Alertes automatiques
- Budget dépassé
- Retard de planning
- Client inactif

### 🔔 Notifications (/dashboard/notifications/)

#### Types de notifications
- 📊 **Projets**: Nouveau, modifié, terminé
- 💰 **Finance**: Facture créée, paiement reçu
- 👥 **Clients**: Nouveau client, contact
- ⚠️ **Alertes**: Retards, budgets dépassés

#### Actions
- Marquer comme lu
- Tout marquer comme lu
- Supprimer

### 👤 Profil Utilisateur (/accounts/profile/)

#### Informations personnelles
- Prénom, nom
- Email, téléphone
- Photo de profil
- Rôle et permissions

#### Modifier le profil
- Changer nom/email
- Upload avatar
- Changer mot de passe

#### Paramètres
- Langue préférée
- Notifications email
- Fuseau horaire

## 🔒 PERMISSIONS PAR RÔLE

### Admin (Administrateur)
✅ **Accès total** à toutes les fonctionnalités
- Gestion utilisateurs
- Configuration système
- Toutes les données
- Django Admin

### Direction
✅ **Accès complet** au dashboard
- Vue d'ensemble complète
- Gestion clients/projets/finance
- Rapports et statistiques
- Configuration services

### Project Manager (Responsable Projet)
✅ **Gestion projets**
- Créer/modifier projets
- Gérer équipes
- Jalons et documents
- Vue clients (lecture)
❌ Finance (lecture seule)

### Finance
✅ **Gestion financière**
- Factures et paiements
- Dépenses
- Rapports financiers
- Vue clients/projets (lecture)
❌ Modification projets

### Marketing
✅ **Gestion services et contenu**
- Modifier services
- Gérer témoignages
- Contenu site web
- Vue projets (lecture)
❌ Finance, Clients

### Employee (Employé)
✅ **Lecture seule**
- Vue d'ensemble dashboard
- Consulter projets assignés
- Consulter clients
❌ Création/modification de données

## 🎨 PERSONNALISATION

### Modifier le thème
Éditer [static/css/main.css](static/css/main.css):

```css
:root {
    --primary-black: #000000;  /* Couleur principale */
    --primary-red: #dc3545;    /* Couleur d'accent */
    --dark-gray: #1a1a1a;      /* Fond cards */
    --medium-gray: #2d2d2d;    /* Hover */
}
```

### Modifier les textes
1. **Français**: Modifier directement dans les templates
2. **Anglais**: Éditer `locale/en/LC_MESSAGES/django.po`
3. Compiler: `python manage.py compilemessages`

### Ajouter un logo
1. Placer image dans `static/images/logo.png`
2. Modifier [templates/components/navbar.html](templates/components/navbar.html)

## 🧪 TESTER L'APPLICATION

### Scénario complet de test

#### 1. Site web public
```
✅ Visiter la page d'accueil (/)
✅ Changer la langue FR ↔ EN
✅ Consulter les services (/services/)
✅ Voir le détail d'un service
✅ Visiter la page IA (/ai/)
✅ Essayer le formulaire de contact (/contact/)
```

#### 2. Authentification
```
✅ Se connecter (/accounts/login/)
✅ Vérifier redirection vers dashboard
✅ Consulter le profil (/accounts/profile/)
```

#### 3. Dashboard - Clients
```
✅ Liste des clients (/dashboard/clients/)
✅ Créer un nouveau client
✅ Modifier un client existant
✅ Voir le détail d'un client
✅ Filtrer par statut
```

#### 4. Dashboard - Projets
```
✅ Liste des projets (/dashboard/projects/)
✅ Créer un nouveau projet
✅ Assigner une équipe
✅ Ajouter un jalon
✅ Changer le statut du projet
✅ Filtrer par statut/priorité
```

#### 5. Dashboard - Finance
```
✅ Créer une facture pour un projet
✅ Enregistrer un paiement
✅ Ajouter une dépense
✅ Consulter les rapports
```

#### 6. Admin Django
```
✅ Accéder à /admin/
✅ Gérer les utilisateurs
✅ Modifier services via admin
✅ Voir les logs d'activité
```

## 🐛 RÉSOLUTION DE PROBLÈMES

### Le serveur ne démarre pas
```bash
# Vérifier que le port 8001 est libre
lsof -i :8001

# Utiliser un autre port
python manage.py runserver 8008
```

### Erreur de migration
```bash
# Réinitialiser la base de données
rm db.sqlite3
python manage.py migrate
python create_superuser.py
python load_sample_data.py
```

### Erreur de permissions
```bash
# Vérifier les permissions du dossier
chmod -R 755 /home/destin-biringanine/Projets/CGA_Backend
```

### Images ne s'affichent pas
```bash
# Collecter les fichiers statiques
python manage.py collectstatic --noinput
```

### Traductions ne fonctionnent pas
```bash
# Recompiler les messages
python manage.py compilemessages
```

## 📞 SUPPORT

### Documentation
- **README.md** - Vue d'ensemble du projet
- **PROJET_TERMINE.md** - Résumé de la transformation
- **Ce guide** - Utilisation détaillée

### Ressources Django
- Documentation officielle: https://docs.djangoproject.com/
- Tutorial Django: https://docs.djangoproject.com/en/5.0/intro/tutorial01/
- Bootstrap 5: https://getbootstrap.com/docs/5.3/

### Contact CGA
- Email: contact@cga.cd
- Téléphone: +243 XXX XXX XXX
- Adresse: Bukavu, RDC

---

**Bon développement avec CGA Backend! 🚀**

*N'hésitez pas à explorer toutes les fonctionnalités et à personnaliser l'application selon vos besoins.*
