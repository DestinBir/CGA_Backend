from django.contrib import messages
from django.shortcuts import redirect, render

from .forms import ContactForm, QuoteRequestForm
from .models import PortfolioItem, Service


def home(request):
    return render(
        request,
        'website/home.html',
        {
            'services': Service.objects.filter(is_active=True)[:6],
            'portfolio': PortfolioItem.objects.filter(is_active=True)[:8],
        },
    )


def services(request):
    return render(request, 'website/services.html', {'services': Service.objects.filter(is_active=True)})


def portfolio(request):
    return render(request, 'website/portfolio.html', {'items': PortfolioItem.objects.filter(is_active=True)})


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
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Message envoyé ! Nous vous répondrons rapidement.')
        return redirect('website:contact')
    return render(request, 'website/contact.html', {'form': form})
