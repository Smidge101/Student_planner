from django.conf import settings
from django.http import FileResponse, HttpResponseNotFound


def frontend(request):
    """Serves the React app's index.html for every page address (/dashboard,
    /classes/3, ...). React Router then shows the right page."""
    index = settings.FRONTEND_DIST / 'index.html'
    if not index.exists():
        return HttpResponseNotFound(
            'The React app has not been built. In development, open http://localhost:5173 instead.',
            content_type='text/plain',
        )
    response = FileResponse(open(index, 'rb'), content_type='text/html')
    # Always fetch the newest index.html so users get new deploys right away.
    response['Cache-Control'] = 'no-cache'
    return response
