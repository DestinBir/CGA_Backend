# Translate.js - Guide d'Utilisation

## 🌐 Vue d'Ensemble

**Translate.js** est une bibliothèque JavaScript légère qui permet de traduire une page entière avec seulement deux lignes de code. Elle remplace l'ancienne API de traduction basée sur LibreTranslate.

## ✨ Avantages

- **Léger** : Aucune dépendance externe
- **Simple** : Juste des attributs HTML à ajouter
- **Rapide** : Traduit instantanément sans appel API
- **Persistant** : Sauvegarde la préférence de langue (localStorage + cookies)
- **Flexible** : Supporte texte, placeholders, titres, alt text

## 🚀 Installation

### 1. Inclure le script

Le script est déjà inclus dans [templates/base.html](templates/base.html):

```html
<!-- Translation Library -->
<script src="{% static 'js/translate.js' %}"></script>
```

### 2. C'est tout ! 🎉

La bibliothèque s'initialise automatiquement au chargement de la page.

## 📖 Utilisation

### Méthode 1 : Attributs data-fr et data-en

Ajoutez simplement les attributs `data-fr` et `data-en` à vos éléments HTML :

```html
<!-- Texte simple -->
<h1 data-fr="Bienvenue sur notre site" data-en="Welcome to our website">
    Bienvenue sur notre site
</h1>

<!-- Paragraphe -->
<p data-fr="Nous offrons des services de qualité" 
   data-en="We offer quality services">
    Nous offrons des services de qualité
</p>

<!-- Boutons -->
<button data-fr="Cliquez ici" data-en="Click here">
    Cliquez ici
</button>
```

### Méthode 2 : Placeholders

Pour les champs de formulaire :

```html
<input type="text" 
       placeholder="Entrez votre nom"
       data-placeholder-fr="Entrez votre nom"
       data-placeholder-en="Enter your name">

<textarea placeholder="Votre message"
          data-placeholder-fr="Votre message"
          data-placeholder-en="Your message">
</textarea>
```

### Méthode 3 : Titres et Alt Text

```html
<!-- Titre (tooltip) -->
<button data-title-fr="Cliquez pour envoyer"
        data-title-en="Click to submit"
        title="Cliquez pour envoyer">
    Envoyer
</button>

<!-- Alt text pour images -->
<img src="logo.png" 
     alt="Logo de l'entreprise"
     data-alt-fr="Logo de l'entreprise"
     data-alt-en="Company logo">
```

## 🎛️ Contrôles de Langue

### Changer de langue

Utilisez la fonction globale `switchLanguage()` :

```javascript
// Passer en français
switchLanguage('fr');

// Passer en anglais
switchLanguage('en');
```

### Dans les templates HTML

Les boutons de changement de langue utilisent déjà cette fonction :

```html
<!-- Desktop -->
<button onclick="switchLanguage('fr')">🇫🇷 Français</button>
<button onclick="switchLanguage('en')">🇬🇧 English</button>
```

Ces boutons sont déjà dans [templates/components/navbar.html](templates/components/navbar.html).

### Obtenir la langue actuelle

```javascript
const currentLang = translator.getCurrentLanguage();
console.log('Langue actuelle:', currentLang); // 'fr' ou 'en'
```

## 🎨 Exemple Complet

```html
<!DOCTYPE html>
<html>
<head>
    <title>Exemple Translate.js</title>
</head>
<body>
    <!-- Titre de page -->
    <h1 data-fr="Bienvenue sur CGA" data-en="Welcome to CGA">
        Bienvenue sur CGA
    </h1>
    
    <!-- Description -->
    <p data-fr="Nous sommes une entreprise de services" 
       data-en="We are a service company">
        Nous sommes une entreprise de services
    </p>
    
    <!-- Formulaire -->
    <form>
        <input type="text" 
               placeholder="Nom"
               data-placeholder-fr="Nom"
               data-placeholder-en="Name">
        
        <input type="email" 
               placeholder="Email"
               data-placeholder-fr="Email"
               data-placeholder-en="Email">
        
        <button type="submit"
                data-fr="Envoyer"
                data-en="Submit">
            Envoyer
        </button>
    </form>
    
    <!-- Boutons de langue -->
    <div>
        <button onclick="switchLanguage('fr')">🇫🇷 FR</button>
        <button onclick="switchLanguage('en')">🇬🇧 EN</button>
    </div>
    
    <!-- Inclure translate.js -->
    <script src="{% static 'js/translate.js' %}"></script>
</body>
</html>
```

## 💡 Bonnes Pratiques

### 1. Toujours fournir les deux langues

```html
<!-- ✅ Bon -->
<h1 data-fr="Titre français" data-en="English title">Titre français</h1>

<!-- ❌ Mauvais -->
<h1 data-fr="Titre français">Titre français</h1>
```

### 2. Mettre le contenu français par défaut

Le texte par défaut dans l'élément doit être en français :

```html
<!-- ✅ Bon -->
<p data-fr="Texte français" data-en="English text">Texte français</p>

<!-- ❌ Mauvais -->
<p data-fr="Texte français" data-en="English text">English text</p>
```

### 3. Utiliser avec les modèles Django

Combinez avec les champs bilingues de vos modèles :

```django
<h2 data-fr="{{ service.name_fr }}" 
    data-en="{{ service.name_en }}">
    {{ service.name_fr }}
</h2>

<p data-fr="{{ service.description_fr }}" 
   data-en="{{ service.description_en }}">
    {{ service.description_fr }}
</p>
```

### 4. Éléments imbriqués

Pour les éléments avec des enfants, translate.js gère intelligemment le texte :

```html
<button data-fr="Envoyer" data-en="Submit">
    <i class="fas fa-paper-plane"></i>
    Envoyer
</button>
```

## 🔧 API JavaScript

### Classe Translator

```javascript
// Instance globale
const translator = window.translator;

// Traduire vers une langue
translator.translateTo('en');

// Obtenir la langue actuelle
const lang = translator.getCurrentLanguage(); // 'fr' ou 'en'

// Écouter les changements de langue
document.addEventListener('languageChanged', (e) => {
    console.log('Nouvelle langue:', e.detail.language);
});
```

### Fonction globale

```javascript
// Raccourci pour changer de langue
switchLanguage('en');
```

## 🎯 Persistance

La préférence de langue est sauvegardée automatiquement dans :

1. **localStorage** (`siteLanguage`)
2. **Cookie** (`siteLanguage`, expire dans 1 an)
3. **Attribut HTML** (`data-language` sur `<body>`)

La langue est restaurée automatiquement au rechargement de la page.

## 🔄 Migration depuis l'ancienne API

### Avant (API de traduction)

```javascript
// Ancien code - NE PLUS UTILISER
fetch('/api/translate/', {
    method: 'POST',
    body: JSON.stringify({text: 'Bonjour', source: 'fr', target: 'en'})
});
```

### Après (Translate.js)

```html
<!-- Nouveau code -->
<span data-fr="Bonjour" data-en="Hello">Bonjour</span>
```

## 📊 Comparaison

| Fonctionnalité | Ancienne API | Translate.js |
|----------------|--------------|--------------|
| **Vitesse** | Lent (appel réseau) | Instantané |
| **Dépendances** | API externe | Aucune |
| **Coût** | Nécessite clé API | Gratuit |
| **Complexité** | Complexe | Simple |
| **Maintenance** | Champs manuels | Automatique |

## 🐛 Dépannage

### La langue ne change pas

Vérifiez que :
1. `translate.js` est bien chargé
2. Les attributs `data-fr` et `data-en` sont présents
3. La console n'affiche pas d'erreurs

### Le texte n'est pas traduit

Assurez-vous que :
1. Les attributs sont sur l'élément correct
2. Le contenu par défaut est en français
3. Les deux attributs (`data-fr` et `data-en`) sont présents

## 📚 Fichiers Modifiés

- ✅ Créé : [static/js/translate.js](static/js/translate.js)
- ✅ Modifié : [static/js/main.js](static/js/main.js) (simplifié)
- ✅ Modifié : [templates/base.html](templates/base.html) (ajout script)
- ✅ Modifié : [main/urls.py](main/urls.py) (suppression endpoints API)
- ❌ Supprimé : `main/translation_api.py`
- ❌ Supprimé : `main/translation_views.py`

## 🎓 Ressources

- [Documentation HTML5 translate](https://developer.mozilla.org/en-US/docs/Web/HTML/Global_attributes/translate)
- [LocalStorage API](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage)
- [Custom Events](https://developer.mozilla.org/en-US/docs/Web/API/CustomEvent)

---

**Note** : Les modèles Django conservent leurs champs bilingues (`_fr` et `_en`) pour stocker les traductions. Translate.js permet simplement d'afficher la bonne version côté client.
