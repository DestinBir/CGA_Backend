(() => {
    const main = document.getElementById('dashboardMain');
    if (!main || !main.dataset.suggestionUrl) return;

    const list = document.createElement('div');
    list.id = 'dashboard-suggestion-list';
    list.className = 'dashboard-suggestion-list';
    list.setAttribute('role', 'listbox');
    list.hidden = true;
    document.body.appendChild(list);

    let activeInput = null;
    let selectedIndex = -1;
    let timer;
    let pending;
    let generation = 0;

    function close() {
        list.hidden = true;
        list.replaceChildren();
        if (activeInput) {
            activeInput.setAttribute('aria-expanded', 'false');
            activeInput.removeAttribute('aria-activedescendant');
        }
        selectedIndex = -1;
    }

    function placeList(input) {
        const rect = input.getBoundingClientRect();
        const below = window.innerHeight - rect.bottom - 8;
        const above = rect.top - 8;
        const openAbove = below < 120 && above > below;
        const height = Math.max(0, Math.min(240, openAbove ? above : below));
        list.style.left = `${rect.left}px`;
        list.style.maxHeight = `${height}px`;
        list.style.top = openAbove ? `${rect.top - 4}px` : `${rect.bottom + 4}px`;
        list.style.transform = openAbove ? 'translateY(-100%)' : '';
        list.style.width = `${rect.width}px`;
    }

    function choose(index) {
        const option = list.children[index];
        if (!option || !activeInput) return;
        const input = activeInput;
        input.value = option.dataset.value;
        close();
        input.dispatchEvent(new Event('input', {bubbles: true}));
        input.dispatchEvent(new Event('change', {bubbles: true}));
        clearTimeout(timer);
        input.focus();
    }

    function highlight(index) {
        const options = Array.from(list.children);
        if (!options.length) return;
        selectedIndex = (index + options.length) % options.length;
        options.forEach((option, i) => option.setAttribute('aria-selected', String(i === selectedIndex)));
        activeInput.setAttribute('aria-activedescendant', options[selectedIndex].id);
        options[selectedIndex].scrollIntoView({block: 'nearest'});
    }

    async function search(input, generationAtSearch) {
        const csrf = input.closest('form')?.querySelector('[name=csrfmiddlewaretoken]')?.value;
        if (!csrf) return;
        pending = new AbortController();
        const body = new URLSearchParams({token: input.dataset.suggestionToken, q: input.value});
        try {
            const response = await fetch(main.dataset.suggestionUrl, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {'X-CSRFToken': csrf},
                body,
                signal: pending.signal,
            });
            if (!response.ok) throw new Error(`Suggestions : HTTP ${response.status}`);
            const data = await response.json();
            if (generation !== generationAtSearch || document.activeElement !== input) return;
            close();
            if (!data.suggestions.length) return;
            activeInput = input;
            data.suggestions.forEach((value, index) => {
                const option = document.createElement('div');
                option.id = `dashboard-suggestion-${index}`;
                option.className = 'dashboard-suggestion-option';
                option.setAttribute('role', 'option');
                option.setAttribute('aria-selected', 'false');
                option.dataset.value = value;
                option.textContent = value;
                option.addEventListener('mousedown', event => event.preventDefault());
                option.addEventListener('click', () => choose(index));
                list.appendChild(option);
            });
            placeList(input);
            list.hidden = false;
            input.setAttribute('aria-expanded', 'true');
        } catch (error) {
            if (error.name !== 'AbortError') console.warn('Impossible de charger les suggestions.', error);
        }
    }

    main.addEventListener('input', event => {
        const input = event.target;
        if (!input.matches('[data-suggestion-token]')) return;
        generation += 1;
        clearTimeout(timer);
        if (pending) pending.abort();
        close();
        activeInput = input;
        input.setAttribute('role', 'combobox');
        input.setAttribute('aria-autocomplete', 'list');
        input.setAttribute('aria-controls', list.id);
        input.setAttribute('aria-expanded', 'false');
        if (input.value.trim().length >= 2) {
            const currentGeneration = generation;
            timer = setTimeout(() => search(input, currentGeneration), 250);
        }
    });

    main.addEventListener('keydown', event => {
        if (event.target !== activeInput || list.hidden) return;
        if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
            event.preventDefault();
            highlight(selectedIndex + (event.key === 'ArrowDown' ? 1 : -1));
        } else if (event.key === 'Enter' && selectedIndex >= 0) {
            event.preventDefault();
            choose(selectedIndex);
        } else if (event.key === 'Escape') {
            event.preventDefault();
            event.stopPropagation();
            close();
        }
    });
    document.addEventListener('focusin', event => {
        if (event.target !== activeInput && !list.contains(event.target)) {
            generation += 1;
            clearTimeout(timer);
            if (pending) pending.abort();
            close();
        }
    });
    window.addEventListener('resize', () => { if (!list.hidden) placeList(activeInput); });
    window.addEventListener('scroll', () => { if (!list.hidden) placeList(activeInput); }, true);
})();
