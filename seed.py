"""
Seed script — creates demo users, tenant, and sample data for all three source types.
Run: python seed.py
"""
import os, sys, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
sys.path.insert(0, os.path.dirname(__file__))
django.setup()

from django.contrib.auth.models import User
from core.models import Tenant, UserProfile

# Tenant
tenant, _ = Tenant.objects.get_or_create(slug='acme-corp', defaults={'name': 'Acme Corp Ltd'})

# Demo analyst
for uname, fname, lname, role, pw in [
    ('analyst', 'Sarah', 'Mehta', 'analyst', 'analyst123'),
    ('admin',   'Rahul', 'Sharma','admin',   'admin123'),
]:
    u, created = User.objects.get_or_create(username=uname, defaults={
        'first_name': fname, 'last_name': lname, 'email': f'{uname}@acmecorp.example'
    })
    if created:
        u.set_password(pw)
        u.save()
    UserProfile.objects.get_or_create(user=u, defaults={'tenant': tenant, 'role': role})

print("Seed complete.")
print("  Tenant  : Acme Corp Ltd")
print("  Users   : analyst / analyst123  |  admin / admin123")
