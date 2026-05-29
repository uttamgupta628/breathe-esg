from django.contrib import admin
from django.urls import path, include, re_path
from django.views.generic import TemplateView
from django.conf import settings
from django.conf.urls.static import static
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from core.views import BatchViewSet, EmissionRowViewSet, UploadView, DashboardView, me

router = DefaultRouter()
router.register('batches', BatchViewSet, basename='batch')
router.register('rows',    EmissionRowViewSet, basename='row')

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/token/',         TokenObtainPairView.as_view()),
    path('api/token/refresh/', TokenRefreshView.as_view()),
    path('api/me/',            me),
    path('api/upload/',        UploadView.as_view()),
    path('api/dashboard/',     DashboardView.as_view()),
    path('api/', include(router.urls)),
    # Serve React SPA for all other routes
    re_path(r'^(?!api/).*$', TemplateView.as_view(template_name='index.html')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
