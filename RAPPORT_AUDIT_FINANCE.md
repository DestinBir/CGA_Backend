# Rapport d’audit — Module Finance (CGA Backend)

**Rôle :** testeur logiciel spécialisé comptabilité / finance d’entreprise  
**Périmètre analysé :** `finance/models.py`, `finance/services.py`, `finance/views.py`, `finance/forms.py`, `finance/ohada.py`, `finance/numbering.py`, `dashboard/views.py` (parties finance), `dashboard/forms.py`, templates PDF/bilan, `core/status`, `core/tasks.py`.  
**Référentiel visé :** SYSCOHADA révisé, partie double, séparation des exercices, piste d’audit.

---

## 1. Synthèse exécutive

Le module est fonctionnel pour la saisie de base, mais **les états financiers ne sont pas fiables** : le même mois peut afficher trois résultats différents selon l’écran. Les causes principales sont le mélange trésorerie/comptabilité d’engagement, la comptabilisation en partie simple des transactions externes, et des statuts de factures/paiements non synchronisés.

**Niveau de risque global : ÉLEVÉ.** En l’état, le module ne devrait pas servir à produire des états financiers officiels ou des déclarations fiscales sans corrections.

| Criticité | Nombre de constats |
|---|---|
| Critique | 6 |
| Majeur | 10 |
| Moyen | 9 |
| Mineur / qualité | 6 |

---

## 2. Constats CRITIQUES

### C1. Trois définitions incompatibles du chiffre d’affaires et du résultat
- `dashboard/views.py:657-659` (`FinanceOverviewView`) : revenu = **somme des paiements TTC** + transactions externes de type `income`.
- `dashboard/views.py:3484-3504` (`BalanceSheetView`) : revenu = **factures payées au montant `amount` (HT)** + transactions externes `income`.
- `dashboard/views.py:1462-1503` (`GenerateReportView`) : revenu = **paiements du mois TTC**, sans transactions externes.

**Impact :** le tableau de bord, le bilan et le rapport mensuel ne donnent jamais le même résultat. La TVA collectée est comptée comme produit dans deux vues sur trois.

**Recommandation :** définir une seule source de vérité (journal comptable), et distinguer produits (classe 7), encaissements (trésorerie) et TVA (443).

### C2. Les opérations de financement sont traitées comme des produits/charges
`dashboard/views.py:654-655`, `3489-3501` et `765-770` agrègent **tous** les `ExternalTransaction` de type `income` en revenus et `expense` en charges, y compris :
- `capital` (apport → capitaux propres, 101)
- `loan` (emprunt → dette, 164)
- `donation` / `grant` (produits exceptionnels/subventions, pas du CA)
- `receivable_payment` (encaissement d’une créance, pas un produit)
- `loan_repayment`, `debt_payment`, `owners_draw` (remboursements/prélèvements, pas des charges)

**Impact :** un emprunt de 10 000 USD augmente artificiellement le résultat de 10 000 USD ; un remboursement d’emprunt dégrade artificiellement le résultat. Les transactions `cancelled` sont également incluses (aucun filtre sur le statut).

**Recommandation :** mapper chaque catégorie vers un compte de bilan ou de gestion, et n’alimenter le résultat qu’avec les comptes de classe 6/7. Exclure systématiquement `cancelled`.

### C3. Journal comptable déséquilibré (partie simple)
`dashboard/views.py:3522-3530` (et `3638-3646`) comptabilise une transaction externe sur **un seul compte** :
- revenu → crédit du compte
- dépense → débit du compte

Aucune contrepartie de trésorerie (521/571) n’est enregistrée. Le total débits ≠ total crédits. La même logique s’applique aux entrées `ExternalTransaction` du bilan.

**Impact :** le « Journal des écritures comptables » n’est pas une comptabilité en partie double ; impossible d’en tirer une balance fiable.

**Recommandation :** générer deux lignes par transaction (ex. `Dr 521 / Cr 101` pour un capital), et contrôler l’équilibre débit=crédit à l’affichage.

### C4. Paiements et statut de facture non synchronisés
- `dashboard/views.py:1342-1351` (`PaymentCreateView`) : enregistre un paiement **sans jamais mettre à jour le statut de la facture**. Une facture intégralement payée reste `SENT` et est exclue du revenu du bilan.
- `finance/views.py:461-477` (`record_payment`) : convertit le montant en `float`, **marque la facture `PAID` même en cas de paiement partiel**, et ne contrôle ni le surpaiement ni le reste dû.
- `finance/services.py:107-140` : même problème (`mark_invoice_as_paid` force `PAID`).
- `dashboard/views.py:1375-1381` : la suppression d’un paiement ne rétablit pas le statut de la facture.

**Impact :** comptabilité des encaissements fausse, créances clients sous-évaluées ou sur-évaluées, impossibilité de gérer les paiements partiels.

**Recommandation :** introduire un statut `PARTIALLY_PAID`, calculer le reste dû à partir des paiements, et recalculer le statut à chaque création/modification/suppression de paiement.

### C5. Contrôle d’accès insuffisant sur les routes `/finance/`
`finance/views.py` utilise uniquement `LoginRequiredMixin` (lignes 30, 87, 115, 291, 330, 355, 403, 526, 556…), alors que `dashboard/views.py` applique `FinanceAccessMixin` (`admin/direction/finance`).

**Impact :** tout utilisateur authentifié (marketing, stagiaire, etc.) peut accéder à `/finance/invoices/`, `/finance/expenses/`, `/finance/proformas/` et **créer/modifier/supprimer** des écritures financières.

**Recommandation :** appliquer le même mixin de rôle sur toutes les vues de `finance/views.py`, ou supprimer ce module dupliqué au profit de `dashboard/views.py`.

### C6. Absence de validation des données financières
Aucune contrainte sur :
- montants négatifs (`Payment.amount`, `Expense.amount`, `ExternalTransaction.amount`, `paid_amount`) — `finance/models.py:134,202,342-343`
- remises > 100 % ou négatives — `finance/models.py:424,652`
- quantités négatives — `finance/models.py:418,646`
- taux de TVA < 0 ou > 100 — `finance/models.py:34,463`
- échéance antérieure à la date d’émission — `finance/models.py:40-41,471-472`
- codes comptables libres (n’importe quelle chaîne) — `finance/forms.py:199-210,317-328`
- cohérence `client` du paiement vs `client` de la facture — `dashboard/forms.py:112-127`

**Impact :** écritures aberrantes, montants négatifs, TVA incohérente, lettrage impossible.

**Recommandation :** ajouter `MinValueValidator`, `MaxValueValidator`, `CheckConstraint`, et valider les codes SYSCOHADA contre une liste fermée.

---

## 3. Constats MAJEURS

### M1. Double implémentation de la numérotation, non fiable
- `finance/numbering.py:20-30` compte par `issue_date` (année/mois de la date de facture).
- `finance/services.py:35-44` compte par préfixe `invoice_number` du mois courant.

**Problèmes :** une facture antidatée reçoit un numéro du mois courant ; une suppression/libération réutilise un numéro ; `count()+1` n’est pas atomique (course possible → `IntegrityError` au lieu de réessayer).

**Impact :** rupture de la séquence légale des factures, risque fiscal.

**Recommandation :** séquence dédiée (table `Sequence` avec `select_for_update`), numéro basé sur la date d’émission réelle, jamais réutilisé.

### M2. Factures/proformas modifiables ou supprimables après émission
`dashboard/views.py:931-975`, `1118-1161` : aucune restriction selon le statut. Une facture `PAID` peut être éditée ou supprimée. Aucun journal d’audit exploité : `InvoiceStatusUpdateView` et `ProformaStatusUpdateView` (`978-991`, `1164-1177`) font `status = ...; save()` **sans passer par `set_status()`**, donc sans `StatusLog` ni notifications.

**Impact :** atteinte à l’intangibilité des écritures, absence de piste d’audit.

**Recommandation :** verrouiller les documents émis, utiliser les transitions centralisées, archiver au lieu de supprimer (soft delete).

### M3. Conversion proforma → facture non transactionnelle
`finance/models.py:570-619` :
- pas de `transaction.atomic()` : si la copie des lignes échoue, la facture reste sans lignes ;
- pas de garde sur le statut (une proforma `CANCELLED`/expirée peut être convertie) ;
- `Invoice.save()` déclenche la notification **avant** la copie des lignes (`models.py:113-116`) → email/notification avec un document vide ;
- risque de double conversion concurrente malgré le `OneToOne`.

**Recommandation :** atomicité, verrou `select_for_update`, contrôle du statut, notification après création des lignes.

### M4. Bilan : revenus et actifs incohérents
`dashboard/views.py:3485-3486` : revenu = `Sum('amount')` des factures payées. Or `amount` n’est synchronisé que par `_sync_document_amount` (`dashboard/views.py:136-138`) appelé dans les vues. Toute création/modification via l’admin Django ou une commande laisse `amount` nul ou obsolète → **revenu sous-évalué**.

De plus :
- le journal n’intègre que les factures **payées** (`3517`) alors que les créances incluent les factures **non payées** (`3507,3513`) : les deux états ne se réconcilient pas ;
- les dépenses d’`equipment` sont comptabilisées en `244` (immobilisation) mais déduites comme charge dans le résultat ;
- la TVA déductible sur achats n’existe pas ;
- aucun contrôle débit = crédit affiché.

### M5. Rapport financier mensuel incohérent
`dashboard/views.py:1462-1508` :
- `total_revenue` = paiements (trésorerie, TTC) ;
- `ohada_summary.revenue_accounts` = factures payées par `issue_date` (engagement, HT) ;
- transactions externes ignorées ;
- `FinancialReport.unique_together = ['month']` (`finance/models.py:294`) sur un `DateField` libre : `2026-01-01` et `2026-01-15` créent deux rapports du même mois.

### M6. Agrégation mensuelle erronée
`dashboard/views.py:735-743` et `759-771` : `today.replace(day=1) - timedelta(days=30 * i)` puis `+35 days`. Les fenêtres ne correspondent pas aux mois calendaires (le 1er du mois peut être exclu, chevauchements possibles). Les graphiques et tendances sont donc faux.

### M7. Logique « en retard » contradictoire
- `finance/models.py:97-98` : `is_overdue` est vrai pour toute facture non payée, **y compris `DRAFT` et `CANCELLED`**.
- `finance/services.py:55-58` : `get_overdue_invoices()` ne retient que `SENT`.
- `core/tasks.py:65-79` : les factures `SENT` deviennent `OVERDUE`, donc `get_overdue_invoices()` ne les voit plus → les statistiques « en retard » tombent à 0 après le passage du middleware.
- `finance/services.py:97-102` : même filtrage restrictif.
- `finance/models.py:551-553` : `Proforma.is_overdue` ignore l’annulation et la conversion.

### M8. Comptes de contrepartie non dérivés du document
- `finance/models.py:138` : `Payment.credit_account_code` vaut par défaut `411`, indépendamment du `receivable_account_code` de la facture payée.
- `finance/models.py:249-253` : toute dépense est créditée en `571 Caisse`, même si payée par banque/virement (aucun champ mode de paiement sur `Expense`).
- `finance/forms.py:384-391` : les comptes débit/crédit du paiement sont librement modifiables sans contrôle de cohérence.

### M9. Absence de devise et incohérence PDF
`Invoice`, `Payment`, `Expense`, `ExternalTransaction` n’ont **aucun champ `currency`** (seul `Proforma` en a un, `finance/models.py:464`). Le PDF facture code en dur le `$` (`templates/finance/invoice_pdf.html:121-123`) alors que le PDF proforma utilise `document.currency`. Aucune conversion/taux de change.

**Impact :** impossible de gérer USD/CDF, addition de montants de devises différentes.

### M10. Pas d’avoirs (notes de crédit) ni de paiements partiels
Aucun modèle d’avoir/annulation partielle, et `InvoiceStatus` (`core/status/enums.py:20-25`) n’a pas de statut `PARTIALLY_PAID`. Le seul moyen de corriger une facture est de la modifier ou supprimer, ce qui est proscrit comptablement.

---

## 4. Constats MOYENS

| # | Constat | Référence | Impact |
|---|---|---|---|
| M-1 | `ExternalTransaction.save()` écrase le statut choisi et auto-paye les montants nuls | `finance/models.py:397-404` | `amount=0` → `paid` + `paid_date` ; `cancelled` avec `paid_amount>0` → `partial/paid` |
| M-2 | Statut `paid` possible avec `paid_amount=0` | `finance/models.py:397-404` + `dashboard/forms.py` | incohérence statut/montant |
| M-3 | `subtotal` retombe sur `self.amount` si la somme des lignes vaut 0 | `finance/models.py:63,510` | remise 100 % → ancien montant réutilisé |
| M-4 | Totaux de lignes non quantifiés (pas d’arrondi au centime) | `finance/models.py:441-445,668-673` | écarts d’arrondi, déséquilibre possible |
| M-5 | `account_label()` ne connaît qu’une liste fermée | `finance/ohada.py:50-54` | libellé vide pour tout compte personnalisé |
| M-6 | Admin : `ExternalTransaction` non enregistré | `finance/admin.py` | pas de gestion/contrôle en back-office |
| M-7 | Admin : édition des lignes ne resynchronise pas `amount` | `finance/admin.py:14-34` | bilan faux |
| M-8 | PDF de secours renvoyé en `.pdf` mais contenant du HTML | `finance/views.py:198-205`, `finance/pdf_generator.py` | fichier corrompu côté `/finance/` (le chemin dashboard utilise `core/pdf_utils` correct) |
| M-9 | Vues/formulaires dupliqués `finance/` vs `dashboard/` avec comportements différents | `finance/views.py` vs `dashboard/views.py` | maintenance, incohérences fonctionnelles, risque de régression |

---

## 5. Constats MINEURS / QUALITÉ

- `finance/pdf_generator.py:22` : `if True:` (code mort), import `render_to_string`/`settings` partiellement inutiles.
- `finance/views.py` : imports non utilisés (`FileResponse`, `PaymentForm`, `InvoiceLineItem`, etc.).
- Messages de validation mélangeant anglais et français (`finance/forms.py:237-243`).
- `Award` (prix/récompenses) hébergé dans `finance` alors qu’il n’a pas de logique comptable.
- `finance/tests.py` est **vide** : aucune couverture de tests sur les calculs financiers, la numérotation, les statuts ou le bilan.
- `FinancialValidationStatus` existe mais n’est utilisé nulle part : pas de workflow de validation/approbation des écritures.

---

## 6. Plan d’action recommandé (par priorité)

1. **Unifier la source de vérité comptable** : un service unique de journal (partie double) alimenté par factures, paiements, dépenses et transactions externes. Toutes les vues (dashboard, bilan, rapports) doivent lire ce journal.
2. **Corriger la partie double des transactions externes** (contrepartie trésorerie obligatoire) et exclure `cancelled`.
3. **Synchroniser paiements ↔ statut facture** : statut `PARTIALLY_PAID`, contrôle du reste dû, recalcul à chaque CRUD, montants en `Decimal`.
4. **Sécuriser l’accès** : `FinanceAccessMixin` sur `/finance/` ou suppression du doublon.
5. **Verrouiller les documents émis** et activer `set_status()` + `StatusLog` pour la piste d’audit.
6. **Fiabiliser la numérotation** (séquence atomique, non réutilisable, basée sur la date d’émission).
7. **Ajouter les validations** (montants, remises, TVA, dates, codes comptables, cohérence client/facture).
8. **Refondre le bilan** : classement SYSCOHADA correct, équipement en immobilisation, TVA déductible, contrôle débit=crédit.
9. **Ajouter une devise** aux documents et un taux de change, ou bloquer le multi-devises.
10. **Créer une suite de tests** : totaux, TVA, conversions, numérotation, statuts, paiements partiels, équilibre du journal.

---

## 7. Conclusion

Le module couvre le flux « devis/proforma → facture → paiement → dépense », mais les **règles comptables fondamentales** (partie double, séparation produit/trésorerie, unicité de la numérotation, piste d’audit, cohérence des statuts) ne sont pas respectées. Les écrans « Tableau de bord », « Bilan » et « Rapports » produisent des indicateurs divergents. Une refonte ciblée des services de calcul et un renforcement des contrôles sont nécessaires avant toute utilisation en production comptable.
