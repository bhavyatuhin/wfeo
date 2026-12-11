import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import EvidenceValidationPanel from './EvidenceValidationPanel';

const audit = {
  generated_utc: '2026-12-11T00:00:00Z',
  audit_status: 'limited_independent_evidence; no local satellite flood classification',
  source_counts: { total: 19, independent_source_leads: 17 },
  limitations: [],
  studies: {
    savar: {
      study_id: 'savar',
      evidence_class: 'media_reported_event',
      report_published_date: '2023-10-06',
      event_date: '2023-10-06',
      event_date_precision: 'reported calendar date',
      road_reference: 'N5',
      road_reference_offset_m: 57.17,
      sentinel1_scene_count_intersecting_landmark: 11,
      sentinel1_event_date_acquisition_count: 0,
      same_geometry_pre_post_pair_candidates: 2,
      observed_flood_polygon_available: false,
      satellite_imagery_downloaded: false,
      satellite_classification_available: false,
      interpretation: 'Media-reported disruption near a mapped landmark proxy.',
    },
    bhayli: {
      study_id: 'bhayli',
      evidence_class: 'media_reported_area_level',
      report_published_date: '2019-07-01',
      event_date: null,
      event_date_precision: 'not reported',
      representative_location_anchors: 2,
      nearby_road_candidates: 4,
      confirmed_flooded_road_candidates: 0,
      observed_flood_polygon_available: false,
      satellite_classification_available: false,
      interpretation: 'Recurring area-level report; no discrete event date.',
    },
  },
};

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it('shows Savar catalogue metadata without claiming a satellite flood observation', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
    ok: true,
    json: async () => audit,
  }));
  render(<EvidenceValidationPanel studyId="savar" />);
  expect(await screen.findByText('media reported event')).toBeTruthy();
  expect(screen.getByText('0 scenes were acquired on the reported event date.')).toBeTruthy();
  expect(screen.getByText(/Satellite classification.*Not available/i)).toBeTruthy();
  expect(screen.getByText(/No observed flood polygon/)).toBeTruthy();
});

it('shows Bhayli publication date separately from its unknown event date', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
    ok: true,
    json: async () => audit,
  }));
  render(<EvidenceValidationPanel studyId="bhayli" />);
  expect(await screen.findByText('media reported area level')).toBeTruthy();
  expect(screen.getByText('Not reported')).toBeTruthy();
  expect(screen.getByText('2 representative parcel anchors; not event GPS.')).toBeTruthy();
  expect(screen.getByText('4 nearby road candidates; 0 confirmed flooded roads.')).toBeTruthy();
});
