from django.contrib import admin
from django.urls import include, path, re_path

from .views import frontend

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('core.urls')),
    path('api/', include('planner.urls')),
    # Everything else is a page of the React app.
    re_path(r'^(?!api/|admin/|static/).*$', frontend, name='frontend'),
]
