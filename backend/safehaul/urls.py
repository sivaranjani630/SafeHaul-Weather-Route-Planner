from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.urls import include, path, re_path


def spa(request, *args, **kwargs):
    """Serve the built React app for every non-API route."""
    index = settings.FRONTEND_DIST / "index.html"
    if index.exists():
        return HttpResponse(index.read_text(encoding="utf-8"), content_type="text/html")
    return JsonResponse(
        {"detail": "Frontend build not found. In development run `npm run dev` in /frontend (port 5173)."}
    )


urlpatterns = [
    path("api/", include("planner.urls")),
    re_path(r"^(?!api/|static/).*$", spa),
]
