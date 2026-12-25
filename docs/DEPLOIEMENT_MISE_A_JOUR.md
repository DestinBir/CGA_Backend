# Mise à jour de la production sans perte de données

> **Mise à jour de décembre 2026.** La version ERP ajoute 27 migrations (dont
> celles listées ci-dessous) et une étape de reprise des données
> (`adopt_legacy`). Suivez [DEPLOYMENT.md](DEPLOYMENT.md), section A.
> Les consignes de ce fichier sur `db.sqlite3` et git restent valables.

Cette version ajoute le module **Startups** et protège l'historique client.
Elle est **rétrocompatible** : aucune table existante n'est modifiée ni vidée.

| Migration | Effet en base |
|---|---|
| `finance.0019_protect_client_history` | Aucun SQL (contrôle fait par Django) |
| `projects.0005_protect_client_history` | Aucun SQL (contrôle fait par Django) |
| `startups.0001_initial` | Crée 7 nouvelles tables `startups_*` |
| `finance.0020_french_status_labels` | Aucun SQL (libellés de statut en français) |
| `projects.0006_french_status_labels` | Aucun SQL (libellés de statut en français) |

Une répétition sur une copie de `db.sqlite3` a confirmé que toutes les tables
métier gardent exactement le même nombre de lignes.

## ⚠️ Risque principal : `db.sqlite3` est suivi par git

Si le fichier `db.sqlite3` local est commité puis récupéré par `git pull` sur le
serveur, **il écrase la base de production**. Ne commitez jamais `db.sqlite3`.

## Procédure (serveur)

```bash
cd ~/CGA_Backend                       # dossier de l'application
source <chemin_venv>/bin/activate

# 1. Sauvegarde (base + fichiers envoyés)
mkdir -p ~/backups
STAMP=$(date +%Y%m%d-%H%M)
sqlite3 db.sqlite3 ".backup '$HOME/backups/db-$STAMP.sqlite3'"   # ou: cp db.sqlite3 ~/backups/db-$STAMP.sqlite3
tar czf ~/backups/media-$STAMP.tgz media/

# 2. Mettre la base de production à l'abri du git pull
cp db.sqlite3 /tmp/db-prod.sqlite3
git pull
cp /tmp/db-prod.sqlite3 db.sqlite3      # restaure TOUJOURS la base de prod

# 3. Dépendances, migrations, fichiers statiques
pip install -r requirements.txt
python manage.py migrate --plan         # doit lister uniquement les 5 migrations ci-dessus
python manage.py migrate
python manage.py collectstatic --noinput  # obligatoire : nouveaux CSS/JS de l'interface

# 4. Redémarrage (Passenger / cPanel)
touch tmp/restart.txt
```

## Vérifications après déploiement

1. Connexion au dashboard, puis ouvrir Clients, Factures et Projets : les données sont là.
2. Menu « Startups » visible pour admin / direction / responsable projet.
3. Tenter de supprimer un client qui a des factures : la suppression est refusée avec un message.

## Retour arrière

```bash
cp ~/backups/db-$STAMP.sqlite3 db.sqlite3
git checkout <commit_précédent>
touch tmp/restart.txt
```

## Recommandé ensuite : ne plus suivre la base dans git

Après une sauvegarde, sur le poste de développement :
`git rm --cached db.sqlite3` et ajouter `*.sqlite3` à `.gitignore`.
**Attention** : le `git pull` de ce commit supprimera `db.sqlite3` sur le serveur.
Il faut donc appliquer l'étape 2 (copie puis restauration) à ce moment-là.
