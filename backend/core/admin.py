from django.contrib import admin

from .models import User


@admin.register(User)
class PrivateUserAdmin(admin.ModelAdmin):
    """The site owner sees who has an account and can remove one, nothing more.

    No password field (not even the hash), no classes, tasks or events:
    those models aren't registered in the admin at all.
    """

    list_display = ['id', 'username', 'email', 'full_name', 'date_joined', 'last_login', 'is_active']
    search_fields = ['username', 'email', 'full_name']
    ordering = ['-date_joined']
    fields = ['id', 'username', 'email', 'full_name', 'date_joined', 'last_login', 'is_active', 'is_staff']
    readonly_fields = ['id', 'username', 'email', 'full_name', 'date_joined', 'last_login']

    def has_add_permission(self, request):
        return False  # accounts are created by signing up

    def get_deleted_objects(self, objs, request):
        # Django's delete confirmation normally lists every related row by
        # name, which would show the student's task and class titles. Keep
        # the per-type counts ("Assignments: 12") but list only the accounts.
        _, counts, perms_needed, protected = super().get_deleted_objects(objs, request)
        return [str(user) for user in objs], counts, perms_needed, protected
