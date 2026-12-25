// Ask for confirmation before any destructive dashboard action.
// - Elements with data-confirm-message show that message on click.
// - Every form posting to a ".../delete/" URL is confirmed on submit,
//   unless the form or its submit button already carries a message.
(function () {
    // A checkbox with data-select-all="name" ticks every checkbox of that name in its form.
    document.addEventListener('change', function (event) {
        const name = event.target.getAttribute('data-select-all');
        if (name) {
            event.target.form.querySelectorAll('input[name="' + name + '"]').forEach(function (box) {
                box.checked = event.target.checked;
            });
        }
    });

    // data-submit: a filter that applies as soon as it changes. The policy forbids inline handlers.
    document.addEventListener('change', function (event) {
        const target = event.target.closest('[data-submit]');
        if (target) {
            (target.tagName === 'FORM' ? target : target.form).submit();
        }
    });
    document.addEventListener('focusin', function (event) {
        if (event.target.hasAttribute('data-select-on-focus')) {
            event.target.select();
        }
    });
    document.addEventListener('click', function (event) {
        if (event.target.closest('[data-print]')) {
            window.print();
        }
    });

    document.addEventListener('click', function (event) {
        const trigger = event.target.closest('[data-confirm-message]');
        if (!trigger || trigger.tagName === 'FORM') {
            return;
        }
        if (!window.confirm(trigger.getAttribute('data-confirm-message') || 'Confirmer cette action ?')) {
            event.preventDefault();
            event.stopPropagation();
        }
    });

    document.addEventListener('submit', function (event) {
        const form = event.target;
        if (!(form instanceof HTMLFormElement)) {
            return;
        }
        const submitter = event.submitter;
        if (submitter && submitter.hasAttribute('data-confirm-message')) {
            return; // already confirmed by the click handler
        }
        const formMessage = form.getAttribute('data-confirm-message');
        const action = form.getAttribute('action') || '';
        if (!formMessage && !/delete\/?(\?|$)/.test(action)) {
            return;
        }
        if (!window.confirm(formMessage || 'Cette suppression est définitive. Confirmer ?')) {
            event.preventDefault();
        }
    });
})();
