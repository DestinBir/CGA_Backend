function confirmDelete(clientId) {
    if (confirm('Êtes-vous sûr de vouloir supprimer ce client ?')) {
        const form = document.getElementById('deleteForm');
        if (!form) {
            return;
        }
        form.action = `/dashboard/clients/${clientId}/delete/`;
        form.submit();
    }
}

document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.js-delete-client').forEach(function (button) {
        button.addEventListener('click', function () {
            const clientId = this.dataset.clientId;
            if (clientId) {
                confirmDelete(clientId);
            }
        });
    });
});
