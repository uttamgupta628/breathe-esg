import uuid
from django.db import models
from django.contrib.auth.models import User


class Tenant(models.Model):
    """One client company. All data is scoped here for multi-tenancy."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    slug = models.SlugField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class UserProfile(models.Model):
    ROLES = [('analyst', 'Analyst'), ('admin', 'Admin'), ('auditor', 'Auditor')]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    tenant = models.ForeignKey(Tenant, on_delete=models.SET_NULL, null=True, blank=True)
    role = models.CharField(max_length=20, choices=ROLES, default='analyst')

    def __str__(self):
        return f"{self.user.username} ({self.role})"


class IngestionBatch(models.Model):
    """
    One upload session. Tracks: who, when, from which source, raw filename.
    The source_of_truth for a set of EmissionRows.
    """
    SOURCE_CHOICES = [
        ('sap_flat_file', 'SAP Flat File Export'),
        ('utility_csv',   'Utility Portal CSV'),
        ('travel_csv',    'Corporate Travel CSV'),
    ]
    STATUS_CHOICES = [
        ('pending',  'Pending Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='batches')
    source_type = models.CharField(max_length=30, choices=SOURCE_CHOICES)
    uploaded_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    original_filename = models.CharField(max_length=500, blank=True)
    row_count = models.IntegerField(default=0)
    error_count = models.IntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-uploaded_at']


class ParseError(models.Model):
    """Rows that failed to parse — preserved so analysts can see what was skipped and why."""
    batch = models.ForeignKey(IngestionBatch, on_delete=models.CASCADE, related_name='parse_errors')
    row_number = models.IntegerField(null=True, blank=True)
    raw_data = models.TextField()
    error_message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['row_number']


class EmissionRow(models.Model):
    """
    Normalised, canonical emission record. One row = one activity event.

    Design choices:
    - activity_value + activity_unit kept separate from co2e_kg so emission factors
      can be re-applied without losing the original measurement.
    - raw_data (JSON) stores the original parsed row verbatim — never mutated.
    - source_ref is the upstream system's own identifier (SAP doc num, meter ID, booking ref).
    - is_edited + original_* fields track manual corrections without destroying provenance.
    - status: pending → approved (locked for audit) | pending → flagged → pending | pending → rejected
    """
    SCOPE_CHOICES = [(1, 'Scope 1'), (2, 'Scope 2'), (3, 'Scope 3')]
    STATUS_CHOICES = [
        ('pending',  'Pending Review'),
        ('approved', 'Approved'),
        ('flagged',  'Flagged'),
        ('rejected', 'Rejected'),
    ]
    CATEGORY_CHOICES = [
        ('fuel_combustion',       'Fuel Combustion'),
        ('purchased_electricity', 'Purchased Electricity'),
        ('business_travel_air',   'Business Travel — Air'),
        ('business_travel_ground','Business Travel — Ground'),
        ('business_travel_hotel', 'Business Travel — Hotel'),
        ('purchased_goods',       'Purchased Goods'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='rows')
    batch = models.ForeignKey(IngestionBatch, on_delete=models.CASCADE, related_name='rows')

    # Classification
    scope = models.IntegerField(choices=SCOPE_CHOICES)
    category = models.CharField(max_length=40, choices=CATEGORY_CHOICES)
    subcategory = models.CharField(max_length=100, blank=True)

    # Activity measurement
    activity_value = models.DecimalField(max_digits=18, decimal_places=4)
    activity_unit = models.CharField(max_length=20)           # normalised unit
    activity_unit_original = models.CharField(max_length=50, blank=True)  # raw unit from source

    # Emission factor
    emission_factor = models.DecimalField(max_digits=18, decimal_places=6, null=True, blank=True)
    emission_factor_unit = models.CharField(max_length=50, blank=True)
    emission_factor_source = models.CharField(max_length=100, blank=True)

    # Result
    co2e_kg = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)

    # Time & location
    period_start = models.DateField()
    period_end = models.DateField()
    location = models.CharField(max_length=255, blank=True)

    # Provenance
    source_ref = models.CharField(max_length=500, blank=True)
    raw_data = models.JSONField(default=dict)   # original parsed row — never mutated

    # Review workflow
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    flag_reason = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_rows')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField(blank=True)

    # Edit tracking (audit trail)
    is_edited = models.BooleanField(default=False)
    original_activity_value = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    original_co2e_kg = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    edited_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='edited_rows')
    edited_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['tenant', 'scope', 'status']),
            models.Index(fields=['tenant', 'period_start']),
            models.Index(fields=['batch', 'status']),
        ]
