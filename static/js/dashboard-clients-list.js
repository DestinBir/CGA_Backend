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
