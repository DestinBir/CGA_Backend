from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
import json

class PredictionModel(models.Model):
    """
    Modèles de prédiction IA
    """
    MODEL_TYPE = [
        ('revenue_forecast', 'Prévision de revenus'),
        ('risk_detection', 'Détection de risques'),
        ('performance_analysis', 'Analyse de performance'),
        ('client_churn', 'Prédiction de départ client'),
    ]
    
    name = models.CharField(max_length=200)
    model_type = models.CharField(max_length=50, choices=MODEL_TYPE)
    description = models.TextField()
    version = models.CharField(max_length=20)
    is_active = models.BooleanField(default=True)
    accuracy = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True, help_text='Précision en %')
    created_at = models.DateTimeField(auto_now_add=True)
    last_trained = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        verbose_name = _('Modèle de prédiction')
        verbose_name_plural = _('Modèles de prédiction')
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} (v{self.version})"


class AIAnalysis(models.Model):
    """
    Résultats d'analyses IA
    """
    model = models.ForeignKey(PredictionModel, on_delete=models.CASCADE, related_name='analyses')
    target_type = models.CharField(max_length=50, help_text='Type d\'objet analysé (project, client, etc.)')
    target_id = models.IntegerField(help_text='ID de l\'objet analysé')
    
    prediction = models.TextField(help_text='Résultat de la prédiction (JSON)')
    confidence = models.DecimalField(max_digits=5, decimal_places=2, help_text='Confiance en %')
    recommendation = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    analyzed_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True)
    
    class Meta:
        verbose_name = _('Analyse IA')
        verbose_name_plural = _('Analyses IA')
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.model.name} - {self.target_type} #{self.target_id}"
    
    def get_prediction_data(self):
        """Parse JSON prediction"""
        try:
            return json.loads(self.prediction)
        except:
            return {}


class RiskAlert(models.Model):
    """
    Alertes de risques détectées par l'IA
    """
    SEVERITY_CHOICES = [
        ('low', 'Faible'),
        ('medium', 'Moyen'),
        ('high', 'Élevé'),
        ('critical', 'Critique'),
    ]
    
    project = models.ForeignKey('projects.Project', on_delete=models.CASCADE, related_name='risk_alerts', null=True, blank=True)
    client = models.ForeignKey('clients.Client', on_delete=models.CASCADE, related_name='risk_alerts', null=True, blank=True)
    
    title = models.CharField(max_length=200)
    description = models.TextField()
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES)
    risk_score = models.DecimalField(max_digits=5, decimal_places=2, help_text='Score de risque (0-100)')
    
    is_resolved = models.BooleanField(default=False)
    resolution_notes = models.TextField(blank=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='resolved_risks')
    
    created_at = models.DateTimeField(auto_now_add=True)
    detected_by_model = models.ForeignKey(PredictionModel, on_delete=models.SET_NULL, null=True)
    
    class Meta:
        verbose_name = _('Alerte de risque')
        verbose_name_plural = _('Alertes de risque')
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.get_severity_display()} - {self.title}"
