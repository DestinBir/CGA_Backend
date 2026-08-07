Je structurerais les fonctionnalités comme un véritable ERP modulaire, avec une séparation nette entre **Website Public** et **ERP Administration**. Voici une spécification plus propre que ton agent IA pourra utiliser comme référence.

# PrintERP — Functional Specification v1.0

## Vision

Développer une plateforme composée de deux espaces indépendants mais partageant la même base de données.

```
PrintERP

├── Website Public
└── ERP Administration
```

---

# 1. Website Public

Objectif : présenter l'entreprise et convertir les visiteurs en clients.

## Modules

### Accueil

* Hero
* Présentation
* Services
* Pourquoi nous choisir
* Témoignages
* Contact rapide

### Services

Présentation des prestations :

* Impression numérique
* Impression offset
* Grand format
* Banderoles
* Cartes de visite
* Flyers
* Dépliants
* Brochures
* Roll-up
* T-shirts
* Personnalisation

### Portfolio

* Réalisations
* Galerie

### Demande de devis

Le client peut :

* remplir un formulaire
* ajouter plusieurs fichiers
* décrire son besoin

Cette demande crée automatiquement un devis dans l'ERP.

### Contact

* Formulaire
* Coordonnées
* Carte

---

# 2. ERP Administration

---

# Module Authentication

## Fonctionnalités

* Connexion
* Déconnexion
* Réinitialisation mot de passe
* Profil utilisateur

---

# Module Role Management

## Objectif

Gestion complète des rôles.

### Rôles

* Super Admin
* Manager
* Commercial
* Production
* Comptable
* Magasinier
* Livreur

### Permissions

Par module :

* View
* Create
* Update
* Delete
* Export
* Approve

RBAC complet.

---

# Module Dashboard

## KPI

* Nombre de commandes
* Chiffre d'affaires
* Devis en attente
* Proformas en attente
* Factures impayées
* Paiements du jour
* Livraisons du jour
* Stock critique

Graphiques :

* ventes mensuelles
* commandes
* revenus
* produits populaires

---

# Module Clients

## Gestion

Créer

Modifier

Supprimer

Rechercher

Historique

### Informations

* Nom
* Société
* Adresse
* Téléphone
* Email
* Numéro fiscal (optionnel)
* Historique des commandes

---

# Module Devis

## Gestion

Créer

Modifier

Valider

Envoyer

Refuser

Dupliquer

Télécharger PDF

Convertir en Proforma

---

# Module Proformas

Une proforma est générée à partir d'un devis accepté.

Fonctionnalités :

* création
* validation
* PDF
* impression
* conversion en facture

Statuts :

```
Draft

Sent

Accepted

Expired

Cancelled
```

---

# Module Commandes

Une commande peut provenir :

* d'un devis accepté
* d'une proforma validée

Informations

* Client
* Produits
* Quantité
* Prix
* Date
* Priorité
* Responsable
* Fichiers joints

Workflow

```
Brouillon

↓

En attente

↓

Validée

↓

En production

↓

Contrôle qualité

↓

Prête

↓

Livrée

↓

Terminée
```

---

# Module Production

Suivi complet de fabrication.

Étapes

* Préparation
* Impression
* Découpe
* Laminage
* Reliure
* Finition
* Contrôle qualité

Pour chaque étape :

* opérateur
* date début
* date fin
* observations

---

# Module Stocks

Gestion de :

## Matières premières

* Papier
* Encre
* Colle
* Spirales
* Vinyle
* Bâches

## Produits finis

Entrées

Sorties

Inventaire

Alertes

Historique

Stock minimum

---

# Module Facturation

Créer

Modifier

PDF

Impression

Annulation

Conversion automatique depuis :

* commande
* proforma

Statuts

```
Draft

Sent

Paid

Cancelled
```

---

# Module Paiements

Modes

* Cash
* Mobile Money
* Banque

Gestion

Paiement total

Paiement partiel

Solde restant

Reçu PDF

Historique

---

# Module Livraisons

Créer

Planifier

Modifier

Suivre

Confirmation

Informations

* Client
* Adresse
* Livreur
* Date
* Heure
* Signature
* Statut

---

# Module Rapports

Exports

* PDF
* Excel
* CSV

Rapports

Clients

Commandes

Factures

Paiements

Stocks

Production

Livraisons

---

# Module Paramètres

Entreprise

Logo

TVA

Numérotation

Monnaie

Taxes

Informations légales

---

# Workflow Métier

```text
Client
        │
        ▼
Demande de devis
        │
        ▼
Création du devis
        │
        ▼
Validation du devis
        │
        ▼
Création de la proforma
        │
        ▼
Paiement (partiel ou total)
        │
        ▼
Création de la commande
        │
        ▼
Production
        │
        ▼
Contrôle qualité
        │
        ▼
Facture finale
        │
        ▼
Livraison
        │
        ▼
Commande terminée
```

# Structure des applications Django

```text
apps/

authentication/
website/
dashboard/

customers/

quotations/
proformas/

orders/

production/

inventory/

invoices/

payments/

deliveries/

reports/

settings/
```

# Architecture cible

* **Framework** : Django (Templates)
* **Base de données** : SQLite (développement) avec compatibilité PostgreSQL (production)
* **Tâches asynchrones** : Celery + Redis
* **Architecture métier** : Services (`services.py`), Sélecteurs (`selectors.py`), Tâches (`tasks.py`), Permissions par rôle (RBAC), Journal d'audit
* **Interface** : Bootstrap 5 ou Tailwind CSS, HTMX pour les interactions dynamiques sans SPA

Cette organisation reste volontairement modulaire afin de faciliter l'ajout futur de fonctionnalités comme un CRM, la comptabilité avancée, un portail client, une API REST ou un système de suivi des machines d'impression, sans devoir refondre l'architecture existante.
