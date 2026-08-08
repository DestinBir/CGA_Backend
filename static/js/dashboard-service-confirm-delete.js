document.addEventListener('DOMContentLoaded', function () {
    const confirmInput = document.getElementById('confirm-name');
    const deleteBtn = document.getElementById('delete-btn');

    if (!confirmInput || !deleteBtn) {
        return;
    }

    const expectedName = confirmInput.dataset.expectedName || '';

    confirmInput.addEventListener('input', function () {
        const matches = this.value.trim() === expectedName;
        deleteBtn.disabled = !matches;

        if (matches) {
            deleteBtn.classList.remove('opacity-50', 'cursor-not-allowed');
            deleteBtn.classList.add('hover:shadow-xl');
        } else {
            deleteBtn.classList.add('opacity-50', 'cursor-not-allowed');
            deleteBtn.classList.remove('hover:shadow-xl');
        }
    });

    const form = deleteBtn.closest('form');
    if (!form) {
        return;
    }

    form.addEventListener('submit', function (event) {
        if (confirmInput.value.trim() !== expectedName) {
            event.preventDefault();
            alert('Le nom saisi ne correspond pas au nom du service.');
        }
    });
});
