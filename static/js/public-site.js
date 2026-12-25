/* Public site behaviour: navigation, theme, scroll motion, growth field. No dependencies. */
(function () {
    'use strict';
    const root = document.documentElement;
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const all = (selector, scope) => Array.from((scope || document).querySelectorAll(selector));

    function navigation() {
        const nav = document.getElementById('main-nav');
        if (!nav) return;
        const bar = document.getElementById('scrollProgress');
        let queued = false;
        const onScroll = () => {
            queued = false;
            nav.classList.toggle('is-solid', window.scrollY > 24);
            if (bar) {
                const max = root.scrollHeight - window.innerHeight;
                bar.style.transform = `scaleX(${max > 200 ? Math.min(1, window.scrollY / max) : 0})`;
            }
        };
        window.addEventListener('scroll', () => { if (!queued) { queued = true; requestAnimationFrame(onScroll); } }, { passive: true });
        onScroll();

        const triggers = all('[data-menu]', nav);
        const menuOf = (trigger) => document.getElementById(trigger.getAttribute('aria-controls'));
        const set = (trigger, open) => {
            trigger.setAttribute('aria-expanded', String(open));
            menuOf(trigger).classList.toggle('is-on', open);
        };
        const closeAll = (except) => triggers.forEach((t) => { if (t !== except) set(t, false); });
        const hover = window.matchMedia('(hover: hover)').matches;
        triggers.forEach((trigger) => {
            const group = trigger.parentElement;
            trigger.addEventListener('click', (event) => {
                /* event.detail is 0 for the keyboard: hovering already opened it for a mouse */
                const open = hover && event.detail ? true : trigger.getAttribute('aria-expanded') !== 'true';
                closeAll(trigger); set(trigger, open);
            });
            if (hover) {
                let timer;
                group.addEventListener('pointerenter', () => { clearTimeout(timer); closeAll(trigger); set(trigger, true); });
                group.addEventListener('pointerleave', () => { timer = setTimeout(() => set(trigger, false), 160); });
            }
            group.addEventListener('focusout', (event) => { if (!group.contains(event.relatedTarget)) set(trigger, false); });
            group.addEventListener('keydown', (event) => {
                if (event.key === 'Escape' && trigger.getAttribute('aria-expanded') === 'true') { set(trigger, false); trigger.focus(); }
            });
        });
        document.addEventListener('click', (event) => { if (!nav.contains(event.target)) closeAll(); });

        const burger = document.getElementById('mobileMenuBtn');
        const sheet = document.getElementById('mobileMenu');
        if (burger && sheet) {
            const toggle = (open) => {
                nav.classList.toggle('is-open', open);
                burger.setAttribute('aria-expanded', String(open));
                burger.setAttribute('aria-label', open ? 'Fermer le menu' : 'Ouvrir le menu');
                burger.firstElementChild.className = open ? 'fa-solid fa-xmark' : 'fa-solid fa-bars';
                sheet.inert = !open;
                sheet.setAttribute('aria-hidden', String(!open));
                document.body.style.overflow = open ? 'hidden' : '';
            };
            burger.addEventListener('click', () => toggle(!nav.classList.contains('is-open')));
            all('a', sheet).forEach((a) => a.addEventListener('click', () => toggle(false)));
            document.addEventListener('keydown', (event) => {
                if (event.key === 'Escape' && nav.classList.contains('is-open')) { toggle(false); burger.focus(); }
            });
            window.matchMedia('(min-width: 1100px)').addEventListener('change', (event) => { if (event.matches) toggle(false); });
        }

        const path = window.location.pathname;
        all('[data-nav]', nav).forEach((link) => {
            if (link.dataset.nav.split(' ').some((prefix) => path.startsWith(prefix))) link.setAttribute('aria-current', 'page');
        });
    }

    function theme() {
        all('[data-theme-toggle]').forEach((button) => {
            const paint = () => {
                const dark = root.classList.contains('dark');
                button.setAttribute('aria-label', dark ? 'Passer en thème clair' : 'Passer en thème sombre');
                button.firstElementChild.className = dark ? 'fa-solid fa-sun' : 'fa-solid fa-moon';
            };
            button.addEventListener('click', () => {
                const dark = root.classList.toggle('dark');
                try { localStorage.setItem('cga-public-theme', dark ? 'dark' : 'light'); } catch (error) { /* private mode */ }
                paint();
            });
            paint();
        });
    }

    function reveal() {
        const items = all('.reveal, .reveal-clip');
        all('[data-delay]').forEach((el) => {
            const value = el.dataset.delay;
            el.style.setProperty('--delay', /^\d+$/.test(value) ? `${value}ms` : value);
        });
        all('[data-stagger]').forEach((group) => Array.from(group.children).forEach((child, i) => child.style.setProperty('--delay', `${Math.min(i, 6) * 70}ms`)));
        if (still || !('IntersectionObserver' in window)) return;
        root.classList.add('js-motion');
        const watcher = new IntersectionObserver((entries) => entries.forEach((entry) => {
            if (!entry.isIntersecting && entry.boundingClientRect.top > 0) return;
            entry.target.classList.add('in-view');
            watcher.unobserve(entry.target);
        }), { threshold: 0, rootMargin: '0px 0px -8% 0px' });
        items.forEach((el) => watcher.observe(el));
    }

    function counters() {
        const items = all('[data-count]');
        if (still || !items.length || !('IntersectionObserver' in window)) return;
        const watcher = new IntersectionObserver((entries) => entries.forEach((entry) => {
            if (!entry.isIntersecting) return;
            watcher.unobserve(entry.target);
            const goal = Number(entry.target.dataset.count) || 0;
            const start = performance.now();
            const step = (now) => {
                const t = Math.min(1, (now - start) / 1100);
                entry.target.textContent = String(Math.round(goal * (1 - Math.pow(1 - t, 3))));
                if (t < 1) requestAnimationFrame(step);
            };
            requestAnimationFrame(step);
        }), { threshold: 0.5 });
        items.forEach((el) => watcher.observe(el));
    }

    function poles() {
        const stage = document.querySelector('.poles-stage');
        if (!stage) return;
        const show = (slug) => all('img', stage).forEach((img) => img.classList.toggle('is-on', img.dataset.pole === slug));
        all('[data-pole-row]').forEach((row) => ['pointerenter', 'focusin'].forEach((type) => row.addEventListener(type, () => show(row.dataset.poleRow))));
    }

    function rails() {
        all('[data-rail]').forEach((section) => {
            const rail = section.querySelector('.rail');
            const [prev, next] = [section.querySelector('[data-prev]'), section.querySelector('[data-next]')];
            if (!rail || !prev || !next) return;
            const sync = () => {
                prev.disabled = rail.scrollLeft < 8;
                next.disabled = rail.scrollLeft + rail.clientWidth > rail.scrollWidth - 8;
                prev.parentElement.hidden = rail.scrollWidth <= rail.clientWidth + 8;
            };
            const move = (way) => rail.scrollBy({ left: way * (rail.firstElementChild.offsetWidth + 24), behavior: still ? 'auto' : 'smooth' });
            prev.addEventListener('click', () => move(-1));
            next.addEventListener('click', () => move(1));
            rail.addEventListener('scroll', sync, { passive: true });
            window.addEventListener('resize', sync);
            sync();
        });
    }

    /* Growth field: small squares, like the one in the logo, fill in under a rising
       curve. The front edge is gold; the pointer lifts the squares around it. */
    function growth(canvas) {
        const ctx = canvas.getContext('2d');
        const strong = canvas.dataset.growth === 'hero';
        const box = canvas.parentElement;
        let cols, rows, cell, seed, width, height, frame = 0, visible = true, last = 0;
        const born = performance.now();
        const pointer = { x: -1, y: -1, power: 0 };

        function resize() {
            const ratio = Math.min(window.devicePixelRatio || 1, 1.5);
            width = box.clientWidth; height = box.clientHeight;
            canvas.width = width * ratio; canvas.height = height * ratio;
            ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
            cell = width < 700 ? 18 : 24;
            cols = Math.ceil(width / cell); rows = Math.ceil(height / cell);
            seed = Float32Array.from({ length: cols * rows }, () => Math.random());
            draw(performance.now());
        }

        function draw(now) {
            const age = still ? 1 : Math.min(1, (now - born) / 2600);
            const grown = 1 - Math.pow(1 - age, 3);
            const time = still ? 0 : now / 1000;
            const narrow = width < 700;
            ctx.clearRect(0, 0, width, height);
            for (let x = 0; x < cols; x++) {
                const at = x / cols;
                /* flat under the text, steep on the right */
                let level = strong ? 0.06 + (narrow ? 0.3 : 0.86) * Math.pow(at, narrow ? 3 : 2.6) : 0.05 + (narrow ? 0.24 : 0.8) * Math.pow(at, 4.6);
                level *= grown;
                level += Math.sin(time * 0.5 + x * 0.35) * 0.012;
                if (pointer.power > 0.01) {
                    const gap = (x * cell - pointer.x) / 150;
                    level += Math.exp(-gap * gap) * 0.1 * pointer.power;
                }
                const top = rows - level * rows;
                for (let y = Math.max(0, Math.floor(top)); y < rows; y++) {
                    const noise = seed[x * rows + y];
                    const depth = (y - top) / rows;
                    const pulse = 0.5 + 0.5 * Math.sin(time * (0.4 + noise) + noise * 6.28);
                    if (depth < 1.1 / rows) {
                        ctx.fillStyle = `rgba(219,174,39,${(strong ? 0.95 : 0.8) * Math.min(1, at * 1.6 + 0.12)})`;
                    } else {
                        if (noise < 0.16) continue;
                        const alpha = Math.max(0.025, 0.3 - depth * 0.62) * (0.35 + 0.65 * pulse) * Math.min(1, at * 1.4 + 0.1);
                        ctx.fillStyle = noise > 0.93 ? `rgba(219,174,39,${alpha * 1.7})` : `rgba(255,255,255,${alpha * (strong ? 0.8 : 0.6)})`;
                    }
                    ctx.fillRect(x * cell, y * cell, cell - 4, cell - 4);
                }
            }
        }

        function loop(now) {
            frame = 0;
            if (!visible || document.hidden) return;
            if (now - last > 40) { last = now; pointer.power *= 0.95; draw(now); }
            frame = requestAnimationFrame(loop);
        }
        const wake = () => { if (!still && !frame && visible && !document.hidden) frame = requestAnimationFrame(loop); };

        new ResizeObserver(resize).observe(box);
        resize();
        if (still) return;
        box.addEventListener('pointermove', (event) => {
            const rect = canvas.getBoundingClientRect();
            pointer.x = event.clientX - rect.left; pointer.power = 1;
        }, { passive: true });
        new IntersectionObserver((entries) => { visible = entries[0].isIntersecting; wake(); }).observe(canvas);
        document.addEventListener('visibilitychange', wake);
        wake();
    }

    function forms() {
        /* A second click must not send the form twice */
        all('form[method="post"]').forEach((form) => form.addEventListener('submit', () => {
            const button = form.querySelector('button:not([type="button"])');
            if (button) setTimeout(() => { button.disabled = true; button.style.opacity = '.6'; }, 0);
        }));
        window.addEventListener('pageshow', (event) => {
            if (event.persisted) all('form button:disabled').forEach((b) => { b.disabled = false; b.style.opacity = ''; });
        });
        all('select[data-submit]').forEach((select) => select.addEventListener('change', () => select.form.requestSubmit()));
    }

    function start() {
        [navigation, theme, reveal, counters, poles, rails, forms].forEach((fn) => fn());
        all('canvas[data-growth]').forEach(growth);
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
