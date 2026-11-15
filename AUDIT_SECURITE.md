# Sécurité : état et suivi

Date : 15 novembre 2026

## Périmètre et limites de l'audit

Une revue de sécurité automatisée a été demandée sur le dépôt et sur les
modifications présentes. Elle n'a fourni **aucune vulnérabilité confirmée**, ni
preuves permettant d'établir la couverture du dépôt. Ce résultat ne prouve pas
l'absence de failles : l'audit complet, les tests d'intrusion, les dépendances,
la configuration réelle de production et l'infrastructure restent à examiner
par un spécialiste disposant des accès nécessaires. Aucune affirmation de
conformité ou d'absence de vulnérabilité ne doit être déduite de ce document.

## Mesures ajoutées

- Une page `dashboard:security_monitoring`, réservée au rôle `admin`, présente
  les connexions réussies et échouées, les tentatives bloquées et les réponses
  HTTP 403 observées par l'application.
- Les événements ne contiennent ni mot de passe, ni identifiant soumis, ni
  corps de requête, ni URL ou chaîne de paramètres. Ils contiennent l'adresse
  IP, la date, le type et, le cas échéant, l'utilisateur authentifié.
- Après cinq échecs de connexion provenant d'une même IP en quinze minutes,
  les nouvelles requêtes POST de connexion depuis cette adresse sont refusées
  pendant quinze minutes par une réponse HTTP 429 avec `Retry-After`.
  Une connexion réussie avant le seuil remet le compteur à zéro.
- Les échecs sont comptés sur les événements d'authentification Django avec
  une requête associée ; le refus est appliqué aux vues nommées
  `accounts:login` et `admin:login`. Les connexions déjà établies, les autres
  mécanismes d'authentification et les formulaires de réinitialisation ne sont
  **pas** bloqués par ce dispositif.
- L'adresse utilisée est uniquement `REMOTE_ADDR` : les en-têtes
  `X-Forwarded-For` ne sont pas pris en compte. Cela correspond au déploiement
  direct déclaré. En cas d'ajout d'un proxy, ne pas activer ce mécanisme sans
  configurer une chaîne de confiance pour l'IP client ; sinon les utilisateurs
  partageant l'IP du proxy risquent d'être bloqués ensemble.
- Les états de blocage sont stockés en base et donc partagés entre les
  processus utilisant la même base. Le verrouillage concurrent utilise les
  transactions et `select_for_update` ; SQLite n'offre pas les mêmes garanties
  de verrouillage de lignes que PostgreSQL. Des requêtes déjà en cours avant
  le franchissement du seuil peuvent encore être traitées.

## Configuration et mise en service

Appliquer la migration avant de déployer le middleware :

```shell
python manage.py migrate dashboard
```

Les paramètres d'environnement suivants acceptent des entiers strictement
positifs :

| Variable | Valeur par défaut | Rôle |
| --- | ---: | --- |
| `SECURITY_LOGIN_FAILURE_LIMIT` | 5 | Nombre d'échecs déclenchant le blocage |
| `SECURITY_LOGIN_WINDOW_SECONDS` | 900 | Durée de la fenêtre d'échecs |
| `SECURITY_LOGIN_BLOCK_SECONDS` | 900 | Durée du blocage après le seuil |

Prévoir une procédure d'accès administrateur de secours depuis une autre IP et
un contrôle des faux positifs, notamment pour les réseaux partagés. Le blocage
expire automatiquement ; il ne s'agit pas d'un pare-feu réseau ni d'un système
de détection généralisé.

## Exploitation et actions restantes

1. Réaliser un audit indépendant de l'ensemble du dépôt et un test d'intrusion
   autorisé, puis corriger et retester chaque constat confirmé.
2. Vérifier la configuration effective avec `python manage.py check --deploy`,
   notamment la clé secrète, `DEBUG`, HTTPS, les cookies et les hôtes autorisés.
3. Ajouter une protection adaptée aux autres points d'entrée sensibles,
   notamment la réinitialisation du mot de passe, après analyse de leurs
   scénarios d'attaque et de leurs règles métier.
4. Définir une durée de conservation des événements et des états IP, les purger
   régulièrement, surveiller leur volumétrie et limiter l'accès aux sauvegardes.
   Aucune purge automatique n'est incluse. Les adresses IP sont des données
   personnelles : documenter la base légale et les droits applicables.
5. Centraliser les journaux côté infrastructure, prévoir des alertes et tester
   la réponse aux incidents. Cette page ne lit pas les journaux du serveur web,
   du système d'exploitation ou d'autres services.
6. Vérifier les garanties de concurrence et la résistance aux attaques
   distribuées dans l'environnement de production ; envisager un contrôle au
   niveau du proxy ou d'un service de protection dédié.

## Vérification

Exécuter `python manage.py test dashboard.test_security` et
`python manage.py check`. Les tests couvrent notamment le seuil, l'expiration,
le retour HTTP 429, les en-têtes d'IP non fiables et le contrôle d'accès à la
page. Ils ne constituent pas un audit complet ni un test de charge.
