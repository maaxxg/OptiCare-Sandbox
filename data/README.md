# Data

Source: © OpenStreetMap contributors, licence ODbL (https://www.openstreetmap.org/copyright). On the page this is credited as "© OpenStreetMap suradnici".
Both files were fetched on 2026-11-14 through the Overpass API (one-time manual prep).

## `lika-granica.geojson`

County border of Ličko-senjska županija: OSM relation 226465 (`boundary=administrative`, `admin_level=4`; counties are level 4 in Croatia, not 6).

Processing:
1. Fetched the relation with geometry (`relation(226465); out geom;`) and converted to GeoJSON with `osmtogeojson`. The raw border runs over the sea (territorial waters).
2. Fetched all `natural=coastline` ways in bbox 44.2..45.2 N, 14.5..16.2 E. Built land polygons: the mainland (the long coastline chain closed to the east) plus every closed coastline ring (islands such as Pag).
3. Intersected the county border with the land polygons (shapely), so the sea is not part of the county. Result: the mainland part plus the Novalja part of Pag and a few small islands.
4. mapshaper: `-filter-islands min-area=200000` (m2), `-simplify 8% keep-shapes`, coordinates rounded to 5 decimals. Wrapped as one GeoJSON Feature (MultiPolygon).
5. Project owner decision (2026-11-14): islands removed. Only the mainland polygon is kept (the Novalja part of Pag and the small islands are dropped), so clicks on islands count as outside the county.

## `bolnica.json`

Opća bolnica Gospić: OSM way 1266766673 (`amenity=hospital`, Kaniška ulica 111). The coordinates are the centre of that way (Overpass `out center`), rounded to 5 decimals. Pending the project owner's visual confirmation.

## `naselja.json`

Settlements used to place random patients: an array of `{ name, place, lat, lon }`, sorted by name, coordinates rounded to 5 decimals. 235 entries (3 `town`, 232 `village`).

Fetched on 2026-11-14 through the Overpass API (one-time manual prep). Query:

```
[out:json][timeout:90];
rel(226465);map_to_area->.a;
(node["place"~"^(town|village)$"](area.a););
out;
```

Filters: only `place=town|village` (no hamlets, isolated dwellings or localities); nodes with `population=0` or any `abandoned*`/`disused*` tag dropped (2); only points inside `lika-granica.geojson` kept (12 dropped: islands and points outside the mainland polygon). Licence and attribution: same ODbL credit as above.

## `scenariji.json`

Preset scenarios for the side panel: `{ key, name, description, hospital, fleet, patients: { seed, count } }`. Patients are not listed; the frontend generates them with `mulberry32(seed)` and `randomPatientFields` (`frontend/src/lib/random.ts`), so all three presets share the same 25 patients (seed 12345). Changing the generator mix in `random.ts` or `naselja.json` changes these patients; re-check that the presets still show their contrast (the seed may need changing). Seed 12345 gives 14 walks, 7 cane, 2 wheelchair, 2 stretcher, 1 patient-driver.
