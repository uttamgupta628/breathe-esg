from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Tenant, UserProfile, IngestionBatch, EmissionRow, ParseError


class UserSerializer(serializers.ModelSerializer):
    role = serializers.CharField(source='profile.role', read_only=True)
    tenant_name = serializers.CharField(source='profile.tenant.name', read_only=True, default='')
    class Meta:
        model = User
        fields = ['id','username','first_name','last_name','email','role','tenant_name']


class ParseErrorSerializer(serializers.ModelSerializer):
    class Meta:
        model = ParseError
        fields = ['id','row_number','raw_data','error_message','created_at']


class EmissionRowSerializer(serializers.ModelSerializer):
    reviewed_by_name = serializers.SerializerMethodField()
    edited_by_name   = serializers.SerializerMethodField()
    scope_label    = serializers.CharField(source='get_scope_display', read_only=True)
    category_label = serializers.CharField(source='get_category_display', read_only=True)
    status_label   = serializers.CharField(source='get_status_display', read_only=True)

    def get_reviewed_by_name(self, obj):
        return obj.reviewed_by.get_full_name() or obj.reviewed_by.username if obj.reviewed_by else ''
    def get_edited_by_name(self, obj):
        return obj.edited_by.get_full_name() or obj.edited_by.username if obj.edited_by else ''

    class Meta:
        model = EmissionRow
        fields = '__all__'
        read_only_fields = ['id','tenant','batch','created_at','reviewed_by','reviewed_at',
                            'edited_by','edited_at','raw_data','original_activity_value','original_co2e_kg']


class IngestionBatchSerializer(serializers.ModelSerializer):
    uploaded_by_name  = serializers.SerializerMethodField()
    source_type_label = serializers.CharField(source='get_source_type_display', read_only=True)
    status_counts     = serializers.SerializerMethodField()

    def get_uploaded_by_name(self, obj):
        if not obj.uploaded_by: return ''
        return obj.uploaded_by.get_full_name() or obj.uploaded_by.username
    def get_status_counts(self, obj):
        qs = obj.rows.values('status')
        from django.db.models import Count
        counts = {r['status']: r['count'] for r in qs.annotate(count=Count('id'))}
        return counts

    class Meta:
        model = IngestionBatch
        fields = '__all__'
        read_only_fields = ['id','tenant','uploaded_by','uploaded_at','row_count','error_count']
