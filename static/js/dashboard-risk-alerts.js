function filterAlerts(level) {
    console.log('Filter by:', level);
}

document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.js-filter-alert').forEach(function (button) {
        button.addEventListener('click', function () {
            const level = this.dataset.filterLevel || '';
            filterAlerts(level);
        });
    });
});
