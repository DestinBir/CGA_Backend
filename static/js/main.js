// CGA - Custom JavaScript

// Smooth scrolling
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function (e) {
        e.preventDefault();
        const target = document.querySelector(this.getAttribute('href'));
        if (target) {
            target.scrollIntoView({
                behavior: 'smooth'
            });
        }
    });
});

// Navbar background on scroll
window.addEventListener('scroll', function () {
    const navbar = document.querySelector('.navbar');
    if (window.scrollY > 50) {
        navbar.classList.add('scrolled');
    } else {
        navbar.classList.remove('scrolled');
    }
});

// Auto-hide alerts
setTimeout(() => {
    const alerts = document.querySelectorAll('.alert');
    alerts.forEach(alert => {
        const bsAlert = new bootstrap.Alert(alert);
        bsAlert.close();
    });
}, 5000);

// Dashboard sidebar toggle (mobile)
const sidebarToggle = document.getElementById('sidebarToggle');
if (sidebarToggle) {
    sidebarToggle.addEventListener('click', function () {
        document.querySelector('.sidebar').classList.toggle('show');
    });
}

// Confirm delete actions
document.querySelectorAll('[data-confirm]').forEach(element => {
    element.addEventListener('click', function (e) {
        const message = this.dataset.confirm || 'Êtes-vous sûr de vouloir continuer?';
        if (!confirm(message)) {
            e.preventDefault();
        }
    });
});

// Initialize tooltips
const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
tooltipTriggerList.map(function (tooltipTriggerEl) {
    return new bootstrap.Tooltip(tooltipTriggerEl);
});

// Initialize popovers  
const popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
popoverTriggerList.map(function (popoverTriggerEl) {
    return new bootstrap.Popover(popoverTriggerEl);
});

console.log('CGA - Code, Growth Alive - System Ready ✓');

// ===========================
// Language Switcher
// ===========================

// Get current language from localStorage or default to 'fr'
function getCurrentLanguage() {
    return localStorage.getItem('siteLanguage') || 'fr';
}

// Set language
function setLanguage(lang) {
    localStorage.setItem('siteLanguage', lang);
}

// Switch language function
function switchLanguage(lang) {
    console.log('Switching language to:', lang);

    // Send request to set language cookie
    fetch('/api/set-language/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ language: lang })
    })
        .then(response => response.json())
        .then(data => {
            console.log('API response:', data);
            if (data.success) {
                setLanguage(lang);

                // Update the language display
                const currentLangEl = document.getElementById('currentLang');
                if (currentLangEl) {
                    currentLangEl.textContent = lang.toUpperCase();
                }

                // Update LANGUAGE_CODE for templates
                document.body.setAttribute('data-language', lang);

                // Show success message
                const message = lang === 'fr' ? 'Langue changée en Français' : 'Language changed to English';
                showNotification(message);

                // Reload page to apply language changes
                setTimeout(() => {
                    location.reload();
                }, 500);
            }
        })
        .catch(error => {
            console.error('Error switching language:', error);
            showNotification('Erreur lors du changement de langue');
        });
}

// Initialize language on page load
document.addEventListener('DOMContentLoaded', function () {
    const currentLang = getCurrentLanguage();
    const currentLangEl = document.getElementById('currentLang');

    if (currentLangEl) {
        currentLangEl.textContent = currentLang.toUpperCase();
    }

    document.body.setAttribute('data-language', currentLang);
});

// Show notification helper
function showNotification(message) {
    // Create notification element
    const notification = document.createElement('div');
    notification.className = 'fixed top-24 right-4 bg-cga-gold text-white px-6 py-3 rounded-lg shadow-lg z-50 transform transition-all duration-300';
    notification.textContent = message;

    document.body.appendChild(notification);

    // Fade out and remove
    setTimeout(() => {
        notification.style.opacity = '0';
        setTimeout(() => {
            notification.remove();
        }, 300);
    }, 2500);
}

