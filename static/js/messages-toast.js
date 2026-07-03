(function () {
    function removeToast(toast) {
        if (!toast || toast.classList.contains('is-leaving')) return;
        toast.classList.add('is-leaving');
        window.setTimeout(function () {
            toast.remove();
            var root = document.getElementById('toastRoot');
            if (root && !root.children.length) {
                root.remove();
            }
        }, 220);
    }

    function setupToast(toast) {
        var duration = 5200;
        if (toast.classList.contains('toast-error')) {
            duration = 7000;
        }
        toast.style.setProperty('--toast-duration', duration + 'ms');

        var closeBtn = toast.querySelector('[data-toast-close]');
        if (closeBtn) {
            closeBtn.addEventListener('click', function () {
                removeToast(toast);
            });
        }

        var timeoutId = window.setTimeout(function () {
            removeToast(toast);
        }, duration);

        function pauseTimer() {
            window.clearTimeout(timeoutId);
            toast.classList.add('is-paused');
        }

        function resumeTimer() {
            toast.classList.remove('is-paused');
            timeoutId = window.setTimeout(function () {
                removeToast(toast);
            }, 1800);
        }

        toast.addEventListener('mouseenter', pauseTimer);
        toast.addEventListener('focusin', pauseTimer);
        toast.addEventListener('mouseleave', resumeTimer);
        toast.addEventListener('focusout', resumeTimer);
    }

    document.addEventListener('DOMContentLoaded', function () {
        document.querySelectorAll('[data-toast]').forEach(setupToast);
    });
})();