# RFC-002: Station master list, firearm-loss table and province fleet table (U3, U4, U5)

| Field | Value |
|---|---|
| Date | 19 Dec 2026 (Africa/Johannesburg) |
| Environment | DEV (local repository, branch `rfc/001-scoping`; nothing pushed, merged or deployed) |
| Status | PENDING REVIEW |
| Rollback | Revert this commit; the previous state is the RFC-001 commit |

## Goal

Add three sourced datasets and three draft pages:

- U3: police station master list and designated satellite stations, using the station-key scheme shared with CrimeWatch SA.
- U4: official SAPS firearms stolen or lost, by station and financial year, from NW2490 Annexure A.
- U5: SAPS vehicle fleet by province, from NW4408, with national NW4407 figures.

## Station key scheme (shared with CrimeWatch SA)

`<province_code>-<station-slug>`, with province codes `ec fs gp kzn lp mp nc nw wc`. The slug is the lower-case ASCII SAPS station name, `&` becomes `and`, runs of other non-alphanumeric characters become `-`, trimmed. Examples: `wc-khayelitsha`, `gp-sandton`. Join fields: `station_key`, `station`, `district`, `province`, `province_code`, `crimewatch_profile_path` (`/stations/?station=<station_key>`).

Satellite keys use `<province_code>-sat-<slug>` so that a satellite can never share a key with a station.

## U3: station master list

Sources: RNW4070 Annexure A (1 174 stations) and Annexure B (195 designated satellite stations), parliamentary reply of 27 Aug 2026, https://pmg.org.za/committee-question/40096/; CrimeWatch SA station file derived from the SAPS Q2 2026/27 workbook (1 174 stations). Label: Proven.

Outputs: `data/stations.json`, `data/satellites.json`. Parser: `pipeline/parse_stations.py` (word positions from `pdftotext -bbox`, via `pipeline/pdf_bbox.py`).

Reconciliation:

| Measure | Count |
|---|---|
| RNW4070 Annexure A rows | 1 174 |
| CrimeWatch SA station rows | 1 174 |
| Matched exactly | 1 165 |
| Matched apart from capitalisation or punctuation | 2 (Kwabhaca / KwaBhaca; Maxesibeni / MaXesibeni) |
| Matched by explicit mapping | 1 (Mpumalanga: Middelburg Mpumalanga / Middelburg Mpumalang, truncated to 20 characters in the CrimeWatch SA file) |
| Matched total | 1 168 |
| Only in RNW4070 Annexure A | 6: Eastern Cape Kwamagoma, Needs Camp, Tafalehashe; Limpopo Bakenberg, Beitbridge; Western Cape Blue Downs |
| Only in CrimeWatch SA | 6: Eastern Cape KwaMaqoma; Gauteng OR Tambo Intern Airp; KwaZulu-Natal Int Airp King Shaka, Maydon Wharf, Weza; Western Cape Tafalehashe |
| Station records | 1 180 |
| Station key collisions | 0 (master list); 0 across the 1 174 CrimeWatch SA stations |

Stations listed in only one source are kept as separate records and flagged by `match_status`. Kwamagoma (RNW4070) is not mapped to KwaMaqoma (CrimeWatch SA): no source in these files states that they are the same station. Tafalehashe is in Eastern Cape in RNW4070 Annexure A but in Western Cape (City of Cape Town District) in CrimeWatch SA; both records are kept.

Satellites:

| Measure | Count |
|---|---|
| Annexure B rows | 195 |
| Main station linked exactly | 188 |
| Main station linked by explicit mapping | 1 (Annexure B "Krugerdorp" = Krugersdorp) |
| Main station not in the station lists | 6 (main station key left empty): Eastern Cape Cradock (satellite Mortimer), Middle Water (Somerset East), Middleton (Cookhouse), Schoombee (Middelburg (EC)), Zwide (Kwanobuhle); Gauteng Protea Glen (Protea Glen Sub Station) |
| Satellite key collisions | 0 |

Bekkersdal to Zuurbekom: Annexure B row 48 lists satellite Zuurbekom (`gp-sat-zuurbekom`) under main station Bekkersdal (`gp-bekkersdal`), linked exactly. This is the satellite relationship as RNW4070 records it; it does not change the label of any separate report about Zuurbekom.

RNW4070 says 167 of the 195 satellites are active and 28 are not currently active, but Annexure B does not mark which, so no active flag is stored.

## U4: firearm-loss table

Sources: NW2490 reply of 13 Aug 2026, https://pmg.org.za/committee-question/39889/, and NW2490 Annexure A, https://pmg.org.za/files/RNW2490-2026-08-13-Annexure_A.pdf. Label: Proven.

Output: `data/firearm_losses.json`. Parser: `pipeline/parse_firearms.py`.

| Measure | Count |
|---|---|
| Annexure rows | 1 362 |
| Station rows | 1 351 |
| P COMM rows | 11 (12 firearms) |
| Supplementary province rows (included in station rows) | 22 |
| Station rows joined to a station key | 1 292 |
| Station rows joined because the annexure states the new name | 2 |
| Station rows not joined | 57, across 30 province and name pairs |
| Printed grand total | stolen 2 342, lost 181, total 2 523 |
| Parsed rows total | 2 523 |

Year totals match the printed totals: 2022/23 743; 2023/24 741; 2024/25 572; 2025/26 437; 2026/27 (year to date) 30. By block kind: province blocks 2 486, supplementary province blocks 25, P COMM blocks 12.

P COMM: rows under blocks labelled "P COMM <province>" (2025/26 only: Gauteng 7 rows, Limpopo 2, Mpumalanga 2) have `entity_type: "p_comm"` and no station key. All other rows have `entity_type: "station"`. The annexure does not say what "P COMM" means.

Supplementary province blocks: in 2025/26 some provinces appear in a later block that is not labelled P COMM. For the Western Cape the small extra block (1 firearm) is printed before the main block (19), so the rule "later occurrence" marks the main Western Cape block as supplementary. The label records position, not size.

Stolen and lost are summed over all firearm types from the annexure's stolen and lost columns. The scoping research table gives stolen 2 346 and lost 177: its "lost" equals pistol lost only (177) and leaves out Vektor R5 lost (4). The overall total of 2 523 is the same.

Station names not joined (kept with no station key, never dropped):

- Eastern Cape: BITYI; DESPATCH (Kwadwesi); EAST LONDON; ELLIOT; FORT BEAUFORT; GRAAFF-REINET; GRAHAMSTOWN; IKAMVELIHLE(NOW NQANQARHU); JAMESTOWN; KATKOP; KING WILLIAM'S TOWN; KOMGA; LADY FRERE; LENTEGEUR; MACLEAR; MALUTI; MOUNT AYLIFF; MOUNT FLETCHER; MOUNT FRERE; QUEENSTOWN/ KOMANI; SOMERSET EAST; UITENHAGE.
- Gauteng: HONEYDEW-LANSERIA; PROTEA GLEN.
- KwaZulu-Natal: HONEYDEW-LANSERIA; MITCHELLS PLAIN; NKANDLA (TRANSFERRED TO MBONGOLWANE); PHILIPPI.
- North West: LETHLABILE; MOTHUTLUNG.

Only renames that the annexure itself states, and whose new name is in the station lists, are joined: "FORT BEAUFORT (NOW KWAMAQOMA)" to `ec-kwamaqoma` and "MOUNT FRERE (NOW KWABHACA)" to `ec-kwabhaca`. Rows with annotations whose base name is also in the station lists (DESPATCH (Kwadwesi), IKAMVELIHLE(NOW NQANQARHU), NKANDLA (TRANSFERRED TO MBONGOLWANE)) are left unjoined as ambiguous. Plain "FORT BEAUFORT" and "MOUNT FRERE" rows in earlier years are not renamed. LENTEGEUR under Eastern Cape, and MITCHELLS PLAIN and PHILIPPI under KwaZulu-Natal, exist only under Western Cape in the station lists and are not joined across provinces. HONEYDEW-LANSERIA appears under both Gauteng and KwaZulu-Natal.

Method note, stored in the dataset and shown on the firearms page: NW2490 records official SAPS firearms stolen or lost against police stations. It does not split firearms lost by members on duty from firearms taken from station safes, and it does not cover exhibits. Figures are reported as SAPS classifies them.

## U5: province fleet table

Sources: NW4408 reply of 27 Aug 2026 and its Annexure A workbook, https://pmg.org.za/committee-question/40098/; NW4407 reply of 17 Sep 2026, https://pmg.org.za/committee-question/40777/, national figures as cited in the scoping research. Label: Proven for NW4408; Established for the NW4407 national figures, because the NW4407 reply was not re-read from the primary document.

Output: `data/fleet_provinces.json`. Parser: `pipeline/parse_fleet.py`.

| Row | Fleet | Booked in for maintenance or repairs |
|---|---|---|
| Eastern Cape | 4 046 | 983 |
| Free State | 2 541 | 484 |
| Gauteng | 7 439 | 1 642 |
| KwaZulu-Natal | 5 226 | 1 416 |
| Limpopo | 2 485 | 398 |
| Mpumalanga | 1 875 | 289 |
| Northern Cape | 1 636 | 394 |
| North West | 2 197 | 376 |
| Western Cape | 5 046 | 863 |
| Head Office | 10 157 | 80 |
| National total | 42 648 | 6 925 |

Year-of-manufacture bands (national): before 2010 1 875; 2010-2014 3 971; 2015-2019 12 450; 2020-2024 18 198; 2025-2026 6 154. Odometer bands (national): 0-100 000 km 11 699; 100 000-200 000 km 10 932; 200 000-300 000 km 10 639; over 300 000 km 9 378. Booked-in reasons (national): mechanical repair 5 565; panel-beating 892; service 468. The Annexure A workbook lists 6 925 vehicles booked in, matching the reply.

Annexure A is a list of vehicles booked in for maintenance or repairs, not the full fleet; the fleet, year and odometer figures come from the reply text. NW4408 does not give operational or unserviceable counts by province, so none are stored by province. NW4407 national figures as at 14 Aug 2026: fleet 42 648, operational 35 377, booked in 6 925, unserviceable (board of survey) 1 531. Operational plus booked in plus unserviceable is 43 833, more than the fleet, so the categories overlap or are counted differently and are not reconciled. Station-level vehicle data is not in the primary parliamentary replies.

POPIA: Annexure A contains a vehicle registration column. The parser only counts rows per province and never stores, prints or returns registration numbers. A check of all 6 925 registration numbers in the workbook against the committed data, pipeline, tests and built site found none.

## Draft site and gates

- `pipeline/build_site.py` adds `/stations/`, `/firearms/` and `/fleet/`, each with the DRAFT banner and `noindex, nofollow`, and adds them to the navigation.
- `pipeline/popia_gate.py` requires and validates all five JSON files with allowlisted schemas (`pipeline/data_schemas.py`), fails closed on unexpected fields, empty datasets, bad keys, broken cross-file key references and totals that do not reconcile, and checks for vehicle-registration tokens, identity numbers, phone numbers, emails, local paths and internal names.
- `pipeline/site_gate.py` requires the three new pages.
- `changes/` stays in the repository and is not copied into `build/site/`.

## Dependencies

The parsers need `pdftotext` (poppler-utils), and the fleet parser also needs `openpyxl` (added to `requirements.txt`). The build, gates and tests read the committed JSON files and do not need the source documents.
