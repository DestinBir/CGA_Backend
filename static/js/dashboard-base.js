(function () {
    const sidebar = document.getElementById('sidebar');
    const overlay = document.getElementById('overlay');
    const openBtn = document.getElementById('openSidebar');
    const closeBtn = document.getElementById('closeSidebar');

    function openSidebar() {
        if (!sidebar || !overlay) return;
        sidebar.classList.remove('-translate-x-full');
        overlay.classList.remove('hidden');
        document.body.style.overflow = 'hidden';
    }

    function closeSidebar() {
        if (!sidebar || !overlay) return;
        sidebar.classList.add('-translate-x-full');
        overlay.classList.add('hidden');
        document.body.style.overflow = '';
    }

    if (openBtn) openBtn.addEventListener('click', openSidebar);
    if (closeBtn) closeBtn.addEventListener('click', closeSidebar);
    if (overlay) overlay.addEventListener('click', closeSidebar);

    const currentPath = window.location.pathname;
    let activeItem = null;
    let bestMatchLength = -1;

    document.querySelectorAll('.nav-item[data-path]').forEach(function (el) {
        const href = el.getAttribute('data-path');
        if (!href) return;

        const isExactMatch = currentPath === href;
        const isNestedMatch = href !== '/dashboard/' && currentPath.startsWith(href);

        if (isExactMatch || isNestedMatch) {
            const score = href.length;
            if (score > bestMatchLength) {
                bestMatchLength = score;
                activeItem = el;
            }
        }
    });

    if (activeItem) {
        activeItem.classList.add('active');
        activeItem.scrollIntoView({ block: 'nearest' });
    }

    document.addEventListener('click', function (event) {
        const trigger = event.target.closest('[data-confirm-message]');
        if (!trigger) {
            return;
        }

        const message = trigger.getAttribute('data-confirm-message') || 'Confirmer cette action ?';
        if (!window.confirm(message)) {
            event.preventDefault();
            event.stopPropagation();
        }
    });

    document.querySelectorAll('[data-progress-width]').forEach(function (bar) {
        const value = Number(bar.getAttribute('data-progress-width')) || 0;
        const safe = Math.max(0, Math.min(100, value));
        bar.style.width = `${safe}%`;
    });
})();
