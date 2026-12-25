class PrivatePagesMiddleware:
    """Headers Django does not set: browser features, and no copy of back-office pages on disk."""
    PRIVATE = ('/dashboard/', '/erp/', '/accounts/', '/finance/', '/clients/', '/projects/', '/my/')
    FEATURES = 'accelerometer=(), camera=(), geolocation=(), gyroscope=(), magnetometer=(), microphone=(), payment=(), usb=()'

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.headers.setdefault('Permissions-Policy', self.FEATURES)
        if request.path.startswith(self.PRIVATE):
            response.headers.setdefault('Cache-Control', 'private, no-store')
        return response
