from django.contrib import admin

from .models import Achievement, BugReport

# Only the badge catalog and bug reports are in the admin. Students' classes,
# tasks, events and XP are deliberately not registered, so the site owner
# can't browse them.
admin.site.register(Achievement)


@admin.register(BugReport)
class BugReportAdmin(admin.ModelAdmin):
    list_display = ['created_at', 'kind', 'short_message', 'contact_email', 'resolved']
    list_filter = ['kind', 'resolved']
    list_editable = ['resolved']
    readonly_fields = ['user', 'kind', 'contact_name', 'contact_email', 'message', 'page', 'created_at']

    @admin.display(description='Message')
    def short_message(self, report):
        return report.message[:80]
