// CGA dashboard shell: mobile sidebar, active link, collapsible groups,
// theme toggle, header menus and the Ctrl+K command palette.
(function () {
    'use strict';
    const root = document.documentElement;
    const store = {
        get(key) { try { return localStorage.getItem(key); } catch (e) { return null; } },
        set(key, value) { try { localStorage.setItem(key, value); } catch (e) { /* private mode */ } },
    };

    /* ---------- mobile sidebar ---------- */
    const sidebar = document.getElementById('dashboardSidebar');
    const backdrop = document.getElementById('sidebarBackdrop');
    const toggle = document.getElementById('sidebarToggle');
    const closeBtn = document.getElementById('sidebarClose');
    const desktop = window.matchMedia('(min-width: 1024px)');

    function setOpen(open, restoreFocus) {
        if (!sidebar) return;
        sidebar.inert = !open && !desktop.matches;
        sidebar.classList.toggle('-translate-x-full', !open);
        if (backdrop) backdrop.classList.toggle('hidden', !open);
        document.body.classList.toggle('overflow-hidden', open && !desktop.matches);
        if (toggle) {
            toggle.setAttribute('aria-expanded', String(open));
            toggle.setAttribute('aria-label', open ? 'Fermer le menu' : 'Ouvrir le menu');
        }
        if (open && closeBtn) closeBtn.focus();
        else if (restoreFocus && toggle) toggle.focus();
    }
    if (sidebar) {
        sidebar.inert = !desktop.matches;
        if (toggle) toggle.addEventListener('click', () => setOpen(sidebar.classList.contains('-translate-x-full'), true));
        if (backdrop) backdrop.addEventListener('click', () => setOpen(false, true));
        if (closeBtn) closeBtn.addEventListener('click', () => setOpen(false, true));
        desktop.addEventListener('change', () => setOpen(false));
    }

    /* ---------- active link + collapsible groups ---------- */
    const current = window.location.pathname.replace(/\/+$/, '') || '/';
    let active = null;
    let best = -1;
    document.querySelectorAll('#dashboardSidebar .nav-link[href]').forEach((link) => {
        const path = new URL(link.href, window.location.origin).pathname.replace(/\/+$/, '') || '/';
        const match = current === path || (path !== '/dashboard' && current.startsWith(path + '/'));
        if (match && path.length > best) { active = link; best = path.length; }
    });
    if (active) {
        active.classList.add('is-active');
        active.setAttribute('aria-current', 'page');
    }
    document.querySelectorAll('#dashboardSidebar details.nav-group').forEach((group) => {
        const key = 'cga-nav-' + group.dataset.group;
        const saved = store.get(key);
        if (saved !== null) group.open = saved === '1';
        if (active && group.contains(active)) group.open = true;
        group.addEventListener('toggle', () => store.set(key, group.open ? '1' : '0'));
    });
    if (active) active.scrollIntoView({ block: 'nearest' });

    /* ---------- theme ---------- */
    function applyTheme(theme) {
        root.classList.toggle('dark', theme === 'dark');
        document.querySelectorAll('[data-theme-toggle]').forEach((btn) => {
            btn.setAttribute('aria-pressed', String(theme === 'dark'));
            const icon = btn.querySelector('i');
            if (icon) icon.className = theme === 'dark' ? 'fas fa-sun' : 'fas fa-moon';
        });
    }
    applyTheme(root.classList.contains('dark') ? 'dark' : 'light');
    document.addEventListener('click', (event) => {
        const btn = event.target.closest('[data-theme-toggle]');
        if (!btn) return;
        const next = root.classList.contains('dark') ? 'light' : 'dark';
        store.set('cga-theme', next);
        applyTheme(next);
    });

    /* ---------- header dropdowns (<details class="menu">) ---------- */
    document.addEventListener('click', (event) => {
        document.querySelectorAll('details.menu[open]').forEach((menu) => {
            if (!menu.contains(event.target)) menu.open = false;
        });
    });

    /* ---------- command palette ---------- */
    const palette = document.getElementById('cmdk');
    const input = palette && palette.querySelector('input');
    const list = palette && palette.querySelector('ul');
    let items = [];
    let selected = 0;

    function collect() {
        const seen = new Set();
        const out = [];
        document.querySelectorAll('#dashboardSidebar .nav-link[href], [data-cmd][href]').forEach((link) => {
            const href = link.getAttribute('href');
            const label = (link.dataset.cmd || link.textContent).replace(/\s+/g, ' ').trim();
            if (!href || seen.has(href + label)) return;
            seen.add(href + label);
            const group = link.closest('details.nav-group');
            const section = link.dataset.cmdSection || (group ? group.querySelector('summary span').textContent.trim() : '');
            const icon = link.querySelector('i');
            out.push({ href, label, section, icon: icon ? icon.className.replace(/\bw-\d+\b|\btext-center\b/g, '') : 'fas fa-arrow-right' });
        });
        return out;
    }
    const normalize = (s) => s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');

    function render() {
        const q = normalize(input.value.trim());
        const results = items.filter((it) => !q || normalize(it.label + ' ' + it.section).includes(q)).slice(0, 12);
        selected = Math.min(selected, Math.max(results.length - 1, 0));
        list.replaceChildren();
        if (!results.length) {
            const li = document.createElement('li');
            li.className = 'cmdk-empty';
            li.textContent = 'Aucun résultat';
            list.appendChild(li);
            return;
        }
        results.forEach((it, i) => {
            const li = document.createElement('li');
            const a = document.createElement('a');
            a.href = it.href;
            a.setAttribute('role', 'option');
            a.setAttribute('aria-selected', String(i === selected));
            const ic = document.createElement('i');
            ic.className = it.icon;
            const label = document.createElement('span');
            label.textContent = it.label;
            const sec = document.createElement('small');
            sec.textContent = it.section;
            a.append(ic, label, sec);
            a.addEventListener('mousemove', () => { if (selected !== i) { selected = i; render(); } });
            li.appendChild(a);
            list.appendChild(li);
        });
    }
    function openPalette() {
        if (!palette) return;
        items = collect();
        selected = 0;
        input.value = '';
        palette.hidden = false;
        render();
        input.focus();
    }
    function closePalette() { if (palette) palette.hidden = true; }

    if (palette) {
        document.querySelectorAll('[data-cmdk-open]').forEach((btn) => btn.addEventListener('click', openPalette));
        palette.addEventListener('click', (event) => { if (event.target === palette) closePalette(); });
        input.addEventListener('input', () => { selected = 0; render(); });
        input.addEventListener('keydown', (event) => {
            const links = list.querySelectorAll('a');
            if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
                event.preventDefault();
                if (!links.length) return;
                selected = (selected + (event.key === 'ArrowDown' ? 1 : -1) + links.length) % links.length;
                render();
                list.querySelectorAll('a')[selected].scrollIntoView({ block: 'nearest' });
            } else if (event.key === 'Enter' && links[selected]) {
                event.preventDefault();
                window.location.href = links[selected].href;
            }
        });
    }

    document.addEventListener('keydown', (event) => {
        const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName) || document.activeElement.isContentEditable;
        if ((event.key === 'k' || event.key === 'K') && (event.ctrlKey || event.metaKey)) {
            event.preventDefault();
            if (palette && palette.hidden) openPalette(); else closePalette();
        } else if (event.key === '/' && !typing && palette && palette.hidden) {
            event.preventDefault();
            openPalette();
        } else if (event.key === 'Escape') {
            if (palette && !palette.hidden) closePalette();
            else if (sidebar && !desktop.matches && !sidebar.classList.contains('-translate-x-full')) setOpen(false, true);
            document.querySelectorAll('details.menu[open]').forEach((menu) => { menu.open = false; });
        }
    });
})();
