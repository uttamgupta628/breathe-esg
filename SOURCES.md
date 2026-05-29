# Sources

## 1. SAP — Fuel & Procurement

**Real-world format researched**: SAP material document table MSEG, accessed via SE16N transaction or custom ABAP query. The export comes as a tab-delimited or comma-delimited flat file. When the SAP system locale is German, column headers are German (MBLNR, BUDAT, MENGE, MEINS, WERKS) and quantities use German decimal notation (1.234,56 rather than 1,234.56). English locales use English headers. Both are common.

**What I learned**: 
- Movement type (BWART) is essential to filter out: without it, a file containing both goods receipts (movement type 101) and goods issues (601) would double-count — you'd ingest both the receipt and the consumption of the same fuel barrel. We filter to consumption movements (601, 201, 261) only.
- Plant code (WERKS) is an opaque 4-char code. Without the WERKS lookup table (table T001W), you cannot map it to a real location. This means location-based Scope 2 reporting is impaired unless the client provides the plant master.
- Material code (MATNR) is also opaque. Classification as fuel depends on material descriptions or a materials group (MATKL) field, which isn't always in the export. We match against common fuel material codes/descriptions.
- Date formats: BUDAT (Posting Date) is typically YYYYMMDD in raw IDocs but DD.MM.YYYY in SE16N CSV exports. We handle both.

**Sample data rationale**: Our sample (`sap_fuel_procurement.csv`) uses German headers (MBLNR, BUDAT, etc.) and German number format (1.250,00) for quantities — this is realistic for a client using a German-locale SAP system. We mix fuel materials (DIESEL-001, PETROL-001, NATGAS-001, LPG-001) with a non-fuel material (STEEL-HR, PLASTICS) to show how the parser differentiates and flags. Plant codes follow an internal naming convention (PLANT_MUM, PLANT_DEL, PLANT_BLR) as they would in a real system.

**What would break in real deployment**:
1. Material code matching is brittle — if the client uses codes like `HD-D15` instead of `DIESEL-001`, the fuel classifier misses it. Needs a material-to-fuel-type mapping table provided by the client.
2. No handling of partial receipts / reversal documents (movement type 102, 202) — these should offset prior consumption but we skip them.
3. The German number format auto-detection could misfire on numbers like `1,500` (could be 1.5 in German format or 1500 in English format with thousands separator). In practice, most SAP exports are consistent within a file.

---

## 2. Utility — Electricity

**Real-world format researched**: BESCOM (Bangalore Electricity Supply Company), Tata Power Mumbai, MSEDCL (Maharashtra), and APEPDCL portals all offer CSV downloads from their consumer portals. The UK National Grid ESO and US Green Button standard were also reviewed. Indian utility portals are the most relevant for this client.

**What I learned**:
- Billing periods are almost never calendar months. BESCOM bills cycle ~60 days for HT consumers; Tata Power bills monthly but the period runs from the 4th to the 3rd. We store exact start and end dates, not normalised months.
- Some large industrial consumers receive bills in MWh rather than kWh. We normalise to kWh.
- Tariff codes (e.g. HT-II for high-tension industrial) don't affect CO2e calculation under location-based Scope 2, but they're preserved in `raw_data` in case the client needs them for energy cost tracking.
- India CEA (Central Electricity Authority) publishes annual national grid emission factors. The 2022 value is 0.707 kgCO2e/kWh (CO2+CH4+N2O combined as CO2e). State-level factors differ significantly: Andhra Pradesh ≈ 0.82, Karnataka ≈ 0.59 (more hydro). We use national for simplicity.

**Sample data rationale**: Our sample (`utility_electricity.csv`) has four meter IDs across three cities (Mumbai, Delhi, Bangalore, Hyderabad), two billing months (April and May 2024), and one deliberate anomaly — MTR-BLR-001 in May has consumption listed as `26800 MWh` instead of kWh, which is implausibly high (26.8 GWh from a single office meter) and gets auto-flagged. This tests the suspicious-value detection.

**What would break in real deployment**:
1. The EF is national average. A Scope 2 market-based calculation requires knowing whether the client holds RECs or PPAs — this data would come from a separate source.
2. Multi-meter aggregation: if a single site has 3 meters, the dashboard currently shows 3 rows, not 1 aggregated site row. A production system would have a site master table.
3. PDF bill ingestion (which some facilities teams receive instead of portal CSVs) is not handled at all — would require a PDF parser with layout-aware extraction.

---

## 3. Corporate Travel — Flights, Hotels, Ground

**Real-world format researched**: Concur (SAP Concur) Trip Report Export, Navan (TripActions) export, Egencia export. Concur dominates the enterprise market. Their standard trip report CSV export has been consistent across versions for several years.

**What I learned**:
- Concur exports mix segments: a single trip to London might have rows for the outbound flight, hotel nights, return flight, and a cab, all with the same trip_id but different segment types. We handle each segment independently.
- Distance is often absent for flights — Concur records the ticket price and city pair, not the flight distance. GHG Protocol guidance says to use great-circle distance × radiative forcing multiplier. We use great-circle distance with DEFRA EFs (which already incorporate an average RF factor of 1.891).
- Business vs economy matters a lot: DEFRA 2023 gives 0.1552 kgCO2e/pkm for economy vs 0.4286 for business class — a 2.76x difference. Cabin class is usually in the Concur export; when absent, we default to economy.
- Hotel stays should be Scope 3 Cat 6, not Scope 1. Several clients incorrectly put hotel emissions in Scope 1. We always assign to Scope 3.
- Ground transport: car rental and taxis need distance (km), which Concur sometimes records and sometimes doesn't. When absent, we flag the row.

**Sample data rationale**: Our sample (`travel_concur.csv`) includes: domestic India flights with known airport pairs (BOM-DEL, BLR-BOM), a long-haul flight with unknown distance (BOM-SIN — distance absent, looked up from table), a business class international flight (DEL-LHR), hotel stays, a rail journey with distance, and a car journey with distance. TRP-20240401-006 (car, no distance) deliberately has no distance to show the flagging behaviour. TRP-20240501-001 (BOM-JFK, business class) tests the business class multiplier.

**What would break in real deployment**:
1. Our airport distance table has 20 pairs. A real deployment needs an API call (Aviation Edge, OAG, or similar) for arbitrary routes. Any BOM→ORD or DEL→LAX would currently get distance=0 and be flagged.
2. Concur also exports per-traveller data — we aggregate per trip_id (which could be shared by multiple travellers on a group booking). In practice each traveller has their own booking reference, but group travel booked by a travel manager can share IDs.
3. Navan's export format differs slightly in column names (it uses `booking_reference` instead of `trip_id`, `transport_mode` instead of `travel_type`). Our flexible column matching catches most of these, but a new platform would need a few aliases added.

