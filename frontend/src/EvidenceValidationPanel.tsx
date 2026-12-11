import { useEffect, useState } from 'react';

const RAW = 'https://raw.githubusercontent.com/bhavyatuhin/wfeo/main/';
type StudyEvidence = {
  study_id: 'savar' | 'bhayli';
  evidence_class: string;
  report_published_date: string | null;
  event_date: string | null;
  event_date_precision: string;
  reported_location?: string;
  reported_area?: string;
  road_reference?: string;
  road_reference_offset_m?: number | null;
  reported_condition?: string;
  sentinel1_scene_count_intersecting_landmark?: number;
  sentinel1_event_date_acquisition_count?: number;
  same_geometry_pre_post_pair_candidates?: number;
  representative_location_anchors?: number;
  nearby_road_candidates?: number;
  confirmed_flooded_road_candidates?: number;
  sentinel1_scene_count_intersecting_project_boundary?: number | null;
  sentinel1_early_monsoon_report_window_scene_count?: number | null;
  sentinel1_regional_rain_window_scene_count?: number | null;
  sentinel1_regional_rain_date_acquisition_count?: number | null;
  sentinel1_after_regional_rain_date_scene_count?: number | null;
  sentinel1_first_after_regional_rain_date_days?: number | null;
  observed_flood_polygon_available: boolean;
  satellite_imagery_downloaded?: boolean;
  satellite_classification_available: boolean;
  interpretation: string;
};
type Audit = {
  generated_utc: string;
  audit_status: string;
  studies: Record<'savar' | 'bhayli', StudyEvidence>;
  source_counts: { total: number; independent_source_leads: number };
  limitations: string[];
};

function displayDate(value: string | null | undefined) {
  return value || 'Not reported';
}

export default function EvidenceValidationPanel({ studyId }: { studyId: 'savar' | 'bhayli' }) {
  const [audit, setAudit] = useState<Audit | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError('');
    fetch(RAW + 'data/processed/independent_validation_audit_v1/independent_validation_audit.json')
      .then(async (response) => {
        if (!response.ok) throw new Error('The generated independent-evidence audit is not yet published.');
        return response.json() as Promise<Audit>;
      })
      .then((data) => {
        if (!cancelled) setAudit(data);
      })
      .catch((reason: unknown) => {
        if (!cancelled) setError(reason instanceof Error ? reason.message : 'Independent-evidence audit unavailable.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, []);

  const evidence = audit?.studies[studyId];
  return (
    <section className="network-card independent-evidence-panel" aria-label="Independent event evidence validation">
      <div className="network-card-title">
        <div><span>INDEPENDENT EVENT EVIDENCE</span><h3>Observed-event validation status</h3></div>
        <span className="independent-evidence-status">Evidence audit</span>
      </div>
      {loading ? (
        <p className="network-muted">Loading source and event evidence audit…</p>
      ) : error || !audit || !evidence ? (
        <p className="network-muted">{error || 'Evidence audit is not available for this study.'} The source register and methodology are maintained in the repository documentation.</p>
      ) : (
        <>
          <div className="independent-evidence-grid">
            <div><small>REPORT PUBLISHED</small><strong>{displayDate(evidence.report_published_date)}</strong></div>
            <div><small>EVENT DATE</small><strong>{displayDate(evidence.event_date)}</strong></div>
            <div><small>EVIDENCE CLASS</small><strong>{evidence.evidence_class.replace(/_/g, ' ')}</strong></div>
            <div><small>SATELLITE CLASSIFICATION</small><strong>{evidence.satellite_classification_available ? 'Available' : 'Not available'}</strong></div>
          </div>
          <p className="network-muted">{evidence.interpretation}</p>
          {studyId === 'savar' ? (
            <ul className="independent-evidence-facts">
              <li>{evidence.sentinel1_scene_count_intersecting_landmark ?? 0} Sentinel-1 catalogue scenes intersect the N5 landmark proxy.</li>
              <li>{evidence.sentinel1_event_date_acquisition_count ?? 0} scenes were acquired on the reported event date.</li>
              <li>{evidence.same_geometry_pre_post_pair_candidates ?? 0} same-geometry pre/post candidates remain unclassified.</li>
              <li>Nearest OSM N5 road reference: {evidence.road_reference_offset_m?.toFixed(1) ?? '—'} m from the mapped landmark proxy.</li>
            </ul>
          ) : (
            <ul className="independent-evidence-facts">
              <li>{evidence.representative_location_anchors ?? 0} representative parcel anchors; not event GPS.</li>
              <li>{evidence.nearby_road_candidates ?? 0} nearby road candidates; {evidence.confirmed_flooded_road_candidates ?? 0} confirmed flooded roads.</li>
              <li>The 1 July 2019 publication date is not a discrete TP-3/TP-4 event date.</li>
              {evidence.sentinel1_scene_count_intersecting_project_boundary != null && (
                <>
                  <li>{evidence.sentinel1_scene_count_intersecting_project_boundary} Sentinel-1 catalogue scenes intersect the study boundary across the report-context windows.</li>
                  <li>{evidence.sentinel1_regional_rain_date_acquisition_count ?? 0} scenes were acquired on 31 July 2019, the regional rainfall reference date.</li>
                  <li>{evidence.sentinel1_after_regional_rain_date_scene_count ?? 0} later scenes were found; the first is {evidence.sentinel1_first_after_regional_rain_date_days ?? '—'} days after that regional date. No imagery was classified.</li>
                </>
              )}
            </ul>
          )}
          <p className="network-method">No observed flood polygon, road-surface depth or verified road-passability record is available in this audit. Catalogue presence, media landmarks and terrain screening are not road-closure evidence.</p>
          <div className="independent-evidence-links">
            <a href={RAW + 'docs/INDEPENDENT_VALIDATION_AUDIT.md'} target="_blank" rel="noreferrer">Read validation audit</a>
            <a href={RAW + 'data/processed/independent_validation_audit_v1/event_evidence_context.geojson'} target="_blank" rel="noreferrer">Open evidence-location proxies</a>
            <a href={RAW + 'data/processed/independent_validation_audit_v1/independent_source_registry.csv'} target="_blank" rel="noreferrer">Download source registry</a>
          </div>
          <p className="network-method">{audit.source_counts.independent_source_leads} independent source leads identified; {audit.source_counts.total} total sources registered. Discovery does not imply acquisition or validation.</p>
        </>
      )}
    </section>
  );
}
