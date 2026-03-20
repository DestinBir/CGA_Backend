function getCsrfToken() {
    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    return csrfMeta ? csrfMeta.getAttribute('content') : '';
}

function resolveAlert(alertId) {
    if (!confirm('Marquer cette alerte comme résolue ?')) {
        return;
    }

    const endpointTemplate = window.resolveAlertEndpointTemplate || '/dashboard/ai/alerts/__ID__/resolve/';
    const endpoint = endpointTemplate.replace('__ID__', String(alertId));

    fetch(endpoint, {
        method: 'POST',
        headers: {
            'X-CSRFToken': getCsrfToken(),
            'Content-Type': 'application/json'
        }
    })
        .then(response => response.json())
        .then(data => {
            if (data && data.success) {
                window.location.reload();
            }
        });
}

document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.js-resolve-alert').forEach(function (button) {
        button.addEventListener('click', function () {
            const alertId = this.dataset.alertId;
            if (alertId) {
                resolveAlert(alertId);
            }
        });
    });
});
