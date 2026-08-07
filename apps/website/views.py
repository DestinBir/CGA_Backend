from django.contrib import messages
from django.shortcuts import redirect, render

from .forms import ContactForm, QuoteRequestForm
from .models import PortfolioItem, Service

TESTIMONIALS = [
    {
        'name': 'Maman Kamona',
        'role': 'Gérante, Boutique de vêtements',
        'text': 'Commandes de cartes de visite et de flyers livrées en avance, avec un rendu impeccable. Service très professionnel.',
    },
    {
        'name': 'Jean-Paul Mutombo',
        'role': 'Directeur, Agence de com.',
        'text': 'Ils ont imprimé nos banderoles grand format pour un événement à Lubumbashi. Qualité top et équipe à l’écoute.',
    },
    {
        'name': 'Grâce Ilunga',
        'role': 'Responsable marketing, ONG',
        'text': 'Des T-shirts personnalisés et des brochures magnifiques. Je recommande vivement pour toute votre communication imprimée.',
    },
]

DEFAULT_SERVICES = [
    {'name': 'Impression numérique', 'desc': 'Documents, flyers, affiches au rendu fidèle.', 'icon': 'printer'},
    {'name': 'Impression offset', 'desc': 'Tirage de masse de haute qualité pour catalogues et brochures.', 'icon': 'journal-richtext'},
    {'name': 'Grand format', 'desc': 'Banderoles, bâches et affiches de grande dimension.', 'icon': 'aspect-ratio'},
    {'name': 'Cartes de visite', 'desc': 'Des cartes élégantes qui marquent les esprits.', 'icon': 'card-text'},
    {'name': 'Roll-up & PLV', 'desc': 'Supports de communication pour vos salons et points de vente.', 'icon': 'easel'},
    {'name': 'T-shirts & textile', 'desc': 'Personnalisation de vêtements pour vos équipes et événements.', 'icon': 'palette'},
]

DEFAULT_PORTFOLIO = [
    {'title': 'Campagne grand format', 'category': 'Banderoles', 'icon': 'aspect-ratio'},
    {'title': 'Identité d’entreprise', 'category': 'Cartes & logos', 'icon': 'card-text'},
    {'title': 'Brochure annuelle', 'category': 'Offset', 'icon': 'journal-richtext'},
    {'title': 'Textile événementiel', 'category': 'T-shirts', 'icon': 'palette'},
]


def _one_page_context(request, form=None):
    return {
        'services': Service.objects.filter(is_active=True),
        'portfolio': PortfolioItem.objects.filter(is_active=True),
        'default_services': DEFAULT_SERVICES,
        'default_portfolio': DEFAULT_PORTFOLIO,
        'testimonials': TESTIMONIALS,
        'form': form or ContactForm(),
    }


def home(request):
    form = ContactForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, 'Message envoyé ! Nous vous répondrons rapidement.')
            return redirect('website:home#contact')
        return render(request, 'website/home.html', _one_page_context(request, form=form))
    return render(request, 'website/home.html', _one_page_context(request, form=form))


def services(request):
    return render(request, 'website/home.html', _one_page_context(request))


def portfolio(request):
    return render(request, 'website/home.html', _one_page_context(request))


def quote_request(request):
    form = QuoteRequestForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        quotation = form.save_quotation()
        messages.success(
            request,
            f'Merci {form.cleaned_data["name"]} ! Votre demande {quotation.number} a bien été enregistrée. '
            'Notre équipe vous contactera rapidement.',
        )
        return redirect('website:quote_request')
    return render(request, 'website/quote_request.html', {'form': form})


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            form.save()
            messages.success(request, 'Message envoyé ! Nous vous répondrons rapidement.')
            return redirect('website:home#contact')
        return render(request, 'website/home.html', _one_page_context(request, form=form))
    return render(request, 'website/home.html', _one_page_context(request, form=form))
