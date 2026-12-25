# Rapport d’audit — Utilisateurs, emplois, stages et stagiaires (CGA Backend)

**Rôle :** testeur logiciel spécialisé RH / recrutement / gestion des stages  
**Périmètre analysé :** `accounts/`, `internships/`, `website/` (offres et candidatures), `dashboard/` (utilisateurs, stages, menu), `templates/dashboard_base.html`, `templates/dashboard/users/`, `templates/dashboard/careers/`, `core/notifications/`, `core/tasks.py`, `main/urls.py`, `main/settings.py`.  
**Référentiel visé :** séparation des rôles, principe du moindre privilège, traçabilité des candidatures, cohérence des données RH, conformité consentement.

---

## 1. Synthèse exécutive

Le socle métier existe (utilisateurs, offres, candidatures, stagiaires, certificats), mais **plusieurs parcours essentiels sont inutilisables ou incohérents** :

- le **dashboard est actuellement cassé pour tous les utilisateurs** : le template de base référence une route `dashboard:inbox` inexistante (`NoReverseMatch`) ;
- le **menu latéral référence 6 autres routes inexistantes** (`job_listings`, `job_applications`, `traffic`, `external_list`, `balance_sheet`, `award_list`) ;
- la **chaîne d’emails/notifications est morte** : les fonctions importées (`send_email_async`, `send_application_decision`, etc.) n’existent pas dans `core/notifications/email.py` ;
- un utilisateur **« direction » peut créer ou promouvoir un compte « admin »** (élévation de privilèges) ;
- le contrôle `must_change_password` **n’est jamais appliqué** (middleware non enregistré) ;
- les **candidatures stage sont enregistrées sans nom complet** (`full_name` vide), et l’acceptation d’une candidature **ne crée ni stagiaire ni compte utilisateur** ;
- il existe **deux modèles de stages parallèles** (`Internship` et `JobListing.job_type='stage'`) avec deux parcours publics, dont l’un est **masqué par l’ordre des URLs**.

**Niveau de risque global : ÉLEVÉ.** Le module ne peut pas être considéré comme fiable en production tant que les routes, les permissions et les parcours de candidature/onboarding ne sont pas corrigés.

| Criticité | Nombre de constats |
|---|---|
| Critique | 6 |
| Majeur | 13 |
| Moyen | 17 |
| Mineur / qualité | 6 |

---

## 2. Constats CRITIQUES

### C1. Le dashboard renvoie une erreur 500 pour tous les utilisateurs
- `templates/dashboard_base.html:309` contient un lien **inconditionnel** `{% url 'dashboard:inbox' %}` dans l’en-tête, répété dans la sidebar (`:281`).
- Or `dashboard/urls.py` ne définit **aucune route `inbox`** (fichier de 137 lignes, uniquement clients, projets, finance, services, contenus, utilisateurs, feedbacks).
- `internships/views.py:261` utilise aussi `reverse('dashboard:conversation_detail')`, route absente.

**Impact :** toute page du dashboard lève `NoReverseMatch` au rendu. Aucun rôle ne peut utiliser l’espace interne, y compris les admins. La messagerie stagiaire/mentor est également inaccessible.

**Recommandation :** créer les vues/URLs `inbox` et `conversation_detail`, ou retirer les liens du template tant que la messagerie n’est pas implémentée. Ajouter un test de rendu de `dashboard_base.html` pour chaque rôle.

### C2. Le menu latéral référence des routes qui n’existent pas
Routes absentes de `dashboard/urls.py` mais appelées dans `templates/dashboard_base.html` :
- `dashboard:external_list` (`:214`), `dashboard:balance_sheet` (`:215`), `dashboard:award_list` (`:216`) — bloc finance ;
- `dashboard:job_applications` (`:225`), `dashboard:job_listings` (`:226`) — bloc carrières ;
- `dashboard:traffic` (`:248`) — bloc contenu.

**Impact :** même après correction de `inbox`, les rôles `admin`, `direction`, `project_manager`, `finance` et `marketing` obtiennent une 500 sur toutes les pages du dashboard. Les écrans finance/emploi annoncés dans le menu sont inexistants.

**Recommandation :** implémenter les vues manquantes ou commenter les entrées de menu ; vérifier par un test que chaque rôle autorisé peut rendre le dashboard.

### C3. La gestion des utilisateurs est cassée pour l’admin
- `templates/dashboard/users/list.html:24` appelle `{% url 'dashboard:user_bulk_delete' %}`.
- `:35` et `:38` appellent `{% url 'dashboard:user_bulk_status' %}`.
- Ces deux routes n’existent pas dans `dashboard/urls.py` ; aucune vue de suppression/activation en masse n’existe dans `dashboard/views.py` (seules les vues CRUD `:1982-2090`).

**Impact :** `can_delete_users` vaut vrai uniquement pour le rôle `admin` (`dashboard/views.py:2020`), donc **l’administrateur ne peut pas ouvrir `/dashboard/users/`** : la page casse au rendu. Les actions groupées visibles dans l’interface n’existent pas côté serveur.

**Recommandation :** ajouter `UserBulkDeleteView` et `UserBulkStatusView` avec contrôle `AdminOnlyMixin`, ou retirer le bloc d’actions groupées du template.

### C4. Élévation de privilèges : un « direction » peut devenir « admin »
- `UserManagementMixin.allowed_roles = ('admin', 'direction')` (`dashboard/views.py:169-171`).
- `UserCreateForm` et `UserUpdateForm` exposent `role`, `is_staff`, `is_active` (`dashboard/forms.py:364-415`).
- `UserCreateView` et `UserUpdateView` utilisent ces formulaires sans restriction supplémentaire (`dashboard/views.py:2039-2072`).
- `can_manage_users` autorise déjà `admin` et `direction` (`accounts/models.py:100-101`).

**Impact :** un utilisateur `direction` peut créer un compte `admin`, ou modifier son propre rôle/`is_staff` pour s’octroyer les pleins pouvoirs. Il peut aussi désactiver ou rétrograder un autre administrateur.

**Recommandation :** réserver l’attribution du rôle `admin` et de `is_staff`/`is_superuser` au rôle `admin` ; interdire l’auto-modification du rôle ; ajouter un contrôle « dernier administrateur actif ».

### C5. Chaîne d’emails et de notifications cassée
Les fonctions suivantes sont importées mais **absentes** de `core/notifications/email.py` (qui ne contient que les fonctions listées de `:20` à `:573`) :
- `send_email_async` — utilisé par `internships/views.py:146`, `internships/models.py:284`, `accounts/views.py:84`, `website/views.py:56` ;
- `send_application_decision` — `website/signals.py:42` ;
- `notify_applicants_on_job_closed` — `website/signals.py:80` ;
- `send_job_application_confirmation` — `website/views.py:911` ;
- `_send_email_sync`, `_send_newsletter_sync`, `_send_job_closed_notifications`, `_send_decision_email` — `core/tasks.py:10,36,43`.

**Impact :**
- les emails de confirmation de candidature, de réinitialisation de mot de passe, de certificat et de feedback **ne partent jamais** (les `except Exception` avalent l’`ImportError`) ;
- le passage d’une candidature à `accepted`/`rejected` lève une exception **après l’écriture en base** (`website/signals.py:41-47`) → 500 côté admin/dashboard ;
- la fermeture d’une offre (`JobListing`) et la candidature inline (`JobListingDetailView.post`) lèvent une 500 ;
- les tâches Celery (`core/tasks.py`) échouent à l’exécution.

**Recommandation :** implémenter ces fonctions dans `core/notifications/email.py` (ou rediriger vers `send_email_with_template`), et remplacer les imports non protégés par des appels sûrs. Ajouter un test qui vérifie l’existence de chaque symbole importé.

### C6. `must_change_password` n’est jamais appliqué
- Le middleware `MustChangePasswordMiddleware` existe (`accounts/middleware.py:5-31`) mais **n’est pas enregistré** dans `MIDDLEWARE` (`main/settings.py:116-127`).
- Le champ est défini (`accounts/models.py:25`) et remis à `False` après changement (`accounts/views.py:25-30,111-112`), mais aucun contrôle ne force le changement.
- `UserCreateForm` ne positionne pas `must_change_password=True` (`dashboard/forms.py:364-386`) : un admin crée un compte avec un mot de passe choisi, qui reste valide indéfiniment.

**Impact :** les comptes créés par l’administration conservent un mot de passe partagé/connu, sans obligation de rotation. Le champ `must_change_password` est du code mort.

**Recommandation :** enregistrer le middleware, exempter correctement `accounts:password_change`, `accounts:logout`, `admin:*` **et** les vues de réinitialisation ; forcer `must_change_password=True` à la création et lors d’une réinitialisation admin.

---

## 3. Constats MAJEURS

### M1. Deux modèles de stages parallèles et une route publique morte
- `Internship` (`internships/models.py:93-164`) et `JobListing` avec `job_type='stage'` (`website/models.py:960-970`) représentent tous deux des offres de stage.
- `internships/urls.py:8` définit `careers/internships/` et `website/urls.py:21` définit **le même chemin** pour `InternshipListingsView` (`website/views.py:927-937`).
- `main/urls.py:30-34` inclut `internships.urls` **avant** `website.urls` : la vue `website:internship_listings` est donc **inaccessible**.

**Impact :** deux sources de vérité pour les stages, deux parcours de candidature, une vue publique morte, et des offres qui n’apparaissent pas là où l’équipe les a publiées.

**Recommandation :** choisir un seul modèle (recommandé : `Internship`), supprimer `JobListing.job_type='stage'` ou le déprécier, et fusionner les URLs.

### M2. Aucun lien entre `JobApplication` et `JobListing`
- `JobApplication` possède `internship` (`website/models.py:388`) mais **aucune FK vers `JobListing`**.
- `JobListing.application_count` est un simple entier (`website/models.py:1022`).
- Le compteur est incrémenté uniquement dans la candidature inline (`website/views.py:900`) et jamais décrémenté ; la candidature via `JobApplicationView` (`website/views.py:580-605`) ne l’incrémente pas.
- L’affichage du détail compte les candidatures par `desired_position__icontains` (`website/views.py:858-862`), ce qui est fragile.

**Impact :** impossibilité de savoir à quelle offre une candidature correspond, compteurs faux, historique incomplet.

**Recommandation :** ajouter `job_listing = FK(JobListing, null=True, blank=True, related_name='applications')`, migrer les données via `desired_position`, et recalculer `application_count` à partir des candidatures.

### M3. Les candidatures stage sont enregistrées sans nom complet
- `InternshipApplicationForm.Meta.fields` (`internships/forms.py:32-41`) contient `first_name`/`last_name` mais **pas `full_name`**.
- `JobApplication.full_name` est obligatoire (`website/models.py:392`, `blank` non défini) et utilisé par `__str__` (`:442-445`), les emails et les templates.
- `InternshipApplyView.form_valid` (`internships/views.py:123-132`) ne recompose pas `full_name`.
- `ModelForm.save()` ne déclenche pas `full_clean()` : la valeur vide est enregistrée silencieusement.

**Impact :** `full_name=""` en base, emails « Bonjour , », affichages vides dans le dashboard et les certificats.

**Recommandation :** soit ajouter `full_name` au formulaire, soit le calculer dans `form_valid` (`f"{first_name} {last_name}".strip()`), et ajouter un test d’intégrité.

### M4. L’acceptation d’une candidature ne crée ni stagiaire ni compte utilisateur
- `DashboardApplicationDetailView.post` ne fait que changer `status` (`internships/views.py:486-496`).
- `DashboardInternCreateView`/`UpdateView` utilisent une liste `fields` qui **exclut `user`, `application`, `photo`, `banner`, `gallery`** (`internships/views.py:606-643`).
- `Intern.user` est une FK nullable (`internships/models.py:197`) ; aucun flux automatique ne la renseigne.
- Le lien est fait manuellement par la commande `link_intern_internship` (`internships/management/commands/link_intern_internship.py:73-83`), qui ne crée pas de compte et ne fixe pas `role='internship'`.

**Impact :** un candidat accepté n’a aucun accès au portail ; le stagiaire créé dans le dashboard ne peut pas se connecter ; l’onboarding dépend d’une commande shell.

**Recommandation :** ajouter une action « Accepter et créer le stagiaire » qui crée/met à jour `Intern`, crée un `User` avec `role='internship'` et `must_change_password=True`, envoie les identifiants, et lie `application`.

### M5. L’auto-complétion contourne les signaux et les certificats
- `auto_complete_interns` utilise `queryset.update(...)` (`internships/views.py:31-37`).
- `ApplicantDashboardView` (`:190-196`) et `DashboardInternDetailView` (`:559-565`) font aussi des `.update()`.
- Ces écritures **ne déclenchent pas `post_save`**, donc pas `generate_certificate_for_completed_intern` (`internships/signals.py:26-41`).
- À l’inverse, `Intern.save()` auto-complète et déclenche les signaux (`internships/models.py:250-259`).

**Impact :** selon le chemin emprunté (liste, détail, portail, admin), un stagiaire terminé peut avoir un certificat ou non. Les notifications « certificat à générer » sont aléatoires.

**Recommandation :** centraliser la complétion dans une méthode de service qui sauvegarde chaque instance (`save()`) ou émet explicitement les signaux, et utiliser cette méthode partout.

### M6. Certificats téléchargeables publiquement et statut d’envoi mensonger
- `CertificateDownloadView` et `CertificatePreviewView` sont accessibles **sans authentification** par simple `pk` (`internships/views.py:343-364`, `internships/urls.py:15-16`).
- `Certificate.emailed_at` (`internships/models.py:412`) n’est jamais renseigné.
- `DashboardInternSendCertificateView` affiche « généré et envoyé » mais ne fait qu’une notification interne (`internships/views.py:656-680`).

**Impact :** fuite de données personnelles (nom, université, stage) par énumération de `pk` ; l’équipe croit avoir envoyé un certificat qui n’a jamais été émis.

**Recommandation :** protéger le téléchargement (staff, mentor du stagiaire, ou stagiaire propriétaire) et/ou utiliser l’UUID ; envoyer réellement l’email et renseigner `emailed_at`.

### M7. Les offres expirées restent visibles publiquement
- `InternshipListView` filtre uniquement `status='published'` (`internships/views.py:46-69`) ; `InternshipDetailView` aussi (`:86-87`).
- `JobListingsView` filtre uniquement `status='published'` (`website/views.py:788-817`).
- Les propriétés `is_open` existent (`internships/models.py:151-153`, `website/models.py:1061-1067`) mais ne sont pas utilisées dans les listes.

**Impact :** les candidats voient des offres dont la date limite est dépassée ; le détail stage refuse ensuite la candidature (`internships/views.py:107-109`), ce qui est incohérent.

**Recommandation :** filtrer sur `deadline >= timezone.localdate()` (ou `is_open`) dans les listes et les détails.

### M8. Consentement et newsletter incohérents
- `JobApplicationForm.Meta.fields` (`website/forms.py:133-139`) **n’inclut pas `consent`**, alors que le champ existe (`website/models.py:422`) et que le formulaire stage l’impose (`internships/forms.py:62-66`).
- La candidature inline inscrit automatiquement le candidat à la newsletter (`website/views.py:902-908`) sans consentement explicite.

**Impact :** candidatures emploi sans preuve de consentement, inscriptions newsletter non consenties (risque RGPD).

**Recommandation :** ajouter `consent` au formulaire emploi et conditionner l’inscription newsletter à une case dédiée.

### M9. Validations de fichiers incohérentes
- `JobApplication.photo` et `JobApplication.cv` n’ont **aucun validateur** (`website/models.py:391,419`) : taille et type libres.
- `InternshipApplicationForm` n’a pas de `clean_cv` : la limite 5 Mo de `JobApplicationForm.clean_cv` (`website/forms.py:215-238`) ne s’applique pas au parcours stage.
- Les autres pièces (`cover_letter_file`, `transcript`, `additional_files`) sont limitées à 8 Mo (`website/models.py:418-421`).

**Impact :** uploads volumineux ou types inattendus, saturation du stockage, surface d’attaque accrue.

**Recommandation :** déplacer les validateurs sur les champs du modèle (`cv`, `photo`) et réutiliser le même contrôle dans les deux formulaires.

### M10. Email non unique et promesse de connexion par email non tenue
- `User` hérite d’`AbstractUser` : `email` n’est **pas unique** (`accounts/models.py:10-27`).
- Le placeholder du login annonce « Nom d’utilisateur ou Email » (`accounts/forms.py:6-18`), mais aucun backend d’authentification par email n’est configuré (aucun `AUTHENTICATION_BACKENDS` dans `main/settings.py`).
- `ForgotPasswordView` fait `User.objects.get(email=email)` (`accounts/views.py:68`) : si deux comptes partagent un email, `MultipleObjectsReturned` → 500.

**Impact :** connexion par email impossible malgré l’UI, doublons de comptes, erreur 500 sur « mot de passe oublié ».

**Recommandation :** rendre `email` unique (ou `filter(...).first()` avec message générique), et ajouter un backend `EmailBackend` ou corriger le libellé.

### M11. Signal de statut de candidature stage non robuste
- `notify_application_status` utilise `instance.internship.title` sans vérifier `internship_id` (`internships/signals.py:12-23`).
- Or `JobApplicationView` peut créer une candidature `application_type='internship'` **sans `internship`** (`website/views.py:580-605`), et la candidature inline d’une offre `stage` fait de même (`website/views.py:866-899`).

**Impact :** `AttributeError` dès qu’une telle candidature passe à `accepted`, `rejected` ou `interview`.

**Recommandation :** utiliser un libellé de repli (`instance.internship.title if instance.internship_id else instance.desired_position`) et interdire les candidatures stage sans `internship`.

### M12. Réinitialisation de mot de passe incohérente et contournable
- `ResetPasswordView.dispatch` récupère le code depuis l’URL sans vérifier `is_valid` (`accounts/views.py:103-105`).
- Le formulaire possède **son propre champ `code`** (`accounts/forms.py:48-94`) dont la valeur est validée par `clean_code`, mais `form_valid` **ignore ce champ** et utilise `self.reset_code` issu de l’URL (`accounts/views.py:107-117`).
- Le template préremplit le champ avec le code de l’URL (`templates/accounts/reset_password.html:32-33`).
- Aucun throttling, plusieurs codes peuvent rester valides simultanément, et les codes font 6 caractères hexadécimaux (24 bits) (`accounts/models.py:140-163`).

**Impact :** un POST forgé avec un code URL expiré + un autre code valide peut réinitialiser le compte ciblé ; les codes sont devinables/bruteforçables ; l’UX demande de ressaisir un code déjà présent dans l’URL.

**Recommandation :** valider `self.reset_code.is_valid` dans `dispatch`, supprimer le champ `code` du formulaire (ou le lier strictement au code URL), invalider les anciens codes à chaque demande, ajouter un rate limit et allonger l’entropie.

### M13. Aucun workflow interne pour les emplois
- `JobListing` et les candidatures emploi ne sont gérables que via l’admin Django (`website/admin.py:95-133`).
- Aucune vue dashboard `job_listings`/`job_applications` n’existe (`dashboard/urls.py`), alors que des templates complets existent (`templates/dashboard/careers/*.html`) et que le menu les référence (`templates/dashboard_base.html:225-226`).
- Aucun parcours « candidature acceptée → employé » n’est prévu.

**Impact :** l’équipe RH ne peut pas traiter les candidatures emploi depuis l’espace interne ; les écrans de gestion sont du code mort.

**Recommandation :** implémenter les vues/URLs manquantes (liste, détail, édition, questions, suppression) et un statut de conversion vers `User`.

---

## 4. Constats MOYENS

| # | Constat | Référence | Impact |
|---|---|---|---|
| M-1 | `Intern.save()` utilise `date.today()` alors que `Internship.is_open` utilise `timezone.localdate()` | `internships/models.py:251`, `:153` | Décalage d’un jour selon le fuseau ; complétion prématurée/tardive |
| M-2 | Génération du numéro de certificat non atomique : `select_for_update` puis `return` sans insertion ; le `save()` final n’est pas dans la boucle de retry | `internships/models.py:432-464` | Collision possible en cas de créations concurrentes |
| M-3 | `JobListing.published_at` n’est jamais remis à `None` quand l’offre repasse en brouillon/archivée | `website/models.py:1042-1055`, `:1031` | Tri et affichage « publié le » trompeurs |
| M-4 | `salary_min`/`salary_max` sans contrôle `min <= max` ni positivité | `website/models.py:1004-1006` | Offres incohérentes |
| M-5 | `CertificateVerificationForm` est un `ModelForm` mais la vue crée l’objet manuellement et n’appelle jamais `form.save()` | `internships/forms.py:98-108`, `internships/views.py:312-329` | Formulaire partiellement inutile, duplication de logique |
| M-6 | Deux signaux `post_save` sur `JobApplication` (website et internships) | `website/signals.py:26-47`, `internships/signals.py:12-23` | Notifications potentiellement doublées, logique éclatée |
| M-7 | `JobApplication.assigned_to` n’est pas exploité dans le dashboard (seulement dans l’admin) | `website/models.py:427`, `internships/views.py:462-496` | Assignation des candidatures impossible côté métier |
| M-8 | `Intern.full_name` n’est pas synchronisé avec `User.get_full_name()` | `internships/models.py:201`, `accounts/models.py:10-51` | Risque de divergence nom affiché / nom de compte |
| M-9 | Suppression d’utilisateur « dure », sans protection du dernier admin ni archivage | `dashboard/views.py:2075-2090` | Perte de données, possibilité de se verrouiller dehors |
| M-10 | `UserCreateForm` et `UserUpdateForm` n’exposent pas les mêmes champs (`is_core_team`, `position`, etc.) | `dashboard/forms.py:364-415` | Comptes créés incomplets, obligation de repasser par l’édition |
| M-11 | `accounts.ProfileView` et `ProfileEditView` sont mortes : les URLs redirigent vers le dashboard | `accounts/urls.py:9-10`, `accounts/views.py:37-57` | Code mort, confusion sur le profil de référence |
| M-12 | `JobApplicationView` expose publiquement `applications_count` | `website/views.py:592-596` | Fuite d’information métier mineure |
| M-13 | `ForgotPasswordView` code en dur `noreply@codegrowthalive.com` et avale toutes les erreurs d’envoi | `accounts/views.py:83-87` | L’utilisateur est informé d’un envoi qui a échoué |
| M-14 | Listes de rôles dupliquées (`STAFF_ROLES`, `can_manage_*`, mixins) | `internships/views.py:27`, `main/context_processors.py:49`, `dashboard/views.py:144-171`, `accounts/models.py:75-113` | Risque de divergence des permissions |
| M-15 | `InternshipPortalMixin.handle_no_permission` remplace la redirection login par un message « réservé aux stagiaires » | `internships/views.py:164-174` | Un visiteur non connecté est redirigé vers le dashboard puis le login, au lieu du login direct |
| M-16 | Les exemptions de `MustChangePasswordMiddleware` n’incluent pas `accounts:forgot_password` ni `accounts:reset_password` | `accounts/middleware.py:12-17` | Si le middleware est activé, le parcours de réinitialisation casse |
| M-17 | Aucun test sur la gestion des utilisateurs ni sur le parcours emploi | `internships/tests.py` (4 tests), pas de `accounts/tests.py` | Régressions non détectées sur les points ci-dessus |

---

## 5. Constats MINEURS / QUALITÉ

- Templates `templates/dashboard/careers/*.html` complets mais **aucune vue/URL** associée : code mort volumineux.
- Imports inutiles ou dupliqués : `send_mail` dans `website/signals.py:6`, `import logging` deux fois dans `website/views.py:11,20`.
- Libellé anglais `apprenticeship` dans un choix par ailleurs francophone (`website/models.py:969`).
- Propriétés `position_fr/en`, `bio_fr/en`, `portfolio_bio_fr/en` dupliquées à l’identique (`accounts/models.py:115-137`).
- `validate_document_size` est défini deux fois (`website/models.py:12`, `internships/models.py`).
- `JobApplication.__str__` et le compteur d’offres reposent sur des chaînes (`desired_position`) plutôt que sur des relations (`website/models.py:442-445`, `website/views.py:858-862`).

---

## 6. Plan d’action recommandé (par priorité)

1. **Rétablir le dashboard** : créer `dashboard:inbox` (ou retirer les liens `:281`/`:309`), puis les routes du menu (`job_listings`, `job_applications`, `traffic`, `external_list`, `balance_sheet`, `award_list`) et les actions groupées utilisateurs. Ajouter un test de rendu par rôle.
2. **Corriger la chaîne d’emails** : implémenter `send_email_async` et les fonctions de décision/fermeture dans `core/notifications/email.py` ; sécuriser les imports ; tester chaque signal.
3. **Verrouiller les permissions** : réserver `admin`/`is_staff`/`is_superuser` au rôle `admin` ; interdire l’auto-promotion ; protéger le dernier admin.
4. **Activer `must_change_password`** : enregistrer le middleware, forcer le changement à la création/réinitialisation, exempter correctement les vues de reset.
5. **Fiabiliser le parcours candidature stage** : renseigner `full_name`, exiger `internship` pour `application_type='internship'`, sécuriser `notify_application_status`.
6. **Créer l’onboarding** : action « accepter → créer `Intern` + `User` + lien `application` », avec envoi d’identifiants et `must_change_password=True`.
7. **Unifier les stages** : conserver `Internship`, déprécier `JobListing.job_type='stage'`, supprimer la route publique en doublon.
8. **Relier candidatures et offres** : ajouter `JobApplication.job_listing`, migrer, recalculer les compteurs.
9. **Corriger les listes publiques** : filtrer sur `is_open`/`deadline`.
10. **Sécuriser les fichiers et le consentement** : validateurs sur `cv`/`photo`, case `consent` sur le formulaire emploi, newsletter opt-in.
11. **Sécuriser la réinitialisation** : valider l’expiration dans `dispatch`, supprimer le champ code redondant, invalider les anciens codes, ajouter un rate limit.
12. **Compléter les tests** : dashboard par rôle, candidature stage (nom complet), acceptation → onboarding, certificats, reset, permissions utilisateurs.

---

## 7. Conclusion

Le module couvre bien la structure de données (rôles, offres, candidatures, stagiaires, certificats), mais **les parcours critiques ne sont pas opérationnels** : le dashboard est inaccessible, les emails ne partent pas, les candidatures stage perdent le nom du candidat, et l’acceptation ne crée aucun accès stagiaire. Les incohérences de permissions (`direction` → `admin`) et l’absence de `must_change_password` constituent en outre des risques de sécurité directs.

Une correction prioritaire des routes, des permissions et du parcours « candidature → stagiaire → compte » est nécessaire avant toute mise en production. Les points M1 (double modèle de stages) et M2 (absence de lien candidature/offre) devraient ensuite être traités pour éviter une dette de données durable.
