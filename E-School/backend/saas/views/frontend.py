"""Serves the built React app (dist/) with client-side routing fallback, for single-server deployments."""
import mimetypes

from django.conf import settings
from django.http import FileResponse, HttpResponse


def serve_frontend(request, path=''):
    root = settings.FRONTEND_DIST.resolve()
    target = (root / path).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        target = root / 'index.html'
    if not target.is_file():
        return HttpResponse('Frontend not built. Run `npm run build`, or use `npm run dev` for development.', status=404, content_type='text/plain')
    return FileResponse(target.open('rb'), content_type=mimetypes.guess_type(target.name)[0] or 'application/octet-stream')
