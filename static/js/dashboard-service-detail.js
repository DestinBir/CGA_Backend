function previewCarouselImage(url, title) {
    const image = document.getElementById('carouselMainImg');
    const caption = document.getElementById('carouselCaption');
    const titleElement = document.getElementById('carouselTitle');

    if (image) {
        image.src = url;
    }

    if (caption && titleElement) {
        if (title) {
            titleElement.textContent = title;
            caption.style.display = 'block';
        } else {
            caption.style.display = 'none';
        }
    }
}

document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('.js-carousel-preview').forEach(function (preview) {
        preview.addEventListener('click', function () {
            previewCarouselImage(this.dataset.imageUrl || '', this.dataset.imageTitle || '');
        });
    });
});
