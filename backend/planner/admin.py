from django.contrib import admin

from django.db.models import Count
from django.db.models.functions import TruncDate

from .models import Achievement, BugReport, DemoVisit

# Only the badge catalog and bug reports are in the admin. Students' classes,
# tasks, events and XP are deliberately not registered, so the site owner
# can't browse them.
admin.site.register(Achievement)


@admin.register(BugReport)
class BugReportAdmin(admin.ModelAdmin):
    list_display = ['created_at', 'kind', 'would_use', 'short_message', 'contact_email', 'resolved']
    list_filter = ['kind', 'would_use', 'resolved']
    list_editable = ['resolved']
    readonly_fields = ['user', 'kind', 'would_use', 'contact_name', 'contact_email', 'message', 'page', 'created_at']

    @admin.display(description='Message')
    def short_message(self, report):
        return report.message[:80]


@admin.register(DemoVisit)
class DemoVisitAdmin(admin.ModelAdmin):
    """How many people clicked "Try the demo": the total is shown above the
    list, and the date filter narrows it to a day, week or month."""

    list_display = ['started_at']
    date_hierarchy = 'started_at'

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        by_day = (
            DemoVisit.objects.annotate(day=TruncDate('started_at')).values('day')
            .annotate(n=Count('id')).order_by('-day')[:14]
        )
        extra_context = {
            **(extra_context or {}),
            'title': f'Demos started: {DemoVisit.objects.count()} total, last 14 days: '
                     + ', '.join(f"{d['day']:%b %d} ({d['n']})" for d in by_day),
        }
        return super().changelist_view(request, extra_context)
