function markAllAsRead() {
    if (confirm('Marquer toutes les notifications comme lues ?')) {
        console.log('Mark all as read');
    }
}

document.addEventListener('DOMContentLoaded', function () {
    const markAllButton = document.getElementById('markAllAsReadBtn');
    if (markAllButton) {
        markAllButton.addEventListener('click', markAllAsRead);
    }
});
