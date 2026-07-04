from django.contrib import admin
from .models import Conversation, DashboardWidget, Message, Notification, ActivityLog, TeamReportHistory

@admin.register(DashboardWidget)
class DashboardWidgetAdmin(admin.ModelAdmin):
    list_display = ['user', 'widget_type', 'order', 'is_visible']
    list_filter = ['is_visible', 'widget_type']

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['user', 'title', 'notification_type', 'is_read', 'created_at']
    list_filter = ['notification_type', 'is_read', 'created_at']
    search_fields = ['title', 'message', 'user__username']
    date_hierarchy = 'created_at'

@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ['user', 'action', 'ip_address', 'timestamp']
    list_filter = ['action', 'timestamp']
    search_fields = ['user__username', 'action', 'description']
    date_hierarchy = 'timestamp'
    readonly_fields = ['timestamp']


@admin.register(TeamReportHistory)
class TeamReportHistoryAdmin(admin.ModelAdmin):
    list_display = ['title', 'report_type', 'recipient_count', 'sent_count', 'failed_count', 'reviewed_at', 'created_at']
    list_filter = ['report_type', 'reviewed_at', 'created_at']
    search_fields = ['title', 'payload']
    date_hierarchy = 'created_at'
    readonly_fields = ['created_at', 'updated_at', 'sent_at']


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ['subject', 'created_at', 'updated_at']
    filter_horizontal = ['participants']
    date_hierarchy = 'created_at'


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ['conversation', 'sender', 'created_at', 'is_read']
    list_filter = ['is_read', 'created_at']
    search_fields = ['body', 'sender__username']
    date_hierarchy = 'created_at'
