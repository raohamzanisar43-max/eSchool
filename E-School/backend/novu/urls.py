from django.conf import settings
from django.contrib import admin
from django.urls import path, re_path

from saas.urls import api_urlpatterns
from saas.views.frontend import serve_frontend

urlpatterns = [
    path('admin/', admin.site.urls),
    *api_urlpatterns,
]

if settings.SERVE_FRONTEND:
    urlpatterns.append(re_path(r'^(?!api/)(?P<path>.*)$', serve_frontend))


