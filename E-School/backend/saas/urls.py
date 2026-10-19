from .urls_registry import router
from .views import console, dashboard, portal, public, school  # noqa: F401  (registers routes)

api_urlpatterns = router.urls()
