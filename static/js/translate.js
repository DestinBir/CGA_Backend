/**
 * Translate.js - Lightweight translation library
 * Translates entire page with just two lines of code
 */

class Translator {
    constructor() {
        this.currentLang = this.getSavedLanguage();
        this.translations = {};
    }

    /**
     * Get saved language preference
     */
    getSavedLanguage() {
        // Check localStorage first
        const stored = localStorage.getItem('siteLanguage');
        if (stored) return stored;

        // Check cookie
        const cookieValue = this.getCookie('siteLanguage');
        if (cookieValue) return cookieValue;

        // Default to French
        return 'fr';
    }

    /**
     * Get cookie value
     */
    getCookie(name) {
        const value = `; ${document.cookie}`;
        const parts = value.split(`; ${name}=`);
        if (parts.length === 2) return parts.pop().split(';').shift();
        return null;
    }

    /**
     * Set cookie value
     */
    setCookie(name, value, days = 365) {
        const expires = new Date();
        expires.setTime(expires.getTime() + days * 24 * 60 * 60 * 1000);
        document.cookie = `${name}=${value};expires=${expires.toUTCString()};path=/;SameSite=Lax`;
    }

    /**
     * Translate the entire page to specified language
     * @param {string} lang - Language code ('fr' or 'en')
     */
    translateTo(lang) {
        if (!['fr', 'en'].includes(lang)) {
            console.error('Invalid language. Must be "fr" or "en"');
            return;
        }

        this.currentLang = lang;

        // Save preference
        localStorage.setItem('siteLanguage', lang);
        this.setCookie('siteLanguage', lang);

        // Update all elements with data-fr and data-en attributes
        this.translateElements(lang);

        // Update language indicator
        this.updateLanguageIndicator(lang);

        // Trigger custom event for other scripts
        document.dispatchEvent(new CustomEvent('languageChanged', { detail: { language: lang } }));
    }

    /**
     * Translate all elements with translation attributes
     * @param {string} lang - Target language
     */
    translateElements(lang) {
        const elements = document.querySelectorAll('[data-fr][data-en]');

        elements.forEach(element => {
            const text = element.getAttribute(`data-${lang}`);
            if (text) {
                // Check if element has children that should not be replaced
                if (element.querySelector('[data-fr][data-en]')) {
                    // Has nested translatable elements, only update text nodes
                    this.updateTextNodes(element, text);
                } else {
                    element.textContent = text;
                }
            }
        });

        // Handle placeholders
        const inputElements = document.querySelectorAll('[data-placeholder-fr][data-placeholder-en]');
        inputElements.forEach(element => {
            const placeholder = element.getAttribute(`data-placeholder-${lang}`);
            if (placeholder) {
                element.placeholder = placeholder;
            }
        });

        // Handle titles
        const titleElements = document.querySelectorAll('[data-title-fr][data-title-en]');
        titleElements.forEach(element => {
            const title = element.getAttribute(`data-title-${lang}`);
            if (title) {
                element.title = title;
            }
        });

        // Handle alt text for images
        const imgElements = document.querySelectorAll('[data-alt-fr][data-alt-en]');
        imgElements.forEach(element => {
            const alt = element.getAttribute(`data-alt-${lang}`);
            if (alt) {
                element.alt = alt;
            }
        });

        // Update body language attribute
        document.documentElement.lang = lang;
        document.body.setAttribute('data-language', lang);
    }

    /**
     * Update only text nodes of an element
     * @param {HTMLElement} element 
     * @param {string} text 
     */
    updateTextNodes(element, text) {
        for (let node of element.childNodes) {
            if (node.nodeType === Node.TEXT_NODE && node.textContent.trim()) {
                node.textContent = text;
                break;
            }
        }
    }

    /**
     * Update language indicator in UI
     * @param {string} lang 
     */
    updateLanguageIndicator(lang) {
        const indicator = document.getElementById('currentLang');
        if (indicator) {
            indicator.textContent = lang.toUpperCase();
        }

        // Update active state on language buttons
        document.querySelectorAll('[data-lang-btn]').forEach(btn => {
            const btnLang = btn.getAttribute('data-lang-btn');
            if (btnLang === lang) {
                btn.classList.add('active');
            } else {
                btn.classList.remove('active');
            }
        });
    }

    /**
     * Get current language
     */
    getCurrentLanguage() {
        return this.currentLang;
    }

    /**
     * Initialize translator on page load
     */
    init() {
        // Translate to saved language
        this.translateTo(this.currentLang);

        // Setup language switcher buttons
        document.addEventListener('DOMContentLoaded', () => {
            document.querySelectorAll('[data-lang-btn]').forEach(btn => {
                btn.addEventListener('click', (e) => {
                    e.preventDefault();
                    const lang = btn.getAttribute('data-lang-btn');
                    this.translateTo(lang);
                    this.showNotification(lang);
                });
            });
        });
    }

    /**
     * Show notification when language changes
     * @param {string} lang 
     */
    showNotification(lang) {
        const messages = {
            'fr': 'Langue changée en Français',
            'en': 'Language changed to English'
        };

        // Check if there's a global notification function
        if (typeof showNotification === 'function') {
            showNotification(messages[lang]);
        } else {
            console.log(messages[lang]);
        }
    }
}

// Create global instance
const translator = new Translator();

// Auto-initialize
translator.init();

// Export for use in other scripts
window.translator = translator;

// Convenience function for switching language
window.switchLanguage = function (lang) {
    translator.translateTo(lang);
    translator.showNotification(lang);
};
