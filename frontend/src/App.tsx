import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react';
import type { CSSProperties, ReactNode } from 'react';
import L from 'leaflet';
import type { FeatureCollection, GeoJsonObject } from 'geojson';
import OperationsPrototype from './OperationsPrototype';
import type { NetworkScenarioResult } from './api';

/* ──────────────────────────────────────────────────────────────
   Configuration
   ────────────────────────────────────────────────────────────── */

// Backend base URL. Defaults to empty string so relative /api/... routes use Vite's dev proxy or same-origin host.
// Set VITE_API_URL in .env if the backend runs on a separate origin.
const API_BASE = ((import.meta.env.VITE_API_URL as string | undefined) ?? '').replace(/\/$/, '');

// CARTO needs a free key for raster tiles. Without one, "Dark" falls back to
// OpenStreetMap tiles darkened with a CSS filter.
const CARTO_KEY = import.meta.env.VITE_CARTO_KEY as string | undefined;

// Free, keyless public data read live in the browser (no data is stored or invented):
//  • Open-Meteo Flood API   → GloFAS river discharge (Copernicus Emergency Management Service)
//  • Open-Meteo Elevation   → Copernicus DEM GLO-90
//  • Open-Meteo Forecast    → rainfall, last 14 days + 7-day forecast
//  • NASA GIBS (WMTS)       → MODIS Terra true-colour imagery, one image per day
const OPEN_METEO = 'https://api.open-meteo.com';
const OPEN_METEO_FLOOD = 'https://flood-api.open-meteo.com';
const GIBS_MODIS =
  'https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/MODIS_Terra_CorrectedReflectance_TrueColor/default';

const PROJECT_TAG = 'WFEO 2027 · Challenge 4';
const FALLBACK = { name: 'Savar', country: 'Bangladesh', lat: 23.85, lng: 90.26, zoom: 12 };
const AMBER = '#e8a63d';

/* ──────────────────────────────────────────────────────────────
   Types
   ────────────────────────────────────────────────────────────── */

type TabId = 'project' | 'layers' | 'measure' | 'scenarios';
type ToolId = 'pointer' | 'pan' | 'distance' | 'area' | 'radius';
type BasemapId = 'dark' | 'light' | 'satellite' | 'modis';
type BackendState = 'checking' | 'online' | 'static';
type ApiLayer = 'study-area' | 'roads' | 'intersections' | 'facilities' | 'waterways' | 'waterbodies' | 'flow-sensitive-10ha' | 'flow-stable-10ha' | 'flow-sensitive-100ha' | 'flow-stable-100ha' | 'roads-flow-sensitive-10ha' | 'roads-flow-stable-10ha' | 'water-level-stations' | 'reported-floods' | 'bhayli-reported-waterlogging';
type InspTab = 'inspect' | 'hydro' | 'data';
type Tone = 'ok' | 'warn' | 'bad' | 'off';

// GET /api/datasets
interface DatasetItem {
  study_id?: string;
  candidate_id: string;
  name: string;
  country?: string;
  run_id: string;
  run_ids: string[];
  data_origin: string;
  retrieved_utc: string;
  study_area_km2: number;
  metric_crs?: string;
  center_lat_lng?: [number, number];
  bbox_wsen?: [number, number, number, number];
  boundary_status?: string;
  integrity: string;
  integrity_errors?: string[];
  domain_availability?: Record<string, boolean>;
  domain_integrity?: Record<string, string>;
  available_layers?: string[];
  layer_integrity?: Record<string, string>;
  layer_feature_counts?: Record<string, number>;
  unavailable_layers?: Record<string, string>;
  malformed_layers?: Record<string, string>;
}
interface DatasetList {
  datasets: DatasetItem[];
  skipped_manifests: { file: string; reason: string }[];
  hint: string | null;
}

const STATIC_DATA_BASE = 'https://raw.githubusercontent.com/bhavyatuhin/wfeo/main/';
const STATIC_DATASET_LIST: DatasetList = {
  datasets: [
    {
      study_id: 'savar', candidate_id: 'savar', name: 'Savar, Bangladesh', country: 'Bangladesh',
      run_id: 'static-main', run_ids: ['static-main'], data_origin: 'derived',
      retrieved_utc: '2026-12-08T00:00:00Z', study_area_km2: 14,
      center_lat_lng: [23.84713, 90.25718], bbox_wsen: [90.236, 23.828, 90.278, 23.866],
      integrity: 'partial',
      available_layers: ['study-area','roads','intersections','facilities','waterways','waterbodies','flow-sensitive-10ha','flow-stable-10ha','flow-sensitive-100ha','flow-stable-100ha','roads-flow-sensitive-10ha','roads-flow-stable-10ha'],
    },
    {
      study_id: 'bhayli', candidate_id: 'bhayli', name: 'Bhayli, Vadodara, India', country: 'India',
      run_id: 'static-main', run_ids: ['static-main'], data_origin: 'derived',
      retrieved_utc: '2026-12-08T00:00:00Z', study_area_km2: 14,
      center_lat_lng: [22.29052, 73.12697], bbox_wsen: [73.106, 22.271, 73.147, 22.310],
      integrity: 'partial',
      available_layers: ['study-area','roads','intersections','facilities','waterways','waterbodies','flow-sensitive-10ha','flow-stable-10ha','flow-sensitive-100ha','flow-stable-100ha','roads-flow-sensitive-10ha','roads-flow-stable-10ha'],
    },
  ],
  skipped_manifests: [],
  hint: 'Static repository data mode. API summaries and live network recomputation are unavailable.',
};

// GET /api/datasets/{id}/summary (only the parts this UI reads)
interface Summary {
  study_id?: string;
  name?: string;
  country?: string;
  data_origin: string;
  banner: string | null;
  acquisition?: { retrieved_utc?: string };
  coverage?: {
    study_area_km2?: number;
    study_bbox_wsen?: [number, number, number, number];
    center_lat_lng?: [number, number];
    metric_crs?: string;
  };
  domain_availability?: Record<string, boolean>;
  domain_integrity?: Record<string, string>;
  available_layers?: string[];
  layer_integrity?: Record<string, string>;
  layer_feature_counts?: Record<string, number>;
  unavailable_layers?: Record<string, string>;
  malformed_layers?: Record<string, string>;
  integrity_errors?: string[];
  counts?: {
    study_area?: {
      road_segments?: number | null;
      total_road_length_km?: number | null;
      intersections?: number | null;
      facilities_total?: number | null;
      facilities?: Record<string, number> | null;
      connected_components?: number | null;
      largest_component_share?: number | null;
      waterways_count?: number | null;
      waterbodies_count?: number | null;
      waterway_length_km?: number | null;
    };
  };
  verification?: { status?: string };
  integrity?: { status?: string };
  evidence?: Record<string, string>;
  layers?: Record<string, { label?: string; note?: string; data_kind?: string; evidence_class?: string }>;
  warnings?: string[];
  limitations?: string[];
}

interface LayerDef {
  id: string;
  name: string;
  api: ApiLayer | null; // null = no backend layer exists yet
  hint?: string;
  localPath?: string;
  studyId?: string;
  staticPaths?: Partial<Record<'savar' | 'bhayli', string>>;
  wmsUrl?: string;
  wmsLayers?: string;
}

interface Measurement {
  title: string;
  value: string;
  detail: string;
}

interface LegendItem {
  name: string;
  color: string;
}

interface PickedFeature {
  layer: string;
  props: Record<string, unknown>;
}

// Live hydrology for one point
interface Series {
  time: string[];
  values: (number | null)[];
  todayIdx: number;
}
interface Hydro {
  elevation: number | null;
  discharge: Series | null;
  rain: Series | null;
  errors: Partial<Record<'elevation' | 'discharge' | 'rain', string>>;
}
interface HydroState {
  status: 'idle' | 'loading' | 'ready';
  data: Hydro | null;
}

/* ──────────────────────────────────────────────────────────────
   Static data
   ────────────────────────────────────────────────────────────── */

const LAYERS: LayerDef[] = [
  { id: 'study-area', name: 'Study-area boundary', api: 'study-area', staticPaths: { savar: STATIC_DATA_BASE + 'data/boundaries/savar_study_area.geojson', bhayli: STATIC_DATA_BASE + 'data/boundaries/bhayli_study_area.geojson' } },
  { id: 'roads', name: 'Road network used in scenario analysis', api: 'roads', staticPaths: { savar: STATIC_DATA_BASE + 'data/processed/transport_network/savar_roads_enriched.geojson', bhayli: STATIC_DATA_BASE + 'data/processed/bhayli/transport_network/bhayli_roads_buffer_2km.geojson' }, hint: 'This layer matches the network used by closure recomputation: Savar uses its enriched study-area graph; Bhayli uses its 2 km context-buffer graph. Road presence is not proof of flood exposure or passability.' },
  { id: 'intersections', name: 'Road nodes / intersections', api: 'intersections', staticPaths: { savar: STATIC_DATA_BASE + 'data/processed/transport_network/savar_road_nodes_enriched.geojson', bhayli: STATIC_DATA_BASE + 'data/processed/bhayli/transport_network/bhayli_road_nodes.geojson' } },
  { id: 'facilities', name: 'Essential facilities', api: 'facilities', staticPaths: { savar: STATIC_DATA_BASE + 'data/processed/essential_facilities/savar_healthcare_facilities_enriched.geojson', bhayli: STATIC_DATA_BASE + 'data/processed/bhayli/essential_facilities/bhayli_healthcare_facilities.geojson' } },
  { id: 'waterways', name: 'Mapped waterways', api: 'waterways', staticPaths: { savar: STATIC_DATA_BASE + 'data/processed/savar/hydrology/waterways.geojson', bhayli: STATIC_DATA_BASE + 'data/processed/bhayli/hydrology/waterways.geojson' } },
  { id: 'waterbodies', name: 'Mapped waterbodies', api: 'waterbodies', staticPaths: { savar: STATIC_DATA_BASE + 'data/processed/savar/hydrology/waterbodies.geojson', bhayli: STATIC_DATA_BASE + 'data/processed/bhayli/hydrology/waterbodies.geojson' } },
  { id: 'flow-stable-100ha', name: 'Stable flow corridors · 100 ha', api: 'flow-stable-100ha', staticPaths: { savar: STATIC_DATA_BASE + 'data/processed/savar/hydrology_robustness/stable_100ha.geojson', bhayli: STATIC_DATA_BASE + 'data/processed/bhayli/hydrology_robustness/stable_100ha.geojson' }, hint: 'Terrain-derived D8 flow-concentration screening retained across tested depression-conditioning scenarios. Not observed flood extent.' },
  { id: 'flow-sensitive-100ha', name: 'Conditioning-sensitive flow corridors · 100 ha', api: 'flow-sensitive-100ha', staticPaths: { savar: STATIC_DATA_BASE + 'data/processed/savar/hydrology_robustness/sensitive_100ha.geojson', bhayli: STATIC_DATA_BASE + 'data/processed/bhayli/hydrology_robustness/sensitive_100ha.geojson' }, hint: 'Broader terrain-derived D8 flow screening that changes under tested depression-conditioning scenarios. Not observed flood extent.' },
  { id: 'flow-stable-10ha', name: 'Stable flow corridors · 10 ha', api: 'flow-stable-10ha', staticPaths: { savar: STATIC_DATA_BASE + 'data/processed/savar/hydrology_robustness/stable_10ha.geojson', bhayli: STATIC_DATA_BASE + 'data/processed/bhayli/hydrology_robustness/stable_10ha.geojson' }, hint: 'Higher-resolution terrain-derived D8 flow-concentration screening retained across tested depression-conditioning scenarios. Not observed flood extent.' },
  { id: 'flow-sensitive-10ha', name: 'Conditioning-sensitive flow corridors · 10 ha', api: 'flow-sensitive-10ha', staticPaths: { savar: STATIC_DATA_BASE + 'data/processed/savar/hydrology_robustness/sensitive_10ha.geojson', bhayli: STATIC_DATA_BASE + 'data/processed/bhayli/hydrology_robustness/sensitive_10ha.geojson' }, hint: 'Higher-resolution terrain-derived D8 flow screening that changes under tested depression-conditioning scenarios. Not observed flood extent.' },
  { id: 'roads-flow-stable-10ha', name: 'Roads intersecting stable flow corridors', api: 'roads-flow-stable-10ha', staticPaths: { savar: STATIC_DATA_BASE + 'data/processed/savar/hydrology_robustness/transport_evidence/roads_stable_10ha.geojson', bhayli: STATIC_DATA_BASE + 'data/processed/bhayli/hydrology_robustness/transport_evidence/roads_stable_10ha.geojson' }, hint: 'Mapped road segments intersecting stable terrain-derived flow corridors; investigation candidates, not confirmed flooded roads.' },
  { id: 'roads-flow-sensitive-10ha', name: 'Roads intersecting sensitive flow corridors', api: 'roads-flow-sensitive-10ha', staticPaths: { savar: STATIC_DATA_BASE + 'data/processed/savar/hydrology_robustness/transport_evidence/roads_sensitive_10ha.geojson', bhayli: STATIC_DATA_BASE + 'data/processed/bhayli/hydrology_robustness/transport_evidence/roads_sensitive_10ha.geojson' }, hint: 'Mapped road segments intersecting conditioning-sensitive terrain-derived flow corridors; investigation candidates, not confirmed flooded roads.' },
  { id: 'water-level-stations', name: 'BWDB river gauge station (SW69)', api: 'water-level-stations', localPath: '/data/bwdb_sw69_savar_station.geojson', studyId: 'savar', hint: 'Savar only · official tidal Dhaleswari river gauge metadata; data availability dates are known, but the time series is not yet acquired. River-stage context, not a local drain or street-water sensor.' },
  { id: 'reported-floods', name: 'Reported road waterlogging (2023)', api: 'reported-floods', localPath: '/data/savar_reported_waterlogging_evidence_2023.geojson', studyId: 'savar', hint: 'Savar only · media-reported event near Savar bus stand; landmark-based location proxy, not a surveyed flood polygon.' },
  { id: 'bhayli-reported-waterlogging', name: 'Bhayli TP-3/TP-4 waterlogging context (2019)', api: 'bhayli-reported-waterlogging', localPath: '/data/bhayli_tp3_tp4_waterlogging_context_2019.geojson', studyId: 'bhayli', hint: 'Area-level media report only · RERA parcel points are representative anchors, nearby roads are candidates, not confirmed flooded road locations.' },
  {
    id: 'gfm-observed-floods',
    name: 'Copernicus GFM observed flood extent (Sentinel-1)',
    api: null,
    wmsUrl: 'https://geoserver.gfm.eodc.eu/geoserver/gfm/wms',
    wmsLayers: 'gfm:observed_flood_extent_group_layer',
    hint: 'External satellite-derived flood observations from Copernicus Global Flood Monitoring. A transparent map on a date may mean no mapped flood product for this area/date. Compare with local evidence; SAR can miss water under dense urban fabric or vegetation.',
  },
];

const STACK_ORDER: ApiLayer[] = ['study-area', 'flow-stable-100ha', 'flow-sensitive-100ha', 'flow-stable-10ha', 'flow-sensitive-10ha', 'waterbodies', 'waterways', 'roads', 'roads-flow-stable-10ha', 'roads-flow-sensitive-10ha', 'water-level-stations', 'reported-floods', 'bhayli-reported-waterlogging', 'intersections', 'facilities'];
const FEATURE_TITLE: Record<ApiLayer, string> = {
  'study-area': 'Study area',
  roads: 'Road segment',
  intersections: 'Road node',
  facilities: 'Facility',
  waterways: 'Waterway',
  waterbodies: 'Waterbody',
  'water-level-stations': 'BWDB river gauge station',
  'reported-floods': 'Reported flood evidence',
  'bhayli-reported-waterlogging': 'Bhayli reported waterlogging context',
  'flow-sensitive-10ha': 'Conditioning-sensitive 10 ha flow corridor',
  'flow-stable-10ha': 'Conditioning-stable 10 ha flow corridor',
  'flow-sensitive-100ha': 'Conditioning-sensitive 100 ha flow corridor',
  'flow-stable-100ha': 'Conditioning-stable 100 ha flow corridor',
  'roads-flow-sensitive-10ha': 'Road / sensitive flow-corridor intersection',
  'roads-flow-stable-10ha': 'Road / stable flow-corridor intersection',
};

const TABS: { id: TabId; label: string; title: string; sub: string }[] = [
  { id: 'project', label: 'Map', title: 'Study-area map', sub: 'Separate case-study boundaries and mapped infrastructure context' },
  { id: 'layers', label: 'Layers', title: 'Layers', sub: 'Data layers and connection status' },
  { id: 'measure', label: 'Measure', title: 'Measure', sub: 'Distance, area and radius on the map' },
  { id: 'scenarios', label: 'Operations', title: 'Incident operations', sub: 'Demonstrate a human-supervised alert and access-continuity workflow' },
];

const INSP_TABS: { id: InspTab; label: string }[] = [
  { id: 'inspect', label: 'Inspect' },
  { id: 'hydro', label: 'Hydrology' },
  { id: 'data', label: 'Dataset' },
];

const TOOL_META: Record<ToolId, { label: string; hint: string }> = {
  pointer: { label: 'Pointer', hint: 'Click the map or a feature to inspect it' },
  pan: { label: 'Pan', hint: 'Drag to move the map' },
  distance: { label: 'Measure distance', hint: 'Click to add vertices · Esc to clear' },
  area: { label: 'Measure area', hint: 'Click at least three points · Esc to clear' },
  radius: { label: 'Radius', hint: 'Click the centre, then click again to set the radius' },
};
const TOOL_ORDER: ToolId[] = ['pointer', 'pan', 'distance', 'area', 'radius'];

const BASEMAPS: { id: BasemapId; label: string }[] = [
  { id: 'dark', label: 'Dark' },
  { id: 'light', label: 'Light' },
  { id: 'satellite', label: 'Satellite' },
  { id: 'modis', label: 'NASA MODIS (daily)' },
];

// Map colours per basemap so roads stay readable on dark, light and satellite tiles
const PALETTE = {
  dark: { area: '#5cc8e4', node: '#9fe0f0', roads: ['#f3f8fb', '#d3e6f0', '#a5c9db', '#7aa9c1', '#56788b'] },
  light: { area: '#0b6f8f', node: '#1d5f7a', roads: ['#0a2231', '#143a52', '#25536f', '#3d7090', '#6b93ab'] },
};
const palette = (b: BasemapId) => (b === 'light' ? PALETTE.light : PALETTE.dark);

const ROAD_TIER: Record<string, number> = { motorway: 0, trunk: 0, primary: 1, secondary: 2, tertiary: 3 };
const ROAD_WIDTH = [3.6, 3, 2.5, 2, 1.3];

// Facility categories use a separate hue set; flood-severity colours are kept for flood layers
const FACILITY_COLORS: Record<string, string> = {
  hospital: '#f08fb3',
  clinic: '#c79df5',
  centre: '#e8c468',
  fire_station: '#f2a06f',
  police: '#8fb4f2',
  school: '#6fd6b2',
};
const facilityColor = (cat: string) => FACILITY_COLORS[cat] ?? '#b8c4cc';

const FEATURE_LABELS: [string, string][] = [
  ['name', 'Name'],
  ['category', 'Category'],
  ['facility_category', 'Category'],
  ['road_class', 'Road class'],
  ['highway', 'OSM highway tag'],
  ['waterway', 'Waterway tag'],
  ['natural', 'Natural tag'],
  ['water', 'Water tag'],
  ['station_id', 'BWDB station ID'],
  ['river', 'River'],
  ['tidal_status', 'Tidal status'],
  ['first_data_date', 'First available observation'],
  ['last_data_date', 'Last available observation'],
  ['source_agency', 'Source agency'],
  ['source_title', 'Source record'],
  ['availability_report_print_date', 'Availability report date'],
  ['study_center_distance_m', 'Distance from study centre (m)'],
  ['distance_to_n5_reported_event_m', 'Distance from N5 event landmark (m)'],
  ['role', 'Station role'],
  ['limitations', 'Limitations'],
  ['maxspeed', 'Max speed'],
  ['lanes', 'Lanes'],
  ['oneway', 'One-way'],
  ['surface', 'Surface'],
  ['length_m_utm', 'Length'],
  ['length_inside_m', 'Clipped length'],
  ['length_km', 'Length (km)'],
  ['area_ha', 'Area (ha)'],
  ['osm_type', 'OSM type'],
  ['osm_id', 'OSM id'],
  ['id', 'OSM id'],
  ['osm_way_ids', 'OSM way'],
  ['in_study_area', 'Inside study area'],
  ['event_date', 'Reported event date'],
  ['reported_location', 'Reported location'],
  ['reported_condition', 'Reported condition'],
  ['road_name', 'Road name'],
  ['road_ref', 'Road reference'],
  ['distance_from_landmark_m', 'Landmark-to-road distance (m)'],
  ['evidence_class', 'Evidence class'],
  ['source_url', 'Source URL'],
  ['nearest_sensitive_10ha_road_corridor_m', 'Nearest sensitive 10 ha road corridor'],
  ['nearest_stable_10ha_road_corridor_m', 'Nearest stable 10 ha road corridor'],
  ['nearest_sensitive_100ha_road_corridor_m', 'Nearest sensitive 100 ha road corridor'],
  ['nearest_stable_100ha_road_corridor_m', 'Nearest stable 100 ha road corridor'],
  ['nearest_mapped_osm_waterway_m', 'Nearest mapped OSM waterway'],
  ['terrain_context_note', 'Terrain-context limitation'],
  ['reported_area', 'Reported area'],
  ['location_source', 'Location source'],
  ['location_reference_url', 'Parcel coordinate reference'],
  ['distance_from_area_anchor_m', 'Distance from area anchor (m)'],
  ['screening_relation', 'Screening relation'],
  ['not_confirmed_flooded', 'Confirmed flooded road?'],
  ['terrain_intersect_length_m', 'Road length in sensitive corridor (m)'],
];

const SOURCES: { name: string; what: string; href: string }[] = [
  {
    name: 'GloFAS river discharge',
    what: 'Copernicus Emergency Management Service, read through Open-Meteo (CC BY 4.0)',
    href: 'https://open-meteo.com/en/docs/flood-api',
  },
  {
    name: 'Copernicus DEM GLO-90',
    what: 'Terrain elevation at 90 m, read through Open-Meteo',
    href: 'https://open-meteo.com/en/docs/elevation-api',
  },
  { name: 'Rainfall', what: 'Open-Meteo weather forecast API (free, non-commercial use)', href: 'https://open-meteo.com/en/docs' },
  {
    name: 'MODIS Terra true colour',
    what: 'NASA EOSDIS GIBS, one global image per day',
    href: 'https://wiki.earthdata.nasa.gov/x/mgnXCw',
  },
  {
    name: 'Copernicus GFM flood extent',
    what: 'Sentinel-1 observed flood extent. Needs a free GFM account, so it is not connected yet',
    href: 'https://portal.gfm.eodc.eu/',
  },
];

/* ──────────────────────────────────────────────────────────────
   Helpers
   ────────────────────────────────────────────────────────────── */

const OSM_ATTR = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';

const reducedMotion = () =>
  typeof window !== 'undefined' &&
  typeof window.matchMedia === 'function' &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const isoDay = (offsetDays: number) => new Date(Date.now() + offsetDays * 86400000).toISOString().slice(0, 10);

function makeBasemap(id: BasemapId, modisDate: string): L.TileLayer {
  if (id === 'modis') {
    // GIBS rows/columns are {z}/{y}/{x}; native zoom stops at 9, Leaflet scales beyond that
    return L.tileLayer(`${GIBS_MODIS}/${modisDate}/GoogleMapsCompatible_Level9/{z}/{y}/{x}.jpg`, {
      maxNativeZoom: 9,
      maxZoom: 16,
      attribution: 'Imagery &copy; NASA EOSDIS GIBS / MODIS Terra',
    });
  }
  if (id === 'satellite') {
    return L.tileLayer(
      'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
      { maxZoom: 19, attribution: 'Tiles &copy; Esri &mdash; Maxar, Earthstar Geographics, GIS User Community' },
    );
  }
  if (id === 'dark' && CARTO_KEY) {
    return L.tileLayer(`https://basemaps.cartocdn.com/rastertiles/dark_all/{z}/{x}/{y}.png?key=${CARTO_KEY}`, {
      maxZoom: 20,
      attribution: `${OSM_ATTR}, &copy; <a href="https://carto.com/attributions">CARTO</a>`,
    });
  }
  return L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: OSM_ATTR,
    className: id === 'dark' ? 'tiles-night' : undefined,
  });
}

async function readError(res: Response): Promise<string> {
  let detail = res.statusText;
  try {
    const body = (await res.json()) as { detail?: unknown; reason?: unknown };
    if (typeof body.detail === 'string') detail = body.detail;
    else if (typeof body.reason === 'string') detail = body.reason;
  } catch {
    /* body was not JSON */
  }
  return `${res.status} ${detail}`;
}

// Calls your backend
async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, { signal });
  if (!res.ok) throw new Error(await readError(res));
  return (await res.json()) as T;
}

// Calls a public third-party API by absolute URL
async function getLocalJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(path, { signal });
  if (!res.ok) throw new Error(await readError(res));
  return (await res.json()) as T;
}

async function getExternal<T>(url: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, { signal });
  if (!res.ok) throw new Error(await readError(res));
  return (await res.json()) as T;
}

const errText = (e: unknown) => (e instanceof Error ? e.message : String(e));

const fmtLat = (v: number) => `${Math.abs(v).toFixed(5)}° ${v >= 0 ? 'N' : 'S'}`;
const fmtLng = (v: number) => `${Math.abs(v).toFixed(5)}° ${v >= 0 ? 'E' : 'W'}`;
const fmtCentre = (lat: number, lng: number) => `${lat.toFixed(3)}° N, ${lng.toFixed(3)}° E`;
const fmtShare = (v: unknown) => (typeof v === 'number' ? `${(v <= 1 ? v * 100 : v).toFixed(1)}%` : '—');
const fmtNum = (v: number, d = 0) => v.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });

function fmtDate(iso?: string): string {
  if (!iso) return '—';
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : `${d.toISOString().slice(0, 16).replace('T', ' ')} UTC`;
}

function fmtShortDate(day: string): string {
  const d = new Date(`${day}T00:00:00Z`);
  return Number.isNaN(d.getTime()) ? day : d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
}

function fmtDistance(m: number): string {
  return m < 1000 ? `${m.toFixed(0)} m` : `${(m / 1000).toFixed(2)} km`;
}

function fmtArea(m2: number): string {
  if (m2 < 1e4) return `${m2.toFixed(0)} m²`;
  if (m2 < 1e6) return `${(m2 / 1e4).toFixed(2)} ha`;
  return `${(m2 / 1e6).toFixed(2)} km²`;
}

function fmtProp(key: string, v: unknown): string {
  if (v === null || v === undefined || v === '') return '—';
  if ((key === 'length_m_utm' || key === 'length_inside_m') && typeof v === 'number') return fmtDistance(v);
  if (key === 'length_km' && typeof v === 'number') return `${v.toFixed(3)} km`;
  if (key === 'area_ha' && typeof v === 'number') return `${v.toFixed(2)} ha`;
  if (typeof v === 'boolean') return v ? 'Yes' : 'No';
  if (Array.isArray(v)) return v.join(', ');
  return String(v);
}

// Round an axis maximum up to 1, 2 or 5 × 10ⁿ
function niceCeil(v: number): number {
  if (v <= 0) return 1;
  const p = Math.pow(10, Math.floor(Math.log10(v)));
  const f = v / p;
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * p;
}

// Spherical polygon area (m²) for a ring of lat/lng points
function ringArea(pts: L.LatLng[]): number {
  const n = pts.length;
  if (n < 3) return 0;
  const R = 6378137;
  const rad = Math.PI / 180;
  let sum = 0;
  for (let i = 0; i < n; i++) {
    const p1 = pts[i];
    const p2 = pts[(i + 1) % n];
    sum += (p2.lng - p1.lng) * rad * (2 + Math.sin(p1.lat * rad) + Math.sin(p2.lat * rad));
  }
  return Math.abs((sum * R * R) / 2);
}

function pathLength(pts: L.LatLng[], closed = false): number {
  let m = 0;
  for (let i = 1; i < pts.length; i++) m += pts[i - 1].distanceTo(pts[i]);
  if (closed && pts.length > 2) m += pts[pts.length - 1].distanceTo(pts[0]);
  return m;
}

const layerKey = (cid: string, rid: string, id: string) => `${cid}|${rid}|${id}`;
const easeOut = (t: number) => 1 - Math.pow(1 - t, 3);

/* ---- data layer styling (k = 0…1 is the fade-in factor) ---- */

type StyleFn = (feature?: { properties?: unknown }) => L.PathOptions;

function styleFor(id: ApiLayer, basemap: BasemapId, k = 1): StyleFn {
  const pal = palette(basemap);
  const props = (f?: { properties?: unknown }) => (f?.properties ?? {}) as Record<string, unknown>;
  const outside = (p: Record<string, unknown>) => p.in_study_area === false || p.in_study_area === 0 || p.in_study_area === 'False';

  if (id === 'study-area') {
    return () => ({ color: pal.area, weight: 2, dashArray: '7 5', fill: false, opacity: 0.95, className: 'study-outline' });
  }
  if (id === 'flow-sensitive-10ha' || id === 'flow-sensitive-100ha') {
    return () => ({ color: '#f97316', weight: 1.4, opacity: 0.9 * k, fillColor: '#f97316', fillOpacity: (id === 'flow-sensitive-10ha' ? 0.20 : 0.11) * k, lineJoin: 'round' });
  }
  if (id === 'flow-stable-10ha' || id === 'flow-stable-100ha') {
    return () => ({ color: '#22c55e', weight: 1.5, opacity: 0.95 * k, fillColor: '#22c55e', fillOpacity: (id === 'flow-stable-10ha' ? 0.24 : 0.13) * k, lineJoin: 'round' });
  }
  if (id === 'roads-flow-sensitive-10ha') {
    return () => ({ color: '#fb923c', weight: 4.2, opacity: 0.98 * k, lineCap: 'round', lineJoin: 'round', dashArray: '5 2' });
  }
  if (id === 'roads-flow-stable-10ha') {
    return () => ({ color: '#4ade80', weight: 4, opacity: 0.98 * k, lineCap: 'round', lineJoin: 'round' });
  }
  if (id === 'waterways') {
    return () => ({ color: '#4db6e5', weight: 2.4, opacity: 0.9 * k, lineCap: 'round', lineJoin: 'round' });
  }
  if (id === 'water-level-stations') {
    return () => ({ radius: 8, color: '#f8fafc', weight: 2, fillColor: '#2563eb', fillOpacity: 1 * k, opacity: k } as L.PathOptions);
  }
  if (id === 'reported-floods') {
    return (f) => {
      const role = String(props(f).feature_role ?? '');
      if (role.includes('landmark')) return { radius: 8, color: '#fff4e8', weight: 2, fillColor: '#f05a4f', fillOpacity: 1 } as L.PathOptions;
      if (role.includes('road_reference')) return { radius: 7, color: '#fff4e8', weight: 2, fillColor: '#f0a43a', fillOpacity: 1 } as L.PathOptions;
      return { color: '#f05a4f', weight: 5, opacity: 1, lineCap: 'round', lineJoin: 'round', dashArray: '5 3' };
    };
  }
  if (id === 'bhayli-reported-waterlogging') {
    return (f) => {
      const role = String(props(f).feature_role ?? '');
      if (role === 'area_report_anchor') return { radius: 8, color: '#fff4e8', weight: 2, fillColor: '#e6a23c', fillOpacity: 1 } as L.PathOptions;
      if (role === 'terrain_sensitive_road_candidate') return { color: '#a78bfa', weight: 5, opacity: 1, lineCap: 'round', dashArray: '4 3' };
      return { color: '#e6a23c', weight: 4, opacity: 0.95, lineCap: 'round', dashArray: '3 4' };
    };
  }
  if (id === 'waterbodies') {
    return () => ({ color: '#4db6e5', weight: 1.2, opacity: 0.85 * k, fillColor: '#2d8db8', fillOpacity: 0.28 * k });
  }
  if (id === 'roads') {
    return (f) => {
      const p = props(f);
      const roadClass = String(p.road_class ?? p.highway ?? '');
      const tier = ROAD_TIER[roadClass] ?? 4;
      return {
        color: pal.roads[tier],
        weight: ROAD_WIDTH[tier],
        opacity: (outside(p) ? 0.35 : 0.92) * k, // buffer ring is dimmed
        lineCap: 'round',
        lineJoin: 'round',
      };
    };
  }
  if (id === 'facilities') {
    return (f) => {
      const p = props(f);
      const out = outside(p);
      return {
        radius: (out ? 4 : 5.5) * (0.45 + 0.55 * k),
        color: '#0a1118',
        weight: 1.2,
        opacity: k,
        fillColor: facilityColor(String(p.category ?? p.facility_category ?? 'other')),
        fillOpacity: (out ? 0.5 : 0.95) * k,
      } as L.PathOptions;
    };
  }
  return () => ({ radius: 2.6, stroke: false, fillColor: pal.node, fillOpacity: 0.85 * k } as L.PathOptions);
}

interface BuildCtx {
  canvas: L.Canvas | null;
  svg: L.SVG | null;
  basemap: BasemapId;
  animate: boolean;
  onFeature: (layerTitle: string, props: Record<string, unknown>) => void;
}

function buildGeo(id: ApiLayer, fc: FeatureCollection, ctx: BuildCtx): { layer: L.GeoJSON; legend?: LegendItem[] } {
  // The boundary is drawn as SVG so CSS can animate its dashes; everything else shares one canvas
  const renderer = (id === 'study-area' || id === 'reported-floods' || id === 'bhayli-reported-waterlogging' ? ctx.svg ?? ctx.canvas : ctx.canvas) ?? undefined;
  let legend: LegendItem[] | undefined;
  let pointToLayer: L.GeoJSONOptions['pointToLayer'];

  if (id === 'facilities') {
    const cats = Array.from(
      new Set(fc.features.map((f) => String(f.properties?.category ?? f.properties?.facility_category ?? 'other'))),
    ).sort();
    legend = cats.map((name) => ({ name, color: facilityColor(name) }));
  }
  if (id === 'facilities' || id === 'intersections' || id === 'water-level-stations' || id === 'reported-floods' || id === 'bhayli-reported-waterlogging') {
    pointToLayer = (_f, ll) => L.circleMarker(ll, { renderer });
  }

  const options: L.GeoJSONOptions & L.PathOptions = {
    renderer,
    interactive: id !== 'study-area',
    style: styleFor(id, ctx.basemap, ctx.animate ? 0 : 1),
    pointToLayer,
    onEachFeature: (feature, lyr) => {
      if (id === 'study-area') return;
      lyr.on('click', () => ctx.onFeature(FEATURE_TITLE[id], (feature.properties ?? {}) as Record<string, unknown>));
    },
  };
  return { layer: L.geoJSON(fc as unknown as GeoJsonObject, options), legend };
}

// Fade (and for facilities, grow) a freshly loaded layer in
function animateIn(layer: L.GeoJSON, id: ApiLayer, basemap: BasemapId): void {
  const start = performance.now();
  const dur = 750;
  let last = 0;
  const step = () => {
    const now = performance.now();
    const t = Math.max(0, Math.min(1, (now - start) / dur)); // clamped, see Count
    if (t === 1 || now - last > 32) {
      layer.setStyle(styleFor(id, basemap, easeOut(t)));
      last = now;
    }
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

/* ---- backend connection: /api/health checks service liveness; /api/datasets discovers study areas ---- */

function useBackend(): { state: BackendState; list: DatasetList | null; catalogError: string | null } {
  const [state, setState] = useState<BackendState>('checking');
  const [list, setList] = useState<DatasetList | null>(null);
  const [catalogError, setCatalogError] = useState<string | null>(null);
  const lastSig = useRef('');

  useEffect(() => {
    let alive = true;
    let checking = false;
    const check = async () => {
      if (!alive || checking) return;
      checking = true;
      try {
        // A free hosted backend may be asleep. Give its cold start time to finish
        // instead of declaring it offline after the previous six-second cutoff.
        const healthController = new AbortController();
        const healthTimer = window.setTimeout(() => healthController.abort(), 90_000);
        try {
          await getJson<{ status: string }>('/api/health', healthController.signal);
          if (!alive) return;
          setState('online');
        } catch {
          if (alive) { setList(STATIC_DATASET_LIST); setCatalogError(null); setState('static'); }
          return;
        } finally {
          window.clearTimeout(healthTimer);
        }

        const catalogController = new AbortController();
        const catalogTimer = window.setTimeout(() => catalogController.abort(), 60_000);
        try {
          const data = await getJson<DatasetList>('/api/datasets', catalogController.signal);
          if (!alive) return;
          const sig = JSON.stringify(data);
          if (sig !== lastSig.current) {
            lastSig.current = sig;
            setList(data);
          }
          setCatalogError(null);
        } catch (err: unknown) {
          if (alive) { setList(STATIC_DATASET_LIST); setCatalogError(`Live catalog unavailable; using committed repository data (${errText(err)}).`); }
        } finally {
          window.clearTimeout(catalogTimer);
        }
      } finally {
        checking = false;
      }
    };
    void check();
    const id = window.setInterval(() => void check(), 30_000);
    return () => {
      alive = false;
      window.clearInterval(id);
    };
  }, []);

  return { state, list, catalogError };
}

/* ---- live hydrology for one point (Copernicus-derived, via Open-Meteo) ---- */

const hydroCache = new Map<string, { at: number; data: Hydro }>();
const HYDRO_TTL = 15 * 60 * 1000;

function seriesOf(time: string[], values: (number | null)[], today: string, fallbackIdx: number): Series {
  const i = time.indexOf(today);
  return { time, values, todayIdx: i >= 0 ? i : Math.min(fallbackIdx, time.length - 1) };
}

async function fetchHydrology(lat: number, lng: number, signal: AbortSignal): Promise<Hydro> {
  const q = `latitude=${lat.toFixed(4)}&longitude=${lng.toFixed(4)}`;
  const PAST_Q = 60;
  const PAST_R = 14;

  const [el, fl, rn] = await Promise.allSettled([
    getExternal<{ elevation?: number[] }>(`${OPEN_METEO}/v1/elevation?${q}`, signal),
    getExternal<{ daily?: { time: string[]; river_discharge: (number | null)[] } }>(
      `${OPEN_METEO_FLOOD}/v1/flood?${q}&daily=river_discharge&past_days=${PAST_Q}&forecast_days=14`,
      signal,
    ),
    getExternal<{ utc_offset_seconds?: number; daily?: { time: string[]; precipitation_sum: (number | null)[] } }>(
      `${OPEN_METEO}/v1/forecast?${q}&daily=precipitation_sum&past_days=${PAST_R}&forecast_days=7&timezone=auto`,
      signal,
    ),
  ]);
  if (signal.aborted) throw new Error('aborted');

  const errors: Hydro['errors'] = {};
  let elevation: number | null = null;
  if (el.status === 'fulfilled') {
    const v = el.value.elevation?.[0];
    elevation = typeof v === 'number' ? v : null;
  } else errors.elevation = errText(el.reason);

  let discharge: Series | null = null;
  if (fl.status === 'fulfilled' && fl.value.daily) {
    discharge = seriesOf(fl.value.daily.time, fl.value.daily.river_discharge, isoDay(0), PAST_Q);
  } else if (fl.status === 'rejected') errors.discharge = errText(fl.reason);

  let rain: Series | null = null;
  if (rn.status === 'fulfilled' && rn.value.daily) {
    const localToday = new Date(Date.now() + (rn.value.utc_offset_seconds ?? 0) * 1000).toISOString().slice(0, 10);
    rain = seriesOf(rn.value.daily.time, rn.value.daily.precipitation_sum, localToday, PAST_R);
  } else if (rn.status === 'rejected') errors.rain = errText(rn.reason);

  return { elevation, discharge, rain, errors };
}

function useHydrology(lat: number, lng: number, enabled: boolean): { state: HydroState; reload: () => void } {
  const [state, setState] = useState<HydroState>({ status: 'idle', data: null });
  const [nonce, setNonce] = useState(0);
  const key = `${lat.toFixed(3)},${lng.toFixed(3)}`;

  useEffect(() => {
    if (!enabled) return;
    const cached = hydroCache.get(key);
    if (cached && Date.now() - cached.at < HYDRO_TTL) {
      setState({ status: 'ready', data: cached.data });
      return;
    }
    const ctl = new AbortController();
    setState({ status: 'loading', data: null });
    const timer = window.setTimeout(() => {
      fetchHydrology(lat, lng, ctl.signal)
        .then((data) => {
          hydroCache.set(key, { at: Date.now(), data });
          setState({ status: 'ready', data });
        })
        .catch(() => {
          if (!ctl.signal.aborted) {
            setState({
              status: 'ready',
              data: { elevation: null, discharge: null, rain: null, errors: { discharge: 'Could not reach Open-Meteo' } },
            });
          }
        });
    }, 350); // wait out rapid clicking before calling the API
    return () => {
      window.clearTimeout(timer);
      ctl.abort();
    };
  }, [key, enabled, nonce, lat, lng]);

  const reload = useCallback(() => {
    hydroCache.delete(key);
    setNonce((n) => n + 1);
  }, [key]);

  return { state, reload };
}

const reticleIcon = L.divIcon({ className: 'reticle', html: '<i></i>', iconSize: [30, 30], iconAnchor: [15, 15] });

/* ──────────────────────────────────────────────────────────────
   Icons (inline, no icon package needed)
   ────────────────────────────────────────────────────────────── */

function Svg({ children, size = 18 }: { children: ReactNode; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.6}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {children}
    </svg>
  );
}

const ToolIcon = ({ id }: { id: ToolId }) => {
  switch (id) {
    case 'pointer':
      return <Svg><path d="M5 3v16l4.5-4.5L13 21l2.5-1.2-3.3-6.3h6.3z" /></Svg>;
    case 'pan':
      return <Svg><path d="M12 3v18M3 12h18M12 3l-3 3M12 3l3 3M12 21l-3-3M12 21l3-3M3 12l3-3M3 12l3 3M21 12l-3-3M21 12l-3 3" /></Svg>;
    case 'distance':
      return <Svg><path d="M4 16 16 4l4 4L8 20z" /><path d="m8 12 2 2M11 9l2 2M14 6l2 2" /></Svg>;
    case 'area':
      return <Svg><path d="m6 7 11-3 3 9-7 7-8-4z" /><circle cx="6" cy="7" r="1" fill="currentColor" /><circle cx="17" cy="4" r="1" fill="currentColor" /><circle cx="20" cy="13" r="1" fill="currentColor" /><circle cx="13" cy="20" r="1" fill="currentColor" /><circle cx="5" cy="16" r="1" fill="currentColor" /></Svg>;
    case 'radius':
      return <Svg><circle cx="12" cy="12" r="8" /><path d="m12 12 5.6-5.6" /><circle cx="12" cy="12" r="1" fill="currentColor" /></Svg>;
  }
};

const IconPanelLeft = () => <Svg><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M9 4v16" /></Svg>;
const IconPanelRight = () => <Svg><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M15 4v16" /></Svg>;
const IconClose = () => <Svg size={16}><path d="m6 6 12 12M18 6 6 18" /></Svg>;
const IconPlus = () => <Svg><path d="M12 5v14M5 12h14" /></Svg>;
const IconMinus = () => <Svg><path d="M5 12h14" /></Svg>;
const IconTarget = () => <Svg><circle cx="12" cy="12" r="7" /><path d="M12 2v4M12 18v4M2 12h4M18 12h4" /></Svg>;
const IconFolder = () => <Svg size={15}><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" /></Svg>;
const IconPin = () => <Svg size={15}><path d="M12 21s7-6.2 7-11a7 7 0 1 0-14 0c0 4.8 7 11 7 11z" /><circle cx="12" cy="10" r="2.5" /></Svg>;
const IconBars = () => <Svg size={15}><path d="M5 20V10M12 20V4M19 20v-7" /></Svg>;
const IconExternal = () => <Svg size={12}><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" /></Svg>;

function GaugeMark() {
  // A hydrologist's staff gauge with a waterline that moves across it
  return (
    <svg className="brand-mark" width="24" height="24" viewBox="0 0 24 24" fill="none" strokeWidth="1.6" strokeLinecap="round" aria-hidden="true">
      <path d="M7 3v18M7 6h4M7 9h2.5M7 12h4M7 15h2.5M7 18h4" stroke="currentColor" />
      <path className="brand-wave" d="M-1 15c1.5-1.2 3-1.2 4.5 0s3 1.2 4.5 0 3-1.2 4.5 0 3 1.2 4.5 0 3-1.2 4.5 0 3 1.2 4.5 0 3-1.2 4.5 0 3 1.2 4.5 0" stroke="#5cc8e4" />
    </svg>
  );
}

/* ──────────────────────────────────────────────────────────────
   Presentational pieces
   ────────────────────────────────────────────────────────────── */

const BACKEND_LABEL: Record<BackendState, string> = {
  checking: 'Checking backend',
  online: 'Backend online',
  static: 'Workspace ready · static data',
};

function StatusPill({ state }: { state: BackendState }) {
  return (
    <span className="pill" data-state={state} role="status">
      <i className="dot" aria-hidden="true" />
      {BACKEND_LABEL[state]}
    </span>
  );
}

function Section({ title, aside, children }: { title: string; aside?: ReactNode; children: ReactNode }) {
  return (
    <section className="sec">
      <h3 className="sec-title">
        <span>{title}</span>
        {aside ? <span className="sec-aside">{aside}</span> : null}
      </h3>
      {children}
    </section>
  );
}

function Row({ k, children }: { k: string; children: ReactNode }) {
  return (
    <div className="kv-row">
      <dt>{k}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function Tag({ tone, children, title }: { tone: Tone; children: ReactNode; title?: string }) {
  return (
    <span className={`tag tag-${tone}`} title={title}>
      {children}
    </span>
  );
}

// A number that eases up to its value (and between values) instead of snapping
function Count({ value, digits = 0 }: { value: number | null | undefined; digits?: number }) {
  const [shown, setShown] = useState(0);
  const from = useRef(0);

  useEffect(() => {
    if (typeof value !== 'number') return;
    if (reducedMotion()) {
      from.current = value;
      setShown(value);
      return;
    }
    const a = from.current;
    const start = performance.now();
    let raf = 0;
    const tick = () => {
      // clamp: frame timestamps can sit slightly before `start`, which would make progress negative
      const t = Math.max(0, Math.min(1, (performance.now() - start) / 850));
      const v = a + (value - a) * easeOut(t);
      from.current = v;
      setShown(v);
      if (t < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value]);

  if (typeof value !== 'number') return <>—</>;
  return <>{fmtNum(shown, digits)}</>;
}

const integrityTone = (s?: string): Tone => (s === 'ok' ? 'ok' : s === 'partial' ? 'warn' : s ? 'bad' : 'off');
const verifyTone = (s?: string): Tone => (s === 'match' ? 'ok' : s === 'partial' || s === 'unavailable' ? 'warn' : s ? 'bad' : 'off');

/* ---- hydrology instruments ---- */

// Staff gauge whose water level rises to today's discharge as a share of the window maximum
function Gauge({ ratio }: { ratio: number }) {
  const uid = useId().replace(/:/g, '');
  const target = Math.max(0.03, Math.min(1, ratio));
  const [level, setLevel] = useState(0);
  const H = 128;

  useEffect(() => {
    const raf = requestAnimationFrame(() => setLevel(target));
    return () => cancelAnimationFrame(raf);
  }, [target]);

  return (
    <svg className="gauge" viewBox="0 0 92 148" role="img" aria-label={`Discharge is ${Math.round(target * 100)}% of the window maximum`}>
      <defs>
        <clipPath id={`${uid}-clip`}>
          <rect x="12" y="10" width="34" height={H} rx="5" />
        </clipPath>
      </defs>
      <rect className="gauge-tube" x="12" y="10" width="34" height={H} rx="5" />
      <g clipPath={`url(#${uid}-clip)`}>
        <g className="gauge-water" style={{ transform: `translateY(${(1 - level) * H}px)` }}>
          <path className="wave wave-b" d="M-40 12q10-7 20 0t20 0 20 0 20 0 20 0 20 0 20 0 20 0V160H-40Z" />
          <path className="wave wave-a" d="M-40 12q10-6 20 0t20 0 20 0 20 0 20 0 20 0 20 0 20 0V160H-40Z" />
        </g>
      </g>
      {[0, 0.25, 0.5, 0.75, 1].map((f) => (
        <g key={f} className="gauge-tick">
          <path d={`M48 ${10 + (1 - f) * H}h6`} />
          <text x="58" y={10 + (1 - f) * H + 3}>{Math.round(f * 100)}%</text>
        </g>
      ))}
    </svg>
  );
}

function DischargeChart({ series }: { series: Series }) {
  const { time, values, todayIdx } = series;
  const [hover, setHover] = useState<number | null>(null);
  const W = 276;
  const H = 116;
  const PL = 34;
  const PR = 8;
  const PT = 10;
  const PB = 18;
  const nums = values.filter((v): v is number => typeof v === 'number');
  const n = values.length;
  if (nums.length < 2 || n < 2) return <p className="note">No discharge series for this location.</p>;

  const top = niceCeil(Math.max(...nums));
  const x = (i: number) => PL + (i / (n - 1)) * (W - PL - PR);
  const y = (v: number) => PT + (1 - v / top) * (H - PT - PB);
  const base = H - PB;

  const runs: { i: number; v: number }[][] = [];
  let cur: { i: number; v: number }[] = [];
  values.forEach((v, i) => {
    if (typeof v === 'number') cur.push({ i, v });
    else if (cur.length) {
      runs.push(cur);
      cur = [];
    }
  });
  if (cur.length) runs.push(cur);

  const line = runs.map((r) => r.map((p, k) => `${k ? 'L' : 'M'}${x(p.i).toFixed(1)} ${y(p.v).toFixed(1)}`).join(' ')).join(' ');
  const area = runs
    .map(
      (r) =>
        `M${x(r[0].i).toFixed(1)} ${base} ` +
        r.map((p) => `L${x(p.i).toFixed(1)} ${y(p.v).toFixed(1)}`).join(' ') +
        ` L${x(r[r.length - 1].i).toFixed(1)} ${base} Z`,
    )
    .join(' ');

  const shown = hover ?? todayIdx;
  const shownVal = values[shown];
  const onMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * W;
    setHover(Math.max(0, Math.min(n - 1, Math.round(((px - PL) / (W - PL - PR)) * (n - 1)))));
  };
  const isFc = shown > todayIdx;

  return (
    <div className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} onPointerMove={onMove} onPointerLeave={() => setHover(null)} role="img" aria-label="River discharge, last 60 days and 14-day forecast">
        <defs>
          <linearGradient id="q-fill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#5cc8e4" stopOpacity="0.35" />
            <stop offset="1" stopColor="#5cc8e4" stopOpacity="0" />
          </linearGradient>
        </defs>
        {[0, 0.5, 1].map((f) => (
          <g key={f}>
            <path className="chart-grid" d={`M${PL} ${y(top * f)}H${W - PR}`} />
            <text className="chart-axis" x={PL - 5} y={y(top * f) + 3} textAnchor="end">{fmtNum(top * f)}</text>
          </g>
        ))}
        {todayIdx < n - 1 && <rect className="chart-fc" x={x(todayIdx)} y={PT} width={W - PR - x(todayIdx)} height={base - PT} />}
        <path className="chart-area" d={area} />
        <path className="chart-line" d={line} pathLength={1} />
        <path className="chart-today" d={`M${x(todayIdx)} ${PT}V${base}`} />
        {typeof shownVal === 'number' && (
          <g className="chart-cursor" style={{ transform: `translate(${x(shown)}px, ${y(shownVal)}px)` }}>
            <circle r="3.6" />
          </g>
        )}
        <text className="chart-axis" x={PL} y={H - 4}>{fmtShortDate(time[0])}</text>
        <text className="chart-axis" x={x(todayIdx) - 4} y={H - 4} textAnchor="end">today</text>
        <text className="chart-axis" x={W - PR} y={H - 4} textAnchor="end">{fmtShortDate(time[n - 1])}</text>
      </svg>
      <p className="chart-read">
        <span>{fmtShortDate(time[shown])}{isFc ? ' · forecast' : ''}</span>
        <b>{typeof shownVal === 'number' ? `${fmtNum(shownVal, shownVal < 10 ? 1 : 0)} m³/s` : '—'}</b>
      </p>
    </div>
  );
}

function RainBars({ series }: { series: Series }) {
  const { time, values, todayIdx } = series;
  const scaleMax = Math.max(20, ...values.map((v) => v ?? 0));
  const past = values.slice(0, todayIdx).reduce<number>((s, v) => s + (v ?? 0), 0);
  const ahead = values.slice(todayIdx).reduce<number>((s, v) => s + (v ?? 0), 0);
  return (
    <>
      <div className="rain-wrap">
        <span className="rain-scale">{scaleMax} mm</span>
        <div className="rain" role="img" aria-label="Daily rainfall, last 14 days and 7-day forecast">
          {values.map((v, i) => (
            <span
              key={time[i]}
              className={`rain-bar${i > todayIdx ? ' is-fc' : ''}${i === todayIdx ? ' is-today' : ''}`}
              style={{ '--h': `${((v ?? 0) / scaleMax) * 100}%`, '--d': `${i * 28}ms` } as CSSProperties}
              title={`${fmtShortDate(time[i])}: ${v == null ? '—' : `${v.toFixed(1)} mm`}`}
            />
          ))}
        </div>
      </div>
      <dl className="kv">
        <Row k="Past 14 days"><span className="num"><Count value={past} digits={1} /> mm</span></Row>
        <Row k="Next 7 days"><span className="num"><Count value={ahead} digits={1} /> mm</span></Row>
      </dl>
    </>
  );
}

function Skeleton({ h }: { h: number }) {
  return <div className="skeleton" style={{ height: h }} aria-hidden="true" />;
}

function HydroPane({
  state,
  refLabel,
  lat,
  lng,
  usingCentre,
  onReload,
}: {
  state: HydroState;
  refLabel: string;
  lat: number;
  lng: number;
  usingCentre: boolean;
  onReload: () => void;
}) {
  const loading = state.status !== 'ready';
  const d = state.data;
  const q = d?.discharge;
  const qNums = q ? q.values.filter((v): v is number => typeof v === 'number') : [];
  const qToday = q ? q.values[q.todayIdx] : null;
  const qMax = qNums.length ? Math.max(...qNums) : 0;
  let peak: { v: number; day: string } | null = null;
  if (q) {
    q.values.forEach((v, i) => {
      if (i > q.todayIdx && typeof v === 'number' && (!peak || v > peak.v)) peak = { v, day: q.time[i] };
    });
  }
  const anyError = d && Object.keys(d.errors).length > 0;

  return (
    <>
      <Section title="Reference point" aside={refLabel}>
        <dl className="kv">
          <Row k="Latitude"><span className="num">{fmtLat(lat)}</span></Row>
          <Row k="Longitude"><span className="num">{fmtLng(lng)}</span></Row>
          <Row k="Elevation">
            <span className="num">
              {loading ? '…' : d?.elevation != null ? <><Count value={d.elevation} /> m</> : '—'}
            </span>
          </Row>
        </dl>
        {usingCentre && <p className="note">Click the map with the Pointer tool to sample another location.</p>}
      </Section>

      <Section title="River discharge" aside="GloFAS · m³/s">
        {loading ? (
          <Skeleton h={190} />
        ) : q && qNums.length > 1 ? (
          <>
            <div className="hydro-top">
              <Gauge ratio={qMax > 0 && typeof qToday === 'number' ? qToday / qMax : 0} />
              <div className="hydro-read">
                <span className="hydro-k">Today, simulated</span>
                <span className="hydro-v">{typeof qToday === 'number' ? <><Count value={qToday} digits={qToday < 10 ? 1 : 0} /><small> m³/s</small></> : '—'}</span>
                <span className="hydro-d">
                  {typeof qToday === 'number' && qMax > 0 ? `${Math.round((qToday / qMax) * 100)}% of the ${q.time.length}-day maximum` : ''}
                </span>
                <span className="hydro-k">Forecast peak</span>
                <span className="hydro-d hydro-peak">
                  {peak ? `${fmtNum((peak as { v: number }).v, (peak as { v: number }).v < 10 ? 1 : 0)} m³/s · ${fmtShortDate((peak as { day: string }).day)}` : '—'}
                </span>
              </div>
            </div>
            <DischargeChart series={q} />
            <p className="note">
              A model simulation for the nearest large river in a ~5 km cell, not a gauge reading. It does not give flood depth or extent.
            </p>
          </>
        ) : (
          <p className="note note-bad">{d?.errors.discharge ?? 'No GloFAS river cell was found near this point.'}</p>
        )}
      </Section>

      <Section title="Rainfall" aside="mm per day">
        {loading ? (
          <Skeleton h={120} />
        ) : d?.rain ? (
          <RainBars series={d.rain} />
        ) : (
          <p className="note note-bad">{d?.errors.rain ?? 'No rainfall series was returned.'}</p>
        )}
        <p className="legend-inline"><i className="lg-past" /> Observed/analysed <i className="lg-fc" /> Forecast</p>
      </Section>

      {anyError && (
        <button type="button" className="btn btn-quiet" onClick={onReload}>Retry live data</button>
      )}
    </>
  );
}

/* ──────────────────────────────────────────────────────────────
   App
   ────────────────────────────────────────────────────────────── */

export default function App() {
  const { state: backend, list, catalogError } = useBackend();
  const datasets = useMemo(() => list?.datasets ?? [], [list]);

  const [tab, setTab] = useState<TabId>('project');
  const [scenarioMapData, setScenarioMapData] = useState<NetworkScenarioResult['route_geometries'] | null>(null);
  const handleScenarioResult = useCallback((result: NetworkScenarioResult | null) => {
    setScenarioMapData(result?.route_geometries ?? null);
  }, []);
  const [tool, setTool] = useState<ToolId>('pointer');
  const [inspTab, setInspTab] = useState<InspTab>('inspect');
  const [candidateId, setCandidateId] = useState<string | null>(null);
  const [basemap, setBasemap] = useState<BasemapId>('dark');
  const [modisDate, setModisDate] = useState(() => isoDay(-1));
  const [gfmDate, setGfmDate] = useState(() => isoDay(-1));
  const [gfmError, setGfmError] = useState<string | null>(null);
  const [layerOn, setLayerOn] = useState<Record<string, boolean>>({ 'study-area': true, roads: true, waterways: true });

const roomy =
  typeof window === 'undefined' ||
  typeof window.matchMedia !== 'function'
    ? true
    : window.matchMedia('(min-width: 861px)').matches;
  const [leftOpen, setLeftOpen] = useState(roomy);
  const [rightOpen, setRightOpen] = useState(roomy);

  const [cursor, setCursor] = useState<L.LatLng | null>(null);
  const [picked, setPicked] = useState<L.LatLng | null>(null);
  const [feature, setFeature] = useState<PickedFeature | null>(null);
  const [measure, setMeasure] = useState<Measurement | null>(null);

  const [summary, setSummary] = useState<Summary | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [summaryErr, setSummaryErr] = useState<string | null>(null);
  const [layerStatus, setLayerStatus] = useState<Record<string, 'loading' | 'ready' | 'error'>>({});
  const [layerError, setLayerError] = useState<Record<string, string>>({});
  const [layerFeatureCount, setLayerFeatureCount] = useState<Record<string, number>>({});
  const [legend, setLegend] = useState<Record<string, LegendItem[]>>({});

  const selected = datasets.find((d) => (d.study_id ?? d.candidate_id) === candidateId) ?? null;
  const cid = selected?.study_id ?? selected?.candidate_id;
  const rid = selected?.run_id;

  const studyName = selected?.name ?? FALLBACK.name;
  const studyCountry = summary?.country ?? selected?.country ?? FALLBACK.country;
  // Without a loaded dataset the map is only centred for initial orientation. That point is NOT the study area.
  const hasStudy = selected !== null;
  const centreLabel = hasStudy ? 'Centre' : 'Orientation centre';
  const bbox = summary?.coverage?.study_bbox_wsen ?? selected?.bbox_wsen;
  const centre: [number, number] =
    summary?.coverage?.center_lat_lng ??
    selected?.center_lat_lng ??
    (bbox ? [(bbox[1] + bbox[3]) / 2, (bbox[0] + bbox[2]) / 2] : [FALLBACK.lat, FALLBACK.lng]);
  const tabMeta = TABS.find((t) => t.id === tab) ?? TABS[0];
  const isLayerAvailable = useCallback(
    (l: LayerDef) => l.wmsUrl ? true : l.localPath ? cid === l.studyId : l.staticPaths ? !!(cid && l.staticPaths[cid as 'savar' | 'bhayli']) : !!l.api && (!selected?.available_layers || selected.available_layers.includes(l.id)),
    [selected, cid],
  );
  const activeLayers = LAYERS.filter((l) => isLayerAvailable(l) && layerOn[l.id]).length;
  const stats = summary?.counts?.study_area;

  const refLat = picked ? picked.lat : centre[0];
  const refLng = picked ? picked.lng : centre[1];
  const { state: hydro, reload: reloadHydro } = useHydrology(refLat, refLng, inspTab === 'hydro' && rightOpen);

  /* ---- map refs ---- */
  const hostRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const baseRef = useRef<L.TileLayer | null>(null);
  const drawRef = useRef<L.LayerGroup | null>(null);
  const pickRef = useRef<L.Marker | null>(null);
  const canvasRef = useRef<L.Canvas | null>(null);
  const svgRef = useRef<L.SVG | null>(null);
  const geoRef = useRef(new Map<string, L.GeoJSON>());
  const scenarioRouteRef = useRef<L.GeoJSON | null>(null);
  const gfmLayerRef = useRef<L.TileLayer.WMS | null>(null);
  const inflightRef = useRef(new Set<string>());
  const wantRef = useRef(new Set<string>());
  const genRef = useRef(0);
  const draftRef = useRef<L.LatLng[]>([]);
  const toolRef = useRef<ToolId>('pointer');
  const basemapRef = useRef<BasemapId>('dark');
  const featureHitRef = useRef(false);
  const rafRef = useRef(0);
  const latestRef = useRef<L.LatLng | null>(null);

  /* ---- sliding indicator under the top tabs ---- */
  const tabRefs = useRef<Record<string, HTMLButtonElement | null>>({});
  const [ind, setInd] = useState({ x: 0, w: 0, ready: false });
  useLayoutEffect(() => {
    const measureTab = () => {
      const el = tabRefs.current[tab];
      if (el) setInd((s) => ({ x: el.offsetLeft, w: el.offsetWidth, ready: s.ready }));
    };
    measureTab();
    const raf = requestAnimationFrame(() => setInd((s) => ({ ...s, ready: true })));
    window.addEventListener('resize', measureTab);
    void document.fonts?.ready.then(measureTab);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener('resize', measureTab);
    };
  }, [tab]);

  /* Rebuild measurement graphics from the draft points */
  const redraw = useCallback((hover?: L.LatLng) => {
    const group = drawRef.current;
    if (!group) return;
    group.clearLayers();

    const pts = draftRef.current;
    const t = toolRef.current;
    const line = { color: AMBER, weight: 2, interactive: false, className: 'measure-line' };
    const vertex = (p: L.LatLng) =>
      L.circleMarker(p, { radius: 4, color: AMBER, weight: 2, fillColor: '#0a1118', fillOpacity: 1, interactive: false }).addTo(group);

    if (t === 'distance') {
      if (pts.length > 1) L.polyline(pts, line).addTo(group);
      pts.forEach(vertex);
      setMeasure(pts.length ? { title: 'Distance', value: fmtDistance(pathLength(pts)), detail: `${pts.length} vertices` } : null);
    } else if (t === 'area') {
      if (pts.length >= 3) L.polygon(pts, { ...line, fillColor: AMBER, fillOpacity: 0.12 }).addTo(group);
      else if (pts.length === 2) L.polyline(pts, line).addTo(group);
      pts.forEach(vertex);
      if (pts.length >= 3) {
        setMeasure({ title: 'Area', value: fmtArea(ringArea(pts)), detail: `Perimeter ${fmtDistance(pathLength(pts, true))}` });
      } else {
        setMeasure(pts.length ? { title: 'Area', value: '—', detail: 'Add at least three points' } : null);
      }
    } else if (t === 'radius') {
      const centrePt = pts[0];
      if (!centrePt) {
        setMeasure(null);
        return;
      }
      const edge = pts[1] ?? hover;
      if (edge) {
        const r = centrePt.distanceTo(edge);
        L.circle(centrePt, { ...line, radius: r, fillColor: AMBER, fillOpacity: 0.1, dashArray: pts[1] ? undefined : '5 5' }).addTo(group);
        L.polyline([centrePt, edge], { ...line, weight: 1.5 }).addTo(group);
        setMeasure({ title: 'Radius', value: fmtDistance(r), detail: `Area ${fmtArea(Math.PI * r * r)}` });
      } else {
        setMeasure({ title: 'Radius', value: '—', detail: 'Click to set the radius' });
      }
      vertex(centrePt);
    } else {
      setMeasure(null);
    }
  }, []);

  const handleClick = useCallback(
    (ll: L.LatLng) => {
      const t = toolRef.current;
      if (t === 'pointer') {
        if (!featureHitRef.current) setFeature(null);
        featureHitRef.current = false;
        setPicked(ll);
      } else if (t === 'distance' || t === 'area') {
        draftRef.current = [...draftRef.current, ll];
        redraw();
      } else if (t === 'radius') {
        draftRef.current = draftRef.current.length >= 2 ? [ll] : [...draftRef.current, ll];
        redraw();
      }
    },
    [redraw],
  );

  // A feature click fires just before the map click for the same gesture
  const onFeature = useCallback((layerTitle: string, props: Record<string, unknown>) => {
    if (toolRef.current !== 'pointer') return;
    featureHitRef.current = true;
    setFeature({ layer: layerTitle, props });
  }, []);

  /* ---- create the map once ---- */
  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;

    const map = L.map(host, { zoomControl: false, doubleClickZoom: true }).setView([FALLBACK.lat, FALLBACK.lng], FALLBACK.zoom);
    L.control.scale({ position: 'bottomright', imperial: false, maxWidth: 120 }).addTo(map);

    // Data layers share one canvas (thousands of segments stay fast and clickable).
    // The boundary gets its own SVG pane so CSS can animate it. Both sit under the measurement graphics.
    map.createPane('data');
    map.createPane('study');
    const dataPane = map.getPane('data');
    const studyPane = map.getPane('study');
    if (dataPane) dataPane.style.zIndex = '390';
    if (studyPane) studyPane.style.zIndex = '395';
    canvasRef.current = L.canvas({ pane: 'data', tolerance: 6, padding: 0.3 }) ?? null;
    svgRef.current = L.svg({ pane: 'study' }) ?? null;

    drawRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    map.on('mousemove', (e: L.LeafletMouseEvent) => {
      latestRef.current = e.latlng;
      if (!rafRef.current) {
        rafRef.current = requestAnimationFrame(() => {
          rafRef.current = 0;
          setCursor(latestRef.current);
        });
      }
      if (toolRef.current === 'radius' && draftRef.current.length === 1) redraw(e.latlng);
    });
    map.on('mouseout', () => setCursor(null));
    map.on('click', (e: L.LeafletMouseEvent) => handleClick(e.latlng));

    const ro =
  typeof ResizeObserver !== 'undefined'
    ? new ResizeObserver(() => map.invalidateSize())
    : null;

ro?.observe(host);

    return () => {
      ro?.disconnect();
      cancelAnimationFrame(rafRef.current);
      rafRef.current = 0;
      genRef.current += 1; // ignore any layer responses still in flight
      geoRef.current.clear();
      inflightRef.current.clear();
      setLayerStatus({});
      setLayerError({});
      setLegend({});
      map.remove();
      mapRef.current = null;
      baseRef.current = null;
      drawRef.current = null;
      pickRef.current = null;
      canvasRef.current = null;
      svgRef.current = null;
    };
  }, [handleClick, redraw]);

  /* ---- basemap (and restyle data layers for contrast) ---- */
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    baseRef.current?.remove();
    const layer = makeBasemap(basemap, modisDate);
    layer.addTo(map);
    layer.bringToBack();
    baseRef.current = layer;

    basemapRef.current = basemap;
    geoRef.current.forEach((g, key) => {
      const id = key.split('|')[2] as ApiLayer;
      g.setStyle(styleFor(id, basemap));
    });
  }, [basemap, modisDate]);

  /* ---- auto-select a dataset once the list arrives ---- */
  useEffect(() => {
    if (!datasets.length) return;
    if (candidateId && datasets.some((d) => (d.study_id ?? d.candidate_id) === candidateId)) return;
    const first = datasets[0];
    setCandidateId(first.study_id ?? first.candidate_id);
  }, [datasets, candidateId]);

  /* ---- summary for the selected run ---- */
  useEffect(() => {
    setSummary(null);
    setSummaryErr(null);
    if (backend !== 'online' || !cid || !rid) {
      setSummaryLoading(false);
      return;
    }
    const ctl = new AbortController();
    setSummaryLoading(true);
    getJson<Summary>(`/api/datasets/${cid}/summary?run_id=${rid}`, ctl.signal)
      .then((s) => {
        setSummary(s);
        setSummaryLoading(false);
      })
      .catch((err: unknown) => {
        if (ctl.signal.aborted) return;
        setSummary(null);
        setSummaryLoading(false);
        setSummaryErr(errText(err));
      });
    return () => ctl.abort();
  }, [backend, cid, rid]);

  /* ---- live Copernicus GFM observed flood extent (public WMS-T) ---- */
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (gfmLayerRef.current && map.hasLayer(gfmLayerRef.current)) {
      map.removeLayer(gfmLayerRef.current);
    }
    gfmLayerRef.current = null;
    setGfmError(null);
    if (!layerOn['gfm-observed-floods']) return;

    const gfmDefinition = LAYERS.find((item) => item.id === 'gfm-observed-floods');
    if (!gfmDefinition?.wmsUrl || !gfmDefinition.wmsLayers) return;
    const wmsOptions = {
      layers: gfmDefinition.wmsLayers,
      format: 'image/png',
      transparent: true,
      version: '1.1.1',
      TIME: gfmDate,
      opacity: 0.82,
      attribution: 'Flood observations &copy; Copernicus Emergency Management Service Global Flood Monitoring (GFM), Sentinel-1',
    };
    const layer = L.tileLayer.wms(gfmDefinition.wmsUrl, wmsOptions);
    layer.on('tileerror', () => setGfmError('The Copernicus GFM WMS did not return a tile. Check the date or external service availability.'));
    layer.on('tileload', () => setGfmError(null));
    layer.addTo(map);
    gfmLayerRef.current = layer;
    scenarioRouteRef.current?.bringToFront();

    return () => {
      layer.off();
      if (map.hasLayer(layer)) map.removeLayer(layer);
      if (gfmLayerRef.current === layer) gfmLayerRef.current = null;
    };
  }, [layerOn['gfm-observed-floods'], gfmDate]);

  /* ---- draw backend-recomputed baseline, alternative and closed-link routes ---- */
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (scenarioRouteRef.current && map.hasLayer(scenarioRouteRef.current)) {
      map.removeLayer(scenarioRouteRef.current);
    }
    scenarioRouteRef.current = null;
    if (!scenarioMapData) return;

    const layer = L.geoJSON(scenarioMapData as unknown as GeoJsonObject, {
      style: (feature) => {
        const routeType = String(feature?.properties?.route_type ?? '');
        if (routeType === 'baseline') {
          return { color: '#94a3b8', weight: 3, opacity: 0.9, dashArray: '7 5', lineCap: 'round' };
        }
        if (routeType === 'alternative') {
          return { color: '#22c55e', weight: 4.5, opacity: 1, lineCap: 'round' };
        }
        return { color: '#fb923c', weight: 5, opacity: 1, dashArray: '3 3', lineCap: 'round' };
      },
      onEachFeature: (feature, routeLayer) => {
        const props = (feature.properties ?? {}) as Record<string, unknown>;
        const routeType = String(props.route_type ?? '');
        const label = routeType === 'closed-link'
          ? 'Hypothetical closed road segment'
          : `${routeType === 'baseline' ? 'Baseline' : 'Alternative'} route · ${String(props.facility_name ?? 'mapped facility')}`;
        routeLayer.bindTooltip(label);
      },
    }).addTo(map);
    scenarioRouteRef.current = layer;

    return () => {
      if (map.hasLayer(layer)) map.removeLayer(layer);
      if (scenarioRouteRef.current === layer) scenarioRouteRef.current = null;
    };
  }, [scenarioMapData, basemap, backend, cid]);

  /* ---- frame the study area when selected dataset or summary bounds change ---- */
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (bbox) {
      map.fitBounds([[bbox[1], bbox[0]], [bbox[3], bbox[2]]], { padding: [28, 28] });
    } else if (selected?.center_lat_lng) {
      map.setView(selected.center_lat_lng, FALLBACK.zoom);
    }
  }, [bbox, selected]);

  /* ---- load / show / hide data layers ---- */
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const want = new Set<string>();
    if (cid && rid) {
      for (const l of LAYERS) {
        const canLoadStatic = backend === 'static' && (!!l.localPath || !!l.staticPaths?.[cid as 'savar' | 'bhayli']);
        const canLoadApi = backend === 'online' && !!l.api;
        if (!l.wmsUrl && isLayerAvailable(l) && layerOn[l.id] && (canLoadStatic || canLoadApi)) want.add(layerKey(cid, rid, l.id));
      }
    }
    wantRef.current = want;

    const restack = () => {
      for (const id of STACK_ORDER) {
        want.forEach((key) => {
          const g = geoRef.current.get(key);
          if (g && key.endsWith(`|${id}`) && map.hasLayer(g)) g.bringToFront();
        });
      }
      gfmLayerRef.current?.bringToFront();
      scenarioRouteRef.current?.bringToFront();
    };

    geoRef.current.forEach((g, key) => {
      if (!want.has(key) && map.hasLayer(g)) map.removeLayer(g);
    });

    want.forEach((key) => {
      const cached = geoRef.current.get(key);
      if (cached) {
        if (!map.hasLayer(cached)) cached.addTo(map);
        return;
      }
      if (inflightRef.current.has(key)) return;

      const [c, r, id] = key.split('|') as [string, string, ApiLayer];
      const gen = genRef.current;
      inflightRef.current.add(key);
      setLayerStatus((s) => ({ ...s, [key]: 'loading' }));

      const layerDef = LAYERS.find((l) => l.id === id);
      const staticPath = backend === 'static' ? (layerDef?.localPath ?? layerDef?.staticPaths?.[c as 'savar' | 'bhayli']) : layerDef?.localPath;
      const loadLayer = staticPath ? getLocalJson<FeatureCollection>(staticPath) : getJson<FeatureCollection>('/api/datasets/' + c + '/layers/' + id + '?run_id=' + r);
      loadLayer
        .then((fc) => {
          if (gen !== genRef.current) return;
          // Skip the fade for very large layers so it never stutters
          const animate = !reducedMotion() && id !== 'study-area' && fc.features.length <= 9000;
          const built = buildGeo(id, fc, { canvas: canvasRef.current, svg: svgRef.current, basemap: basemapRef.current, animate, onFeature });
          geoRef.current.set(key, built.layer);
          inflightRef.current.delete(key);
          setLayerFeatureCount((s) => ({ ...s, [key]: fc.features.length }));
          setLayerStatus((s) => ({ ...s, [key]: 'ready' }));
          if (built.legend) setLegend((s) => ({ ...s, [key]: built.legend as LegendItem[] }));
          const m = mapRef.current;
          if (m && wantRef.current.has(key)) {
            built.layer.addTo(m);
            restack();
            if (animate) animateIn(built.layer, id, basemapRef.current);
          }
        })
        .catch((err: unknown) => {
          if (gen !== genRef.current) return;
          inflightRef.current.delete(key);
          setLayerStatus((s) => ({ ...s, [key]: 'error' }));
          setLayerError((s) => ({ ...s, [key]: errText(err) }));
        });
    });

    restack();
  }, [backend, cid, rid, layerOn, isLayerAvailable, onFeature]);

  /* ---- tool changes reset any unfinished drawing ---- */
  useEffect(() => {
    toolRef.current = tool;
    draftRef.current = [];
    redraw();
    const dbl = mapRef.current?.doubleClickZoom;
    if (dbl) (tool === 'pointer' || tool === 'pan' ? dbl.enable() : dbl.disable());
  }, [tool, redraw]);

  /* ---- selected point marker ---- */
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    pickRef.current?.remove();
    pickRef.current = null;
    if (picked) {
      pickRef.current = L.marker(picked, { icon: reticleIcon, interactive: false, keyboard: false }).addTo(map);
    }
  }, [picked]);

  /* ---- Esc clears the drawing and the selection ---- */
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      draftRef.current = [];
      redraw();
      setPicked(null);
      setFeature(null);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [redraw]);

  /* ---- handlers ---- */
  const selectTab = (id: TabId) => {
    setTab(id);
    if (id === 'measure' && (tool === 'pointer' || tool === 'pan')) setTool('distance');
    if (id === 'layers') setLeftOpen(true);
    if (id === 'scenarios') {
      setLeftOpen(false);
      setRightOpen(false);
    }
  };

  const selectStudy = (id: string) => {
    setCandidateId(id || null);
    setSummary(null);
    setSummaryErr(null);
    setPicked(null);
    setFeature(null);
    draftRef.current = [];
    redraw();
  };

  const resetView = () => {
    const map = mapRef.current;
    if (!map) return;
    if (bbox) map.fitBounds([[bbox[1], bbox[0]], [bbox[3], bbox[2]]], { padding: [28, 28] });
    else map.setView(centre, FALLBACK.zoom);
  };

  const clearMeasure = () => {
    draftRef.current = [];
    redraw();
  };

  const layerUi = (l: LayerDef): { tone: Tone; text: string; disabled: boolean; title?: string } => {
    if (l.wmsUrl) return { tone: 'ok', text: 'External WMS', disabled: false, title: l.hint };
    if (l.localPath || l.staticPaths) {
      const localStudy = l.studyId;
      const staticAvailable = !!(cid && l.staticPaths?.[cid as 'savar' | 'bhayli']);
      if (!cid || !rid || (localStudy && cid !== localStudy) || (l.staticPaths && !staticAvailable)) return { tone: 'off', text: (localStudy === 'savar' ? 'Savar' : localStudy === 'bhayli' ? 'Bhayli' : 'Study') + ' only', disabled: true, title: l.hint };
      const key = layerKey(cid, rid, l.id);
      const st = layerStatus[key];
      if (st === 'loading') return { tone: 'warn', text: 'Loading', disabled: false };
      if (st === 'error') return { tone: 'bad', text: 'Error', disabled: false, title: layerError[key] };
      if (st === 'ready' && layerOn[l.id]) return { tone: 'ok', text: `Loaded · ${layerFeatureCount[key] ?? 0} features`, disabled: false };
      return { tone: 'ok', text: 'Available', disabled: false, title: l.hint };
    }
    if (!l.api) return { tone: 'off', text: 'Not connected', disabled: true, title: l.hint };
    if (backend !== 'online') return { tone: 'off', text: backend === 'checking' ? 'Checking' : 'API only', disabled: true };
    if (!cid || !rid) return { tone: 'off', text: 'No dataset', disabled: true };
    const malformedMsg = selected?.malformed_layers?.[l.id] ?? summary?.malformed_layers?.[l.id];
    if (malformedMsg) {
      return {
        tone: 'bad',
        text: 'Malformed',
        disabled: true,
        title: malformedMsg,
      };
    }
    if (!isLayerAvailable(l)) {
      return {
        tone: 'off',
        text: 'Unavailable',
        disabled: true,
        title: selected?.unavailable_layers?.[l.id] ?? `Not processed for ${studyName}.`,
      };
    }
    const key = layerKey(cid, rid, l.id);
    const st = layerStatus[key];
    if (st === 'loading') return { tone: 'warn', text: 'Loading', disabled: false };
    if (st === 'error') {
      const errMsg = layerError[key];
      return {
        tone: 'bad',
        text: errMsg?.startsWith('422') ? 'Malformed' : 'Error',
        disabled: false,
        title: errMsg,
      };
    }
    const featureCount = layerFeatureCount[key] ?? selected?.layer_feature_counts?.[l.id];
    const isEmpty = featureCount === 0 || selected?.layer_integrity?.[l.id] === 'empty';
    if (st === 'ready' && layerOn[l.id]) {
      return isEmpty
        ? { tone: 'warn', text: 'Loaded — 0 features', disabled: false }
        : { tone: 'ok', text: 'Loaded', disabled: false };
    }
    return isEmpty
      ? { tone: 'warn', text: 'Available (0 features)', disabled: false }
      : { tone: 'ok', text: 'Available', disabled: false };
  };

  const facilityLegend = cid && rid && layerOn.facilities ? legend[layerKey(cid, rid, 'facilities')] : undefined;
  const apiLabel =
    backend === 'online' ? 'API connected' : backend === 'checking' ? 'Checking API connection' : 'Static repository data';
  const featureRows = useMemo(() => {
    if (!feature) return [];
    const seen = new Set<string>();
    return FEATURE_LABELS.filter(([k, label]) => {
      if (feature.props[k] === undefined || feature.props[k] === null || feature.props[k] === '') return false;
      if (seen.has(label)) return false;
      seen.add(label);
      return true;
    });
  }, [feature]);
  const layerErrors = LAYERS.filter((l) => isLayerAvailable(l) && cid && rid && layerStatus[layerKey(cid, rid, l.id)] === 'error');
  const busy = summaryLoading || hydro.status === 'loading' || Object.values(layerStatus).includes('loading');
  const inspIndex = INSP_TABS.findIndex((t) => t.id === inspTab);

  return (
    <div className="app">
      {/* ───────────── Top bar ───────────── */}
      <header className="topbar">
        <div className="brand">
          <GaugeMark />
          <span>R-ACCESS · Transport resilience</span>
        </div>
        <nav className="tabs" aria-label="Workspace sections">
          {TABS.map((t) => (
            <button
              key={t.id}
              ref={(el) => {
                tabRefs.current[t.id] = el;
              }}
              type="button"
              className="tab"
              aria-current={tab === t.id ? 'page' : undefined}
              onClick={() => selectTab(t.id)}
            >
              {t.label}
            </button>
          ))}
          <span
            className="tab-ind"
            data-ready={ind.ready}
            style={{ '--x': `${ind.x}px`, '--w': `${ind.w}px` } as CSSProperties}
            aria-hidden="true"
          />
        </nav>
        <div className="topbar-end">
          <StatusPill state={backend} />
        </div>
      </header>

      <div className="workspace">
        {/* ───────────── Tool rail ───────────── */}
        <aside className="rail" aria-label="Map tools">
          {TOOL_ORDER.map((id) => (
            <button
              key={id}
              type="button"
              className="rail-btn"
              aria-pressed={tool === id}
              aria-label={TOOL_META[id].label}
              title={TOOL_META[id].label}
              onClick={() => setTool(id)}
            >
              <ToolIcon id={id} />
            </button>
          ))}
          <span className="rail-sep" aria-hidden="true" />
          <button
            type="button"
            className="rail-btn"
            aria-pressed={leftOpen}
            aria-label="Toggle workspace panel"
            title="Workspace panel"
            onClick={() => setLeftOpen((v) => !v)}
          >
            <IconPanelLeft />
          </button>
          <button
            type="button"
            className="rail-btn"
            aria-pressed={rightOpen}
            aria-label="Toggle inspector"
            title="Inspector"
            onClick={() => setRightOpen((v) => !v)}
          >
            <IconPanelRight />
          </button>
        </aside>

        {/* ───────────── Left panel ───────────── */}
        <aside className="panel panel-left" data-open={leftOpen} inert={!leftOpen} aria-label="Workspace control">
          <div className="panel-inner">
            <div className="panel-head">
              <h2>Workspace control</h2>
              <button type="button" className="icon-btn" aria-label="Close panel" onClick={() => setLeftOpen(false)}>
                <IconClose />
              </button>
            </div>
            <div className="panel-body">
              <div className="pane">
                <Section title="Project structure">
                  <ul className="tree">
                    <li className="tree-row is-active"><IconFolder /> Project</li>
                    <li className="tree-row depth-1"><IconPin /> {hasStudy ? `${studyName} study area` : 'Study area not loaded'}</li>
                    <li className="tree-row depth-1"><IconBars /> Spatial analysis</li>
                  </ul>
                </Section>

                <Section title="Study area">
                  <dl className="kv">
                    <Row k="Country">{hasStudy ? studyCountry : '—'}</Row>
                    <Row k="Study area">{hasStudy ? studyName : 'Not loaded'}</Row>
                    <Row k="Metric CRS"><span className="num">{summary?.coverage?.metric_crs ?? selected?.metric_crs ?? '—'}</span></Row>
                    <Row k="Area"><span className="num">{selected ? <><Count value={selected.study_area_km2} digits={1} /> km²</> : '—'}</span></Row>
                    <Row k={centreLabel}><span className="num">{fmtCentre(centre[0], centre[1])}</span></Row>
                  </dl>
                  <p className="note">
                    {hasStudy
                      ? 'Boundary and layers reflect the selected local dataset.'
                      : 'Approximate centre for orientation only. It is not the study area. Load a dataset to see the real boundary.'}
                  </p>
                </Section>

                <Section title="Map layers" aside={`${activeLayers} active`}>
                  <ul className="layers">
                    {LAYERS.map((l) => {
                      const ui = layerUi(l);
                      return (
                        <li key={l.id}>
                          <label className={`layer${ui.disabled ? ' is-disabled' : ''}${ui.text === 'Loading' ? ' is-loading' : ''}`} title={ui.title}>
                            <input
                              type="checkbox"
                              checked={!!layerOn[l.id]}
                              disabled={ui.disabled}
                              onChange={(e) => setLayerOn((s) => ({ ...s, [l.id]: e.target.checked }))}
                            />
                            <span className="check" aria-hidden="true" />
                            <span className="layer-name">{l.name}</span>
                            <Tag tone={ui.tone} title={ui.title}>{ui.text}</Tag>
                          </label>
                          {l.id === 'gfm-observed-floods' && layerOn[l.id] && (
                            <div className="layer-extra">
                              <label>
                                Observation date
                                <input type="date" value={gfmDate} onChange={(event) => setGfmDate(event.target.value)} />
                              </label>
                              {gfmError && <p className="note note-bad">{gfmError}</p>}
                            </div>
                          )}
                        </li>
                      );
                    })}
                  </ul>
                  {layerErrors.map((l) => (
                    <p key={l.id} className="note note-bad">
                      {l.name}: {layerError[layerKey(cid as string, rid as string, l.id)]}
                    </p>
                  ))}
                  {Object.entries(selected?.malformed_layers ?? summary?.malformed_layers ?? {}).map(([lid, msg]) => (
                    <p key={`malformed-${lid}`} className="note note-bad">
                      Integrity error ({lid}): {msg}
                    </p>
                  ))}
                </Section>

                {facilityLegend && facilityLegend.length > 0 && (
                  <Section title="Facility categories">
                    <ul className="legend">
                      {facilityLegend.map((it) => (
                        <li key={it.name}>
                          <i className="swatch" style={{ background: it.color }} aria-hidden="true" />
                          {it.name.replace(/_/g, ' ')}
                        </li>
                      ))}
                    </ul>
                  </Section>
                )}
              </div>
            </div>
          </div>
        </aside>

        {/* ───────────── Map stage ───────────── */}
        <main className="stage">
          <div className="stage-head">
            <div key={tab} className="stage-titles">
              <p className="crumb">Geospatial engineering / {studyName}</p>
              <h1 className="stage-title">{tabMeta.title}</h1>
              <p className="stage-sub">{tabMeta.sub}</p>
            </div>
            <button type="button" className="btn" onClick={() => setRightOpen((v) => !v)}>
              {rightOpen ? 'Hide inspector' : 'Show inspector'}
            </button>
          </div>

          {tab === 'scenarios' ? (
            <OperationsPrototype studyName={studyName} isBhayli={cid === 'bhayli'} apiBase={API_BASE} onScenarioResult={handleScenarioResult} />
          ) : (
            <>
          <div className="map-frame">
            <div ref={hostRef} className="map-host" data-tool={tool} role="application" aria-label={hasStudy ? `Map of ${studyName} study area` : `Map centred near ${FALLBACK.name}, orientation only`} />
            <div className="map-progress" data-busy={busy} aria-hidden="true"><i /></div>

            <i className="reg reg-tl" aria-hidden="true" />
            <i className="reg reg-tr" aria-hidden="true" />
            <i className="reg reg-bl" aria-hidden="true" />
            <i className="reg reg-br" aria-hidden="true" />

            <div className="map-card map-controls">
              <label className="field">
                <span>Study region</span>
                <select className="select" aria-label="Study region" value={candidateId ?? ''} onChange={(e) => selectStudy(e.target.value)}>
                  {datasets.length === 0 && <option value="">{FALLBACK.name}, {FALLBACK.country} (orientation only)</option>}
                  {datasets.map((d) => {
                    const id = d.study_id ?? d.candidate_id;
                    return (
                      <option key={id} value={id}>{d.name}</option>
                    );
                  })}
                </select>
              </label>
              <label className="field">
                <span>Basemap</span>
                <select className="select" value={basemap} onChange={(e) => setBasemap(e.target.value as BasemapId)}>
                  {BASEMAPS.map((b) => (
                    <option key={b.id} value={b.id}>{b.label}</option>
                  ))}
                </select>
              </label>
              {basemap === 'modis' && (
                <label className="field field-enter">
                  <span>Imagery date</span>
                  <input
                    className="select"
                    type="date"
                    value={modisDate}
                    min="2000-02-24"
                    max={isoDay(-1)}
                    onChange={(e) => e.target.value && setModisDate(e.target.value)}
                  />
                </label>
              )}
            </div>

            <div className="zoom" role="group" aria-label="Map zoom">
              <button type="button" aria-label="Zoom in" onClick={() => mapRef.current?.zoomIn()}><IconPlus /></button>
              <button type="button" aria-label="Zoom out" onClick={() => mapRef.current?.zoomOut()}><IconMinus /></button>
              <button type="button" aria-label="Reset view to study area" title="Reset view" onClick={resetView}><IconTarget /></button>
            </div>

            <div className="map-card readout">
              <div>
                <span className="readout-k">Study region</span>
                <span className="readout-v">{hasStudy ? studyName : `${FALLBACK.name} (orientation only)`}</span>
              </div>
              <div>
                <span className="readout-k">Cursor</span>
                <span className="readout-v">{cursor ? `${fmtLat(cursor.lat)}  ${fmtLng(cursor.lng)}` : '—'}</span>
              </div>
              <div>
                <span className="readout-k">Inspected point</span>
                <span className="readout-v">{picked ? `${fmtLat(picked.lat)}  ${fmtLng(picked.lng)}` : 'None'}</span>
              </div>
            </div>
          </div>

          <div className="stage-status">
            <span>Active tool: {TOOL_META[tool].label}</span>
            <span>{TOOL_META[tool].hint}</span>
          </div>
            </>
          )}
        </main>

        {/* ───────────── Inspector ───────────── */}
        <aside className="panel panel-right" data-open={rightOpen} inert={!rightOpen} aria-label="Inspector">
          <div className="panel-inner">
            <div className="panel-head">
              <h2>Inspector</h2>
              <button type="button" className="icon-btn" aria-label="Close inspector" onClick={() => setRightOpen(false)}>
                <IconClose />
              </button>
            </div>

            <div className="seg" role="tablist" aria-label="Inspector sections" style={{ '--i': inspIndex } as CSSProperties}>
              <span className="seg-pill" aria-hidden="true" />
              {INSP_TABS.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  role="tab"
                  aria-selected={inspTab === t.id}
                  className="seg-btn"
                  onClick={() => setInspTab(t.id)}
                >
                  {t.label}
                </button>
              ))}
            </div>

            <div className="panel-body">
              {summary?.banner && (
                <div className="banner" role="alert">{summary.banner}</div>
              )}

              <div className="pane" key={inspTab}>
                {inspTab === 'inspect' && (
                  <>
                    {measure && (
                      <Section title="Measurement">
                        <div className="readcard">
                          <span className="readcard-k">{measure.title}</span>
                          <span className="readcard-v">{measure.value}</span>
                          <span className="readcard-d">{measure.detail}</span>
                        </div>
                        <button type="button" className="btn btn-quiet" onClick={clearMeasure}>Clear measurement</button>
                      </Section>
                    )}

                    <Section title="Location inspection">
                      {picked ? (
                        <>
                          <dl className="kv">
                            <Row k="Latitude"><span className="num">{fmtLat(picked.lat)}</span></Row>
                            <Row k="Longitude"><span className="num">{fmtLng(picked.lng)}</span></Row>
                            <Row k="From centre">
                              <span className="num">{fmtDistance(picked.distanceTo(L.latLng(centre[0], centre[1])))}</span>
                            </Row>
                          </dl>
                          <div className="btn-row">
                            <button type="button" className="btn" onClick={() => setInspTab('hydro')}>Open hydrology</button>
                            <button
                              type="button"
                              className="btn btn-quiet"
                              onClick={() => {
                                setPicked(null);
                                setFeature(null);
                              }}
                            >
                              Clear
                            </button>
                          </div>
                        </>
                      ) : (
                        <div className="empty">
                          <span className="empty-icon"><IconTarget /></span>
                          <div>
                            <p className="empty-title">No location selected</p>
                            <p className="empty-text">Select a location on the map to begin spatial inspection.</p>
                          </div>
                        </div>
                      )}
                    </Section>

                    {feature && (
                      <Section title={feature.layer}>
                        {featureRows.length > 0 ? (
                          <dl className="kv">
                            {featureRows.map(([k, label]) => (
                              <Row key={k} k={label}>
                                {(k === 'source_url' || k === 'location_reference_url') && typeof feature.props[k] === 'string' ? (
                                  <a className="feature-source-link" href={String(feature.props[k])} target="_blank" rel="noreferrer">{k === 'source_url' ? 'Open original report ↗' : 'Open parcel coordinate record ↗'}</a>
                                ) : (
                                  <span className="num">{fmtProp(k, feature.props[k])}</span>
                                )}
                              </Row>
                            ))}
                          </dl>
                        ) : (
                          <p className="note">This feature has no mapped attributes.</p>
                        )}
                      </Section>
                    )}
                  </>
                )}

                {inspTab === 'hydro' && (
                  <HydroPane
                    state={hydro}
                    refLabel={picked ? 'Inspected point' : hasStudy ? 'Study-area centre' : 'Approximate centre'}
                    lat={refLat}
                    lng={refLng}
                    usingCentre={!picked}
                    onReload={reloadHydro}
                  />
                )}

                {inspTab === 'data' && (
                  <>
                    {summary && (
                      <Section title="Dataset">
                        <dl className="kv">
                          <Row k="Origin"><span className="num">{summary.data_origin}</span></Row>
                          <Row k="Retrieved"><span className="num">{fmtDate(summary.acquisition?.retrieved_utc)}</span></Row>
                          <Row k="Metric CRS"><span className="num">{summary.coverage?.metric_crs ?? selected?.metric_crs ?? '—'}</span></Row>
                          <Row k="Study area"><span className="num"><Count value={summary.coverage?.study_area_km2} digits={1} /> km²</span></Row>
                          <Row k="Road segments"><span className="num"><Count value={stats?.road_segments} /></span></Row>
                          <Row k="Road length"><span className="num">{typeof stats?.total_road_length_km === 'number' ? <><Count value={stats.total_road_length_km} digits={1} /> km</> : '—'}</span></Row>
                          <Row k="Road nodes"><span className="num"><Count value={stats?.intersections} /></span></Row>
                          <Row k="Facilities"><span className="num"><Count value={stats?.facilities_total} /></span></Row>
                          <Row k="Waterways"><span className="num"><Count value={stats?.waterways_count} /></span></Row>
                          <Row k="Waterbodies"><span className="num"><Count value={stats?.waterbodies_count} /></span></Row>
                          <Row k="Network components"><span className="num"><Count value={stats?.connected_components} /></span></Row>
                          <Row k="Largest component"><span className="num">{fmtShare(stats?.largest_component_share)}</span></Row>
                        </dl>
                        <ul className="status-list">
                          <li>
                            <span>File integrity</span>
                            <Tag tone={integrityTone(summary.integrity?.status)}>{summary.integrity?.status ?? 'unknown'}</Tag>
                          </li>
                          <li>
                            <span>Data check</span>
                            <Tag tone={verifyTone(summary.verification?.status)}>{summary.verification?.status ?? 'unknown'}</Tag>
                          </li>
                        </ul>
                        {summary.warnings && summary.warnings.length > 0 && (
                          <ul className="warnlist">
                            {summary.warnings.map((w) => (<li key={w}>{w}</li>))}
                          </ul>
                        )}
                      </Section>
                    )}
                    {summary?.integrity_errors && summary.integrity_errors.length > 0 && (
                      <Section title="Integrity errors">
                        <ul className="warnlist">
                          {summary.integrity_errors.map((err) => (<li key={err}>{err}</li>))}
                        </ul>
                      </Section>
                    )}
                    {summary?.domain_availability && (
                      <Section title="Domain availability">
                        <ul className="status-list">
                          {Object.entries(summary.domain_availability).map(([domain, ok]) => {
                            const status = summary.domain_integrity?.[domain] ?? (ok ? 'ok' : 'missing');
                            const tone: Tone =
                              status === 'ok' ? 'ok' : status === 'empty' ? 'warn' : status === 'malformed' ? 'bad' : 'off';
                            const label =
                              status === 'ok'
                                ? 'Processed'
                                : status === 'empty'
                                  ? 'Empty'
                                  : status === 'malformed'
                                    ? 'Malformed'
                                    : 'Not processed';
                            return (
                              <li key={domain}>
                                <span>{domain.replace(/_/g, ' ')}</span>
                                <Tag tone={tone}>{label}</Tag>
                              </li>
                            );
                          })}
                        </ul>
                      </Section>
                    )}
                    {summary?.limitations && summary.limitations.length > 0 && (
                      <Section title="Limitations">
                        <ul className="warnlist">
                          {summary.limitations.map((lim) => (<li key={lim}>{lim}</li>))}
                        </ul>
                      </Section>
                    )}
                    {summaryErr && (
                      <Section title="Dataset">
                        <p className="note note-bad">Summary unavailable: {summaryErr}</p>
                      </Section>
                    )}

                    <Section title="Data connection">
                      <ul className="status-list">
                        <li>
                          <span>Backend API</span>
                          <Tag tone={backend === 'online' ? 'ok' : backend === 'checking' ? 'warn' : 'bad'}>
                            {backend === 'online' ? 'Online' : backend === 'checking' ? 'Checking' : 'Offline'}
                          </Tag>
                        </li>
                        <li>
                          <span>Study-area catalog</span>
                          <Tag tone={backend !== 'online' ? 'off' : catalogError ? 'bad' : datasets.length ? 'ok' : 'warn'}>
                            {backend !== 'online' ? 'Unknown' : catalogError ? 'Error' : datasets.length ? `${datasets.length} found` : 'None'}
                          </Tag>
                        </li>
                        <li>
                          <span>Live hydrology</span>
                          <Tag tone={hydro.status === 'idle' ? 'off' : hydro.data && Object.keys(hydro.data.errors).length ? 'bad' : 'ok'}>
                            {hydro.status === 'idle' ? 'Not requested' : hydro.status === 'loading' ? 'Loading' : hydro.data && Object.keys(hydro.data.errors).length ? 'Partial' : 'Live'}
                          </Tag>
                        </li>
                        <li>
                          <span>Flood extent (GFM)</span>
                          <Tag tone="warn">Pending</Tag>
                        </li>
                      </ul>
                      {backend === 'static' && <p className="note">The API is not connected. The map and committed GeoJSON layers are loaded directly from the GitHub repository. Live scenario recomputation and API summaries are unavailable in this mode.</p>}
                      {backend === 'online' && catalogError && (
                        <p className="note note-bad">Dataset catalog unavailable: {catalogError}</p>
                      )}
                      {backend === 'online' && list?.hint && <p className="note">{list.hint}</p>}
                      {backend === 'online' && (list?.skipped_manifests.length ?? 0) > 0 && (
                        <p className="note note-bad">
                          {list?.skipped_manifests.length} manifest(s) skipped: {list?.skipped_manifests.map((s) => s.file).join(', ')}
                        </p>
                      )}
                    </Section>

                    <Section title="Project context">
                      <p className="prose">
                        {hasStudy
                          ? `Flood-related transport resilience assessment for ${studyName}.`
                          : 'No study dataset loaded yet.'}
                      </p>
                      {summary?.evidence?.flood && <p className="prose prose-evidence">{summary.evidence.flood}</p>}
                      {summary?.layers && (
                        <details className="details">
                          <summary>About the data layers</summary>
                          <ul>
                            {Object.entries(summary.layers).map(([k, v]) => (
                              <li key={k}>
                                <strong>{v.label ?? k}</strong>
                                <span>{v.note}</span>
                              </li>
                            ))}
                          </ul>
                        </details>
                      )}
                    </Section>

                    <Section title="Data sources">
                      <ul className="sources">
                        {SOURCES.map((s) => (
                          <li key={s.name}>
                            <a href={s.href} target="_blank" rel="noopener noreferrer">
                              {s.name} <IconExternal />
                            </a>
                            <span>{s.what}</span>
                          </li>
                        ))}
                      </ul>
                    </Section>
                  </>
                )}
              </div>
            </div>
          </div>
        </aside>
      </div>

      {/* ───────────── Status bar ───────────── */}
      <footer className="statusbar">
        <span>{hasStudy ? studyName : `${FALLBACK.name} (orientation only)`}</span>
        <span>{PROJECT_TAG}</span>
        <span className="sb-api" data-state={backend}>{apiLabel}</span>
      </footer>
    </div>
  );
}
