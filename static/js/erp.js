/* Board drag-and-drop, HTMX feedback. No framework: Django renders everything. */
(function () {
  'use strict';
  const csrf = () => { try { return JSON.parse(document.body.getAttribute('hx-headers') || '{}')['X-CSRFToken'] || ''; } catch (e) { return ''; } };

  function toast(message, isError) {
    let host = document.getElementById('erp-toasts');
    if (!host) {
      host = document.createElement('div');
      host.id = 'erp-toasts';
      host.setAttribute('role', 'status');
      host.setAttribute('aria-live', 'polite');
      host.className = 'fixed bottom-5 right-5 z-50 grid gap-2';
      document.body.appendChild(host);
    }
    const item = document.createElement('div');
    item.className = `card px-4 py-3 text-sm font-semibold ${isError ? 'text-red-600' : 'text-slate-900'}`;
    item.textContent = message;
    host.appendChild(item);
    setTimeout(() => item.remove(), 4500);
  }

  function refreshCounts(board) {
    board.querySelectorAll('[data-column]').forEach((column) => {
      column.querySelector('[data-count-label]').textContent = column.querySelectorAll('.board-card').length;
    });
  }

  async function move(card, target) {
    const origin = card.closest('[data-column]');
    const select = card.querySelector('[data-move]');
    const board = card.closest('[data-board]');
    if (!target || target === origin) return;
    target.querySelector('.board-cards').prepend(card);
    if (select) select.value = target.dataset.column;
    refreshCounts(board);
    let message = 'Connexion interrompue. Réessayez.';
    try {
      const response = await fetch(card.dataset.moveUrl, {
        method: 'POST', credentials: 'same-origin',
        headers: { 'X-CSRFToken': csrf(), 'Content-Type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({ value: target.dataset.column }),
      });
      if (response.ok) { toast('Déplacement enregistré'); return; }
      message = response.status === 409 ? await response.text() : "Vous n'êtes pas autorisé à déplacer cette carte.";
    } catch (error) { /* fall through to rollback */ }
    origin.querySelector('.board-cards').prepend(card);
    if (select) select.value = origin.dataset.column;
    refreshCounts(board);
    toast(message, true);
  }

  document.querySelectorAll('[data-board][data-movable]').forEach((board) => {
    let dragged = null;
    board.addEventListener('dragstart', (event) => {
      dragged = event.target.closest('.board-card');
      if (dragged) { dragged.classList.add('is-dragging'); event.dataTransfer.effectAllowed = 'move'; }
    });
    board.addEventListener('dragend', () => {
      if (dragged) dragged.classList.remove('is-dragging');
      board.querySelectorAll('.is-over').forEach((el) => el.classList.remove('is-over'));
      dragged = null;
    });
    board.addEventListener('dragover', (event) => {
      const column = event.target.closest('[data-column]');
      if (!dragged || !column) return;
      event.preventDefault();
      board.querySelectorAll('.is-over').forEach((el) => el !== column && el.classList.remove('is-over'));
      column.classList.add('is-over');
    });
    board.addEventListener('drop', (event) => {
      const column = event.target.closest('[data-column]');
      if (!dragged || !column) return;
      event.preventDefault();
      move(dragged, column);
    });
    board.addEventListener('change', (event) => {
      if (!event.target.matches('[data-move]')) return;
      const card = event.target.closest('.board-card');
      const column = Array.from(board.querySelectorAll('[data-column]')).find((el) => el.dataset.column === event.target.value);
      move(card, column);
    });
  });

  document.body.addEventListener('htmx:responseError', () => toast('La mise à jour a échoué. Rechargez la page.', true));
  document.body.addEventListener('htmx:sendError', () => toast('Connexion interrompue. Réessayez.', true));
  window.cgaToast = toast;

  document.addEventListener('click', (event) => {
    const button = event.target.closest('[data-add-row]');
    if (!button) return;
    const rows = button.closest('[data-rows]');
    const total = rows.querySelector('[name$="-TOTAL_FORMS"]');
    const html = rows.querySelector('[data-row-template]').innerHTML.replace(/__prefix__/g, total.value);
    rows.querySelector('[data-row-body]').insertAdjacentHTML('beforeend', html);
    total.value = Number(total.value) + 1;
    rows.querySelector('[data-row-body] tr:last-child select, [data-row-body] tr:last-child input').focus();
  });
})();
