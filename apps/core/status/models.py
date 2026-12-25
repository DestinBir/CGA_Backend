"""
Status-related models and mixins.
StatusLog provides audit trail; HasStatusMixin adds status handling to any model.
"""

from django.db import models
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.dispatch import Signal
from django.utils import timezone

# Signals
status_changed = Signal()  # Emitted when status changes: sender, instance, old_status, new_status, actor, meta


class StatusLog(models.Model):
    """
    Audit trail for all status changes across the system.
    Generic model that tracks changes to any object with a status field.
    """
    
    # Generic relation to any model
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey('content_type', 'object_id')
    
    # Status transition details
    from_status = models.CharField(max_length=50)
    to_status = models.CharField(max_length=50)
    
    # Actor and metadata
    actor = models.ForeignKey(
        'accounts.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='status_transitions',
        help_text='User who triggered the transition'
    )
    
    reason = models.TextField(blank=True, help_text='Why the transition occurred')
    metadata = models.JSONField(default=dict, blank=True, help_text='Additional context (before/after values)')
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Status Log'
        verbose_name_plural = 'Status Logs'
        indexes = [
            models.Index(fields=['content_type', 'object_id', '-created_at']),
            models.Index(fields=['to_status', '-created_at']),
        ]
    
    def __str__(self):
        return f"{self.content_object} ({self.from_status} → {self.to_status})"


class HasStatusMixin(models.Model):
    """
    Mixin that adds status tracking to any model.
    Subclasses must define STATUS_CHOICES and optionally STATUS_ENUM.
    """
    
    status = models.CharField(max_length=50)
    status_updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        abstract = True
    
    def set_status(self, new_status, actor=None, reason='', metadata=None):
        """
        Transition to a new status with audit logging and signal emission.
        
        Args:
            new_status: New status value
            actor: User triggering the transition (optional)
            reason: Why the transition occurred
            metadata: Additional context dict
            
        Returns:
            bool: True if transition succeeded, False if not allowed
            
        Raises:
            ValueError: If new status is invalid or transition not allowed
        """
        from .enums import get_allowed_transitions
        
        if not hasattr(self, 'STATUS_ENUM'):
            raise ValueError(f"{self.__class__.__name__} must define STATUS_ENUM attribute")
        
        # Validate new status exists
        valid_choices = [choice[0] for choice in self.STATUS_ENUM.choices]
        if new_status not in valid_choices:
            raise ValueError(f"Invalid status: {new_status}")
        
        # Check if transition is allowed
        allowed = get_allowed_transitions(self.STATUS_ENUM, self.status)
        if new_status not in allowed and self.status != new_status:
            raise ValueError(
                f"Cannot transition from {self.status} to {new_status}. "
                f"Allowed: {allowed}"
            )
        
        old_status = self.status
        
        if old_status == new_status:
            return True  # No change needed
        
        # Perform transition
        self.status = new_status
        self.status_updated_at = timezone.now()
        self.save(update_fields=['status', 'status_updated_at'])
        
        # Log the transition
        status_log = StatusLog.objects.create(
            content_type=ContentType.objects.get_for_model(self),
            object_id=self.pk,
            from_status=old_status,
            to_status=new_status,
            actor=actor,
            reason=reason,
            metadata=metadata or {},
        )
        
        # Emit signal for downstream handlers (notifications, etc)
        status_changed.send(
            sender=self.__class__,
            instance=self,
            old_status=old_status,
            new_status=new_status,
            actor=actor,
            log=status_log,
        )
        
        return True
    
    def get_status_label(self):
        """Return human-readable status label"""
        return self.get_status_display() if hasattr(self, 'get_status_display') else self.status
