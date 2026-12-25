from drf_spectacular.extensions import OpenApiAuthenticationExtension


class ApiKeyScheme(OpenApiAuthenticationExtension):
    target_class = 'apps.integrations.auth.ApiKeyAuthentication'
    name = 'ApiKey'

    def get_security_definition(self, auto_schema):
        return {'type': 'apiKey', 'in': 'header', 'name': 'Authorization', 'description': 'Valeur : `Api-Key <votre clé>`'}
