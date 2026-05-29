import os, sys, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
sys.path.insert(0, os.path.dirname(__file__))
django.setup()

from django.contrib.auth.models import User
from core.models import Tenant, UserProfile, IngestionBatch, EmissionRow, ParseError
from core.parsers import parse_sap, parse_utility, parse_travel

tenant = Tenant.objects.get(slug='acme-corp')
user   = User.objects.get(username='analyst')

files = [
    ('sample_data/sap_fuel_procurement.csv', 'sap_flat_file', parse_sap),
    ('sample_data/utility_electricity.csv',  'utility_csv',   parse_utility),
    ('sample_data/travel_concur.csv',        'travel_csv',    parse_travel),
]

for path, stype, parser in files:
    with open(path, 'rb') as f:
        content = f.read()
    rows_data, errors_data = parser(content, path.split('/')[-1])
    batch = IngestionBatch.objects.create(
        tenant=tenant, source_type=stype, uploaded_by=user,
        original_filename=path.split('/')[-1],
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
        ) for rd in rows_data
    ])
    ParseError.objects.bulk_create([
        ParseError(batch=batch, row_number=e.get('row_number'),
                   raw_data=e.get('raw_data',''), error_message=e.get('error_message',''))
        for e in errors_data
    ])
    print(f"  {stype}: {len(rows_data)} rows, {len(errors_data)} errors")

print("Sample data loaded.")
