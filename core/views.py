from rest_framework import viewsets, status, filters
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.utils import timezone
from django.db.models import Sum, Count, Q
from django.contrib.auth.models import User
from django_filters.rest_framework import DjangoFilterBackend

from .models import Tenant, UserProfile, IngestionBatch, EmissionRow, ParseError
from .serializers import (
    UserSerializer, IngestionBatchSerializer, EmissionRowSerializer, ParseErrorSerializer
)
from .parsers import parse_sap, parse_utility, parse_travel

PARSERS = {
    'sap_flat_file': parse_sap,
    'utility_csv':   parse_utility,
    'travel_csv':    parse_travel,
}


def get_tenant(user):
    try:
        return user.profile.tenant
    except Exception:
        return None


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def me(request):
    return Response(UserSerializer(request.user).data)


class UploadView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        source_type = request.data.get('source_type', '')
        file_obj    = request.FILES.get('file')

        if not file_obj:
            return Response({'error': 'No file provided'}, status=400)
        if source_type not in PARSERS:
            return Response({'error': f'Unknown source_type: {source_type!r}'}, status=400)

        tenant = get_tenant(request.user)
        if not tenant:
            return Response({'error': 'User has no tenant assigned'}, status=400)

        content = file_obj.read()
        rows_data, errors_data = PARSERS[source_type](content, file_obj.name)

        batch = IngestionBatch.objects.create(
            tenant=tenant, source_type=source_type,
            uploaded_by=request.user, original_filename=file_obj.name,
            row_count=len(rows_data), error_count=len(errors_data),
        )

        EmissionRow.objects.bulk_create([
            EmissionRow(
                tenant=tenant, batch=batch,
                scope=rd['scope'], category=rd['category'], subcategory=rd.get('subcategory',''),
                activity_value=rd['activity_value'], activity_unit=rd['activity_unit'],
                activity_unit_original=rd.get('activity_unit_original',''),
                emission_factor=rd.get('emission_factor'),
                emission_factor_unit=rd.get('emission_factor_unit',''),
                emission_factor_source=rd.get('emission_factor_source',''),
                co2e_kg=rd.get('co2e_kg'),
                period_start=rd['period_start'], period_end=rd['period_end'],
                location=rd.get('location',''), source_ref=rd.get('source_ref',''),
                raw_data=rd.get('raw_data',{}),
                flag_reason=rd.get('flag_reason',''), status=rd.get('status','pending'),
            )
            for rd in rows_data
        ])

        ParseError.objects.bulk_create([
            ParseError(batch=batch, row_number=e.get('row_number'),
                       raw_data=e.get('raw_data',''), error_message=e.get('error_message',''))
            for e in errors_data
        ])

        return Response({
            'batch_id': str(batch.id),
            'source_type': source_type,
            'rows_ingested': len(rows_data),
            'errors': len(errors_data),
        }, status=201)


class BatchViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = IngestionBatchSerializer
    filter_backends  = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['source_type', 'status']
    ordering_fields  = ['uploaded_at', 'row_count']

    def get_queryset(self):
        t = get_tenant(self.request.user)
        return IngestionBatch.objects.filter(tenant=t) if t else IngestionBatch.objects.none()

    @action(detail=True, methods=['get'])
    def errors(self, request, pk=None):
        batch = self.get_object()
        return Response(ParseErrorSerializer(batch.parse_errors.all(), many=True).data)


class EmissionRowViewSet(viewsets.ModelViewSet):
    serializer_class = EmissionRowSerializer
    filter_backends  = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['scope', 'category', 'status', 'batch']
    search_fields    = ['source_ref', 'location', 'subcategory', 'flag_reason']
    ordering_fields  = ['period_start', 'co2e_kg', 'created_at', 'activity_value']

    def get_queryset(self):
        t = get_tenant(self.request.user)
        return (EmissionRow.objects.filter(tenant=t)
                .select_related('reviewed_by','edited_by','batch')
                if t else EmissionRow.objects.none())

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        row = self.get_object()
        if row.status == 'approved':
            return Response({'error': 'Already approved'}, status=400)
        row.status = 'approved'
        row.reviewed_by = request.user
        row.reviewed_at = timezone.now()
        row.review_note = request.data.get('note', '')
        row.save(update_fields=['status','reviewed_by','reviewed_at','review_note'])
        return Response(EmissionRowSerializer(row).data)

    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        row = self.get_object()
        if row.status == 'approved':
            return Response({'error': 'Row is approved and locked'}, status=400)
        row.status = 'rejected'
        row.reviewed_by = request.user
        row.reviewed_at = timezone.now()
        row.review_note = request.data.get('note', '')
        row.save(update_fields=['status','reviewed_by','reviewed_at','review_note'])
        return Response(EmissionRowSerializer(row).data)

    @action(detail=True, methods=['post'])
    def flag(self, request, pk=None):
        row = self.get_object()
        if row.status == 'approved':
            return Response({'error': 'Row is approved and locked'}, status=400)
        row.status = 'flagged'
        row.flag_reason = request.data.get('reason', '')
        row.save(update_fields=['status','flag_reason'])
        return Response(EmissionRowSerializer(row).data)

    @action(detail=False, methods=['post'])
    def bulk_approve(self, request):
        ids = request.data.get('ids', [])
        t   = get_tenant(request.user)
        qs  = EmissionRow.objects.filter(id__in=ids, tenant=t, status__in=['pending','flagged'])
        count = qs.count()
        qs.update(status='approved', reviewed_by=request.user, reviewed_at=timezone.now())
        return Response({'approved': count})

    @action(detail=False, methods=['post'])
    def bulk_reject(self, request):
        ids = request.data.get('ids', [])
        t   = get_tenant(request.user)
        qs  = EmissionRow.objects.filter(id__in=ids, tenant=t, status__in=['pending','flagged'])
        count = qs.count()
        qs.update(status='rejected', reviewed_by=request.user, reviewed_at=timezone.now())
        return Response({'rejected': count})


class DashboardView(APIView):
    def get(self, request):
        t = get_tenant(request.user)
        if not t:
            return Response({'error': 'No tenant'}, status=400)
        qs = EmissionRow.objects.filter(tenant=t)

        scopes = {}
        for s in [1, 2, 3]:
            agg = qs.filter(scope=s, status='approved').aggregate(
                total=Sum('co2e_kg'), count=Count('id'))
            scopes[f'scope{s}'] = {
                'co2e_kg': float(agg['total'] or 0),
                'count': agg['count'],
            }

        status_counts = {
            st: qs.filter(status=st).count()
            for st in ['pending','approved','flagged','rejected']
        }

        category_breakdown = list(
            qs.filter(status='approved')
            .values('category')
            .annotate(co2e_kg=Sum('co2e_kg'), count=Count('id'))
            .order_by('-co2e_kg')
        )
        for row in category_breakdown:
            row['co2e_kg'] = float(row['co2e_kg'] or 0)

        recent_batches = IngestionBatch.objects.filter(tenant=t).order_by('-uploaded_at')[:5]

        return Response({
            'scope_totals': scopes,
            'status_counts': status_counts,
            'total_co2e_kg': float(qs.filter(status='approved').aggregate(t=Sum('co2e_kg'))['t'] or 0),
            'category_breakdown': category_breakdown,
            'recent_batches': IngestionBatchSerializer(recent_batches, many=True).data,
        })
