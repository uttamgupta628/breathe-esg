"""
Three parsers — one per source type.

SAP: We handle the flat-file CSV export (SE16N query output or ABAP custom report).
     This is the most common integration path for sustainability teams; full IDocs
     require SAP middleware access that a sustainability analyst would not have.
     Target table: MSEG (material document items) for fuel/procurement movements.
     German column headers handled via an alias map.

Utility: Portal CSV export. Format based on common Indian utility portals (BESCOM,
     Tata Power, MSEDCL) and UK/US equivalents. Key fields: meter_id, billing dates,
     consumption in kWh (sometimes in units that need conversion), tariff code.
     Billing periods often don't align with calendar months — we store exact dates.

Travel: Concur Trip Report Export CSV. Concur is the dominant corporate travel
     platform. Key fields: trip_id, travel_type, origin, destination, cabin_class,
     departure/return dates, distance_km (sometimes absent — we fall back to an
     airport-code lookup table).
"""

import csv, io, re
from datetime import datetime, date
from decimal import Decimal
from typing import List, Tuple, Dict, Any

# ── Emission factors (DEFRA 2023 / India CEA 2022 grid) ──────────────────────
EF = {
    'diesel':          {'factor': Decimal('2.6878'), 'unit': 'kgCO2e/litre',  'source': 'DEFRA 2023'},
    'petrol':          {'factor': Decimal('2.3161'), 'unit': 'kgCO2e/litre',  'source': 'DEFRA 2023'},
    'natural_gas':     {'factor': Decimal('2.0425'), 'unit': 'kgCO2e/m3',     'source': 'DEFRA 2023'},
    'lpg':             {'factor': Decimal('1.5550'), 'unit': 'kgCO2e/litre',  'source': 'DEFRA 2023'},
    'electricity':     {'factor': Decimal('0.7070'), 'unit': 'kgCO2e/kWh',   'source': 'India CEA 2022'},
    'flight_economy':  {'factor': Decimal('0.1552'), 'unit': 'kgCO2e/pkm',   'source': 'DEFRA 2023'},
    'flight_business': {'factor': Decimal('0.4286'), 'unit': 'kgCO2e/pkm',   'source': 'DEFRA 2023'},
    'hotel_night':     {'factor': Decimal('31.20'),  'unit': 'kgCO2e/night',  'source': 'DEFRA 2023'},
    'car':             {'factor': Decimal('0.1687'), 'unit': 'kgCO2e/km',    'source': 'DEFRA 2023'},
    'rail':            {'factor': Decimal('0.0369'), 'unit': 'kgCO2e/pkm',   'source': 'DEFRA 2023'},
}

# Airport pair distances (km, one-way great circle, representative values)
AIRPORT_KM = {
    frozenset(['BOM','DEL']): 1148, frozenset(['BOM','BLR']): 845,
    frozenset(['DEL','BLR']): 1740, frozenset(['BOM','HYD']): 620,
    frozenset(['DEL','HYD']): 1257, frozenset(['BOM','CCU']): 1660,
    frozenset(['DEL','LHR']): 6720, frozenset(['BOM','DXB']): 1938,
    frozenset(['LHR','JFK']): 5540, frozenset(['FRA','JFK']): 6197,
    frozenset(['CDG','JFK']): 5831, frozenset(['BOM','JFK']): 12556,
    frozenset(['DEL','SIN']): 4153, frozenset(['LHR','SIN']): 10841,
    frozenset(['SIN','SYD']): 6310, frozenset(['DXB','LHR']): 5492,
}

def _date(raw: str) -> date:
    for fmt in ('%d.%m.%Y','%Y%m%d','%Y-%m-%d','%d/%m/%Y','%m/%d/%Y','%d-%m-%Y'):
        try:
            return datetime.strptime(raw.strip(), fmt).date()
        except ValueError:
            pass
    raise ValueError(f"Cannot parse date: {raw!r}")

def _dec(raw: str) -> Decimal:
    raw = raw.strip().replace(' ','')
    if not raw or raw in ('-','N/A','NA','n/a',''):
        raise ValueError(f"Empty numeric: {raw!r}")
    # German format: 1.234,56 → 1234.56
    if re.match(r'^\d{1,3}(\.\d{3})*(,\d+)?$', raw):
        raw = raw.replace('.','').replace(',','.')
    else:
        raw = raw.replace(',','')
    return Decimal(raw)

def _norm_unit(u: str) -> Tuple[str, Decimal]:
    """Returns (canonical_unit, multiplier). E.g. 'GAL' → ('litres', 3.785)"""
    m = {
        'L':'litres','LT':'litres','LTR':'litres','LITRE':'litres','LITRES':'litres',
        'LITER':'litres','LITERS':'litres',
        'GAL':'litres (from gal)','GALLON':'litres (from gal)','GALLONS':'litres (from gal)',
        'M3':'m3','CBM':'m3',
        'KWH':'kWh','MWH':'kWh (from MWh)','GJ':'kWh (from GJ)',
        'KM':'km','MI':'km (from mi)','MILE':'km (from mi)','MILES':'km (from mi)',
        'NIGHT':'nights','NIGHTS':'nights',
    }
    mul = {
        'L':1,'LT':1,'LTR':1,'LITRE':1,'LITRES':1,'LITER':1,'LITERS':1,
        'GAL':3.78541,'GALLON':3.78541,'GALLONS':3.78541,
        'M3':1,'CBM':1,
        'KWH':1,'MWH':1000,'GJ':277.778,
        'KM':1,'MI':1.60934,'MILE':1.60934,'MILES':1.60934,
        'NIGHT':1,'NIGHTS':1,
    }
    key = u.strip().upper()
    return (m.get(key, u.lower()), Decimal(str(mul.get(key, 1))))

def _get(row: dict, *keys) -> str:
    for k in keys:
        for rk, rv in row.items():
            if rk.strip().lower() == k.lower():
                return (rv or '').strip()
    return ''

# ── SAP flat-file parser ────────────────────────────────────────────────────
SAP_MAP = {
    'MBLNR':'doc_number','Belegnummer':'doc_number','Document Number':'doc_number',
    'BUDAT':'posting_date','Buchungsdatum':'posting_date','Posting Date':'posting_date',
    'MATNR':'material_code','Materialnummer':'material_code','Material':'material_code',
    'MAKTX':'material_desc','Materialbezeichnung':'material_desc','Material Description':'material_desc',
    'MENGE':'quantity','Menge':'quantity','Quantity':'quantity',
    'MEINS':'unit','Mengeneinheit':'unit','Unit of Measure':'unit','UoM':'unit',
    'WERKS':'plant','Werk':'plant','Plant':'plant',
    'BWART':'movement_type','Bewegungsart':'movement_type','Movement Type':'movement_type',
}

FUEL_MAP = {
    'DIESEL':'diesel','GASOIL':'diesel','HSD':'diesel','AUTODIESEL':'diesel',
    'PETROL':'petrol','GASOLINE':'petrol','MS':'petrol','UNLEADED':'petrol',
    'LPG':'lpg','PROPANE':'lpg','BUTANE':'lpg',
    'NATGAS':'natural_gas','NG':'natural_gas','GAS':'natural_gas','CNG':'natural_gas',
}

CONSUMPTION_MOVEMENTS = {'','601','201','261','GI','ISSUE','CONSUMPTION','Z01','Z61'}

def parse_sap(content: bytes, filename: str):
    rows, errors = [], []
    text = content.decode('utf-8', errors='replace')
    delim = '\t' if text.count('\t') > text.count(',') else ','
    reader = csv.DictReader(io.StringIO(text), delimiter=delim)
    for i, raw in enumerate(reader, 2):
        try:
            r = {SAP_MAP.get(k, k): v for k, v in raw.items()}
            mvt = r.get('movement_type','').strip()
            if mvt and mvt not in CONSUMPTION_MOVEMENTS:
                continue  # skip non-consumption movements (goods receipts, etc.)
            doc = r.get('doc_number','').strip()
            pd  = _date(r.get('posting_date',''))
            mat = r.get('material_code','').strip().upper()
            mat_desc = r.get('material_desc','').strip()
            qty = _dec(r.get('quantity','0'))
            unit_raw = r.get('unit','').strip()
            plant = r.get('plant','').strip()
            canon_unit, mult = _norm_unit(unit_raw)
            norm_qty = qty * mult

            fuel_type = next((v for k,v in FUEL_MAP.items() if k in mat), None)
            if fuel_type:
                ef = EF[fuel_type]
                scope, cat, sub = 1, 'fuel_combustion', fuel_type
                co2e = norm_qty * ef['factor']
                flag = ''
            else:
                ef = None
                scope, cat, sub = 3, 'purchased_goods', (mat_desc or mat)[:100]
                co2e = None
                flag = f'No emission factor for material {mat!r} — treated as Scope 3 purchased goods'

            rows.append(dict(
                scope=scope, category=cat, subcategory=sub,
                activity_value=norm_qty, activity_unit=canon_unit.replace(' (from gal)','').replace(' (from MWh)','').replace(' (from GJ)',''),
                activity_unit_original=unit_raw,
                emission_factor=ef['factor'] if ef else None,
                emission_factor_unit=ef['unit'] if ef else '',
                emission_factor_source=ef['source'] if ef else '',
                co2e_kg=co2e, period_start=pd, period_end=pd,
                location=plant, source_ref=doc, raw_data=dict(raw),
                flag_reason=flag, status='flagged' if flag else 'pending',
            ))
        except Exception as e:
            errors.append({'row_number':i,'raw_data':str(raw),'error_message':str(e)})
    return rows, errors


# ── Utility CSV parser ──────────────────────────────────────────────────────
def parse_utility(content: bytes, filename: str):
    rows, errors = [], []
    text = content.decode('utf-8', errors='replace')
    reader = csv.DictReader(io.StringIO(text))
    for i, raw in enumerate(reader, 2):
        try:
            meter   = _get(raw,'meter_id','meterid','meter id','account_number','account number')
            site    = _get(raw,'site_name','site','location','facility','address')
            ps_raw  = _get(raw,'billing_period_start','period_start','from_date','from','start_date')
            pe_raw  = _get(raw,'billing_period_end','period_end','to_date','to','end_date')
            kwh_raw = _get(raw,'consumption_kwh','consumption','kwh','units','energy_kwh','units_kwh')
            unit_raw= _get(raw,'unit','uom','units_of_measure') or 'kWh'

            ps = _date(ps_raw)
            pe = _date(pe_raw)
            kwh = _dec(kwh_raw)
            _, mult = _norm_unit(unit_raw)
            norm_kwh = kwh * mult

            ef = EF['electricity']
            co2e = norm_kwh * ef['factor']

            flag = ''
            if norm_kwh <= 0:
                flag = 'Zero or negative consumption — verify meter reading'
            elif norm_kwh > 500_000:
                flag = f'High consumption ({float(norm_kwh):,.0f} kWh) — verify meter reading not aggregated'

            rows.append(dict(
                scope=2, category='purchased_electricity', subcategory='grid_electricity',
                activity_value=norm_kwh, activity_unit='kWh', activity_unit_original=unit_raw,
                emission_factor=ef['factor'], emission_factor_unit=ef['unit'], emission_factor_source=ef['source'],
                co2e_kg=co2e, period_start=ps, period_end=pe,
                location=f"{site} | Meter {meter}", source_ref=meter,
                raw_data=dict(raw), flag_reason=flag, status='flagged' if flag else 'pending',
            ))
        except Exception as e:
            errors.append({'row_number':i,'raw_data':str(raw),'error_message':str(e)})
    return rows, errors


# ── Corporate travel CSV parser ─────────────────────────────────────────────
def parse_travel(content: bytes, filename: str):
    rows, errors = [], []
    text = content.decode('utf-8', errors='replace')
    reader = csv.DictReader(io.StringIO(text))
    for i, raw in enumerate(reader, 2):
        try:
            trip_id  = _get(raw,'trip_id','booking_ref','confirmation_number','reference')
            ttype    = _get(raw,'travel_type','type','segment_type','category').lower()
            origin   = _get(raw,'origin','from','departure_airport','origin_airport','from_airport').upper()
            dest     = _get(raw,'destination','to','arrival_airport','destination_airport','to_airport').upper()
            dep_raw  = _get(raw,'departure_date','travel_date','check_in_date','start_date','date')
            ret_raw  = _get(raw,'return_date','check_out_date','end_date','arrival_date') or dep_raw
            cabin    = _get(raw,'cabin_class','class','fare_class','seat_class').lower()
            dist_raw = _get(raw,'distance_km','distance','km','miles')
            nights_raw= _get(raw,'nights','num_nights','number_of_nights')

            dep = _date(dep_raw)
            ret = _date(ret_raw)

            if any(x in ttype for x in ('air','flight','fly')):
                if dist_raw:
                    _, m = _norm_unit('km' if 'km' in dist_raw.lower() or not dist_raw else 'MI' if 'mi' in dist_raw.lower() else 'km')
                    dist = _dec(dist_raw.replace('km','').replace('mi','').replace('miles','').strip()) * m
                else:
                    dist = Decimal(str(AIRPORT_KM.get(frozenset([origin,dest]),0)))

                is_biz = any(x in cabin for x in ('business','first','biz','j','c','f'))
                ef_key = 'flight_business' if is_biz else 'flight_economy'
                ef = EF[ef_key]
                co2e = dist * ef['factor'] if dist else None
                flag = f'Distance unknown for {origin}→{dest}; CO2e not computed' if not dist else ''
                rows.append(dict(
                    scope=3, category='business_travel_air', subcategory=ef_key,
                    activity_value=dist or Decimal('0'), activity_unit='km', activity_unit_original='km',
                    emission_factor=ef['factor'], emission_factor_unit=ef['unit'], emission_factor_source=ef['source'],
                    co2e_kg=co2e, period_start=dep, period_end=ret,
                    location=f"{origin} → {dest}", source_ref=trip_id,
                    raw_data=dict(raw), flag_reason=flag, status='flagged' if flag else 'pending',
                ))

            elif any(x in ttype for x in ('hotel','accommodation','lodg')):
                nights = Decimal(nights_raw) if nights_raw else Decimal(str(max(1,(ret-dep).days)))
                ef = EF['hotel_night']
                rows.append(dict(
                    scope=3, category='business_travel_hotel', subcategory='hotel_stay',
                    activity_value=nights, activity_unit='nights', activity_unit_original=nights_raw or 'nights',
                    emission_factor=ef['factor'], emission_factor_unit=ef['unit'], emission_factor_source=ef['source'],
                    co2e_kg=nights*ef['factor'], period_start=dep, period_end=ret,
                    location=dest or origin, source_ref=trip_id,
                    raw_data=dict(raw), flag_reason='', status='pending',
                ))

            elif any(x in ttype for x in ('car','taxi','cab','ground','rail','train','bus')):
                is_rail = any(x in ttype for x in ('rail','train'))
                dist = _dec(dist_raw) if dist_raw else Decimal('0')
                ef_key = 'rail' if is_rail else 'car'
                ef = EF[ef_key]
                co2e = dist * ef['factor'] if dist else None
                flag = 'Distance missing — CO2e not computed' if not dist else ''
                rows.append(dict(
                    scope=3, category='business_travel_ground', subcategory=ef_key,
                    activity_value=dist, activity_unit='km', activity_unit_original='km',
                    emission_factor=ef['factor'], emission_factor_unit=ef['unit'], emission_factor_source=ef['source'],
                    co2e_kg=co2e, period_start=dep, period_end=ret,
                    location=f"{origin} → {dest}", source_ref=trip_id,
                    raw_data=dict(raw), flag_reason=flag, status='flagged' if flag else 'pending',
                ))
            else:
                errors.append({'row_number':i,'raw_data':str(raw),'error_message':f"Unrecognised travel_type: {ttype!r}"})

        except Exception as e:
            errors.append({'row_number':i,'raw_data':str(raw),'error_message':str(e)})
    return rows, errors
