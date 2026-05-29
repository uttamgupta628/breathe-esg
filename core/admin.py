from django.contrib import admin
from .models import Tenant, UserProfile, IngestionBatch, EmissionRow, ParseError

@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):
    list_display = ['name','slug','created_at']

@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user','tenant','role']

@admin.register(IngestionBatch)
class BatchAdmin(admin.ModelAdmin):
    list_display = ['source_type','tenant','uploaded_by','uploaded_at','row_count','error_count','status']
    list_filter  = ['source_type','status']

@admin.register(EmissionRow)
class RowAdmin(admin.ModelAdmin):
    list_display  = ['scope','category','subcategory','activity_value','activity_unit','co2e_kg','status','period_start']
    list_filter   = ['scope','category','status']
    search_fields = ['source_ref','location','subcategory']

@admin.register(ParseError)
class ParseErrorAdmin(admin.ModelAdmin):
    list_display = ['batch','row_number','error_message','created_at']
