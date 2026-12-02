(function () {
    function setupNavbar() {
        const nav = document.getElementById('main-nav');
        const mobileBtn = document.getElementById('mobileMenuBtn');
        const mobileMenu = document.getElementById('mobileMenu');

        if (nav) {
            const onScroll = () => {
                if (window.scrollY > 24) {
                    nav.classList.add('nav-scrolled');
                } else {
                    nav.classList.remove('nav-scrolled');
                }
            };
            window.addEventListener('scroll', onScroll, { passive: true });
            onScroll();
        }

        if (mobileBtn && mobileMenu) {
            let open = false;
            const setOpen = (nextOpen) => {
                open = nextOpen;
                mobileBtn.setAttribute('aria-expanded', String(open));
                mobileBtn.setAttribute('aria-label', open ? 'Fermer le menu' : 'Ouvrir le menu');
                mobileMenu.setAttribute('aria-hidden', String(!open));
                mobileMenu.inert = !open;
                mobileMenu.style.maxHeight = open ? `${mobileMenu.scrollHeight}px` : '0px';
            };

            mobileMenu.setAttribute('aria-hidden', 'true');

            mobileBtn.addEventListener('click', () => {
                setOpen(!open);
            });

            mobileMenu.querySelectorAll('a').forEach((link) => {
                link.addEventListener('click', () => setOpen(false));
            });

            document.addEventListener('keydown', (event) => {
                if (event.key === 'Escape' && open) {
                    setOpen(false);
                    mobileBtn.focus();
                }
            });
            window.matchMedia('(min-width: 1024px)').addEventListener('change', (event) => {
                if (event.matches && open) setOpen(false);
            });
        }

        const path = window.location.pathname;
        document.querySelectorAll('.nav-link-item').forEach((link) => {
            const href = link.getAttribute('href');
            if (!href) return;
            if ((href === '/' && path === '/') || (href !== '/' && path.startsWith(href))) {
                link.classList.add('text-cga-gold');
            }
        });
    }

    function setupScrollProgress() {
        const progress = document.getElementById('scrollProgress');
        if (!progress) return;
        const update = () => {
            const scrollTop = window.scrollY;
            const maxScroll = document.documentElement.scrollHeight - window.innerHeight;
            const pct = maxScroll > 0 ? (scrollTop / maxScroll) * 100 : 0;
            progress.style.width = `${Math.max(0, Math.min(100, pct))}%`;
        };
        window.addEventListener('scroll', update, { passive: true });
        update();
    }

    function setupReveal() {
        const elements = document.querySelectorAll('.reveal');
        if (!elements.length || !('IntersectionObserver' in window) ||
            window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
            elements.forEach((element) => element.classList.add('in-view'));
            return;
        }

        document.documentElement.classList.add('js-reveal');
        const observer = new IntersectionObserver((entries) => {
            entries.forEach((entry) => {
                if (entry.isIntersecting) {
                    entry.target.classList.add('in-view');
                    observer.unobserve(entry.target);
                }
            });
        }, { threshold: 0.15, rootMargin: '0px 0px -8% 0px' });

        elements.forEach((element) => observer.observe(element));
    }

    function setupDelays() {
        document.querySelectorAll('[data-delay]').forEach((element) => {
            const delay = element.getAttribute('data-delay');
            if (delay) {
                element.style.setProperty('--delay', delay);
            }
        });
    }

    function setupCountUp() {
        const counters = document.querySelectorAll('[data-count]');
        if (!counters.length || !('IntersectionObserver' in window)) return;

        const observer = new IntersectionObserver((entries) => {
            entries.forEach((entry) => {
                if (!entry.isIntersecting) return;
                const counter = entry.target;
                const target = Number(counter.getAttribute('data-count')) || 0;
                let current = 0;
                const increment = Math.max(1, Math.ceil(target / 40));

                const tick = () => {
                    current += increment;
                    if (current >= target) {
                        counter.textContent = String(target);
                        return;
                    }
                    counter.textContent = String(current);
                    requestAnimationFrame(tick);
                };

                requestAnimationFrame(tick);
                observer.unobserve(counter);
            });
        }, { threshold: 0.4 });

        counters.forEach((counter) => observer.observe(counter));
    }

    function setupRippleButtons() {
        document.querySelectorAll('.btn-ripple').forEach((button) => {
            button.addEventListener('click', (event) => {
                const rect = button.getBoundingClientRect();
                const size = Math.max(rect.width, rect.height);
                const ripple = document.createElement('span');
                ripple.className = 'btn-ripple-effect';
                ripple.style.width = `${size}px`;
                ripple.style.height = `${size}px`;
                ripple.style.left = `${event.clientX - rect.left - size / 2}px`;
                ripple.style.top = `${event.clientY - rect.top - size / 2}px`;
                const old = button.querySelector('.btn-ripple-effect');
                if (old) old.remove();
                button.appendChild(ripple);
            });
        });
    }

    function setupParallax() {
        const nodes = document.querySelectorAll('[data-parallax]');
        if (!nodes.length) return;

        const onScroll = () => {
            const y = window.scrollY;
            nodes.forEach((node) => {
                const factor = Number(node.getAttribute('data-parallax')) || 0.08;
                node.style.setProperty('--parallax-y', `${Math.max(-24, Math.min(24, y * factor * -0.1))}px`);
            });
        };

        window.addEventListener('scroll', onScroll, { passive: true });
        onScroll();
    }

    function setupActiveSections() {
        const sections = document.querySelectorAll('section');
        if (!sections.length || !('IntersectionObserver' in window)) return;

        const observer = new IntersectionObserver((entries) => {
            entries.forEach((entry) => {
                if (entry.isIntersecting) {
                    entry.target.classList.add('is-active-section');
                }
            });
        }, { threshold: 0.25 });

        sections.forEach((section) => observer.observe(section));
    }

    function setupHeroVideo() {
        document.querySelectorAll('.hero-video').forEach((video) => {
            video.playbackRate = 0.55;
            video.defaultPlaybackRate = 0.55;
        });
    }

    document.addEventListener('DOMContentLoaded', function () {
        setupDelays();
        setupNavbar();
        setupHeroVideo();
        setupScrollProgress();
        setupReveal();
        setupCountUp();
        setupRippleButtons();
        setupParallax();
        setupActiveSections();
    });
})();
