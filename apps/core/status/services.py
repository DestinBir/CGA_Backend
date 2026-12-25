"""
Status transition service with validation and side effects.
Handles complex business rules around status transitions.
"""

from .enums import get_allowed_transitions


class StatusTransitionService:
    """
    Service layer for status transitions with validation and side effects.
    Extensible for app-specific validation logic.
    """
    
    @staticmethod
    def can_transition(status_enum_class, current_status, next_status):
        """
        Check if a transition is allowed.
        
        Args:
            status_enum_class: ProjectStatus, InvoiceStatus, etc.
            current_status: Current status value
            next_status: Proposed next status
            
        Returns:
            tuple: (allowed: bool, reason: str)
        """
        if current_status == next_status:
            return True, "No change needed"
        
        allowed = get_allowed_transitions(status_enum_class, current_status)
        
        if next_status in allowed:
            return True, ""
        
        reason = f"Cannot transition from {current_status} to {next_status}. Allowed: {allowed}"
        return False, reason
    
    @staticmethod
    def validate_project_transition(project, new_status):
        """
        Project-specific validation for transitions.
        Can add business rules like "cannot mark as completed if has open tasks".
        
        Args:
            project: Project instance
            new_status: Target status
            
        Returns:
            tuple: (valid: bool, error_message: str)
        """
        from apps.projects.models import Project
        from .enums import ProjectStatus
        
        if new_status == ProjectStatus.COMPLETED:
            # Custom rule: project cannot be completed if has incomplete milestones
            incomplete_milestones = project.milestones.filter(completed=False).exists()
            if incomplete_milestones:
                return False, "Cannot complete project with incomplete milestones"
        
        if new_status == ProjectStatus.ARCHIVED:
            # Custom rule: only completed or cancelled projects can be archived
            if project.status not in [ProjectStatus.COMPLETED, ProjectStatus.CANCELLED]:
                return False, "Only completed or cancelled projects can be archived"
        
        return True, ""
    
    @staticmethod
    def validate_invoice_transition(invoice, new_status):
        """
        Invoice-specific validation for transitions.
        
        Args:
            invoice: Invoice instance
            new_status: Target status
            
        Returns:
            tuple: (valid: bool, error_message: str)
        """
        from .enums import InvoiceStatus
        
        if new_status == InvoiceStatus.PAID:
            # Custom rule: cannot mark as paid without amount
            if not invoice.amount or invoice.amount <= 0:
                return False, "Cannot mark invoice as paid without a valid amount"
        
        return True, ""


class ProjectStatusTransitionContext:
    """Helper for managing project status transitions with side effects"""
    
    def __init__(self, project):
        self.project = project
    
    def on_completed(self):
        """Side effects when project moves to COMPLETED"""
        # Example: close open milestones, trigger completion email, etc.
        from apps.projects.models import ProjectMilestone
        ProjectMilestone.objects.filter(
            project=self.project,
            completed=False
        ).update(completed=True, completed_date=timezone.now().date())
    
    def on_on_hold(self):
        """Side effects when project moves to ON_HOLD"""
        pass
    
    def on_cancelled(self):
        """Side effects when project is CANCELLED"""
        pass
