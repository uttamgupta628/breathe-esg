# Decisions

## SAP source

**Ambiguity**: SAP exposes data many ways — IDoc files, OData services (via SAP Gateway), BAPIs, direct DB extract (SE16N query). Which one?

**Chose**: Flat-file CSV/TSV export from SE16N or a custom ABAP report. Reason: this is what sustainability teams actually receive. IDoc requires SAP middleware (e.g. SAP PI/PO or Integration Suite); OData requires a developer to register a service in SAP Gateway; BAPIs require direct RFC connectivity. A sustainability lead typically gets a spreadsheet from their SAP team, not an API. We handle both tab-delimited and comma-delimited, and both German and English column headers, because both show up depending on SAP system locale.

**Target table**: MSEG (material document items) via MB51 transaction export. This contains all goods movements — we filter to consumption movements (movement types 601, 201, 261) and skip receipts/returns.

**What subset we handle**: Fuel materials (diesel, petrol, LPG, natural gas) classified via material code string matching. Non-fuel materials (steel, plastics, etc.) are ingested as Scope 3 Cat 1 purchased goods with a flag that no EF has been applied. We do not handle: fugitive emissions, company vehicle data (separate HRTR table), or refrigerant data.

**German number formats**: SAP systems in Germany/Austria output quantities as `1.234,56` (period as thousands separator, comma as decimal). We detect and handle this automatically.

**What I'd ask the PM**: Which plants does this client have, and what are their internal plant codes? Without a plant-code lookup table we can't map WERKS to a real location, which matters for location-based Scope 2 reporting. Also: is this a single SAP system or multiple (mergers/acquisitions often leave multiple SAP landscapes)?

---

## Utility source

**Ambiguity**: Utilities expose data via PDF bills, portal CSV exports, and sometimes APIs (Green Button standard in the US; some UK DNOs have APIs). Which?

**Chose**: Portal CSV export. Reason: PDF bills require OCR and are structurally inconsistent (fonts, layouts, languages vary per utility). Green Button API exists in the US but not in India where this client's facilities are located. Portal CSV is the realistic middle ground — every major Indian utility (BESCOM, Tata Power, MSEDCL, APEPDCL) offers a portal download. The analyst pulls it monthly, downloads it, and uploads it.

**Billing period alignment**: Utility billing periods rarely align with calendar months. A "March bill" might run March 4 to April 3. We store `billing_period_start` and `billing_period_end` exactly as they appear, not normalised to calendar months. This is important for audit accuracy.

**Unit handling**: Some portal exports give consumption in kWh, some in MWh (particularly for large industrial consumers), some in "Units" (which equals kWh in the Indian grid context). We normalise to kWh with a multiplier, preserving the original unit string.

**Grid emission factor**: We use India CEA 2022 national grid EF (0.707 kgCO2e/kWh). A production system would use state-level or regional EFs, which differ significantly (e.g. Andhra Pradesh is more coal-heavy than Karnataka which has more hydro). We flag this in the EF source field.

**What I'd ask the PM**: Do they want location-based or market-based Scope 2? If they have any renewable energy certificates (RECs) or power purchase agreements (PPAs), those change the market-based calculation entirely. We've only implemented location-based here.

---

## Travel source

**Ambiguity**: Concur, Navan (formerly TripActions), Egencia, SAP Concur, AmEx GBT all have slightly different export formats. Which?

**Chose**: Concur-style CSV trip report export. Concur has ~70% enterprise market share. Their "Trip Report Export" CSV has consistent column names across versions. We also handle Navan's format which is similar. The column matching is flexible (case-insensitive, accepts aliases) so minor variations between Concur versions are handled.

**Distance handling**: Concur does not always include distance. When `distance_km` is absent for flights, we look up the great-circle distance from a hardcoded IATA airport pair table (20 common routes covering this client's travel profile). Unknown routes are flagged — the analyst can see "Distance unknown for BOM→ORD" and either fill it in or escalate to the travel team. In production this would call an airport distance API (e.g. Aviation Edge or distancefrom.com).

**Category mapping**: We handle air (economy/business class split, because the DEFRA EF is 2.76x higher for business class), hotel (by nights), rail, and car/taxi. We do not handle ferry or bus (rare in corporate travel data, easily added).

**Scope assignment**: All travel is Scope 3 Category 6 (business travel). Hotel stays are often miscategorised as Scope 1 by clients — we always put them in Scope 3.

**What I'd ask the PM**: Does the travel manager export this from Concur monthly, or is there a Concur API key available for automated pulls? Automated pull would eliminate the manual export step and the risk of analysts forgetting to upload a month.

