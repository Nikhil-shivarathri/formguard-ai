import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { IssueCard } from '../components/results/IssueCard';
import type { IssueItem } from '../types/formguard';

const sampleIssue: IssueItem = {
  id: 'iss-1',
  analysis_id: 'ana-1',
  document_id: 'doc-1',
  document_name: 'Scholarship_Form.pdf',
  title: 'GPA mismatch detected across documents',
  severity: 'WARNING',
  category: 'Cross-Document Consistency',
  source_engine: 'cross_document',
  field_name: 'Cumulative GPA',
  detected_value: '8.2',
  expected_value: '8.4',
  explanation: 'Your transcript shows a GPA of 8.4, while the scholarship form contains 8.2.',
  why_it_matters: 'Unexplained GPA differences can delay review.',
  suggested_correction: '8.4',
  needs_user_verification: false,
  confidence_score: 0.95,
  evidence_reference: 'Transcript.pdf (p.1): 8.4 | Scholarship_Form.pdf (p.1): 8.2',
  comparison_evidence: [],
  review_status: 'unresolved',
  resolved_value: null,
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
};

describe('IssueCard component', () => {
  it('renders issue evidence and triggers accept-fix handler', async () => {
    const onAcceptFix = vi.fn().mockResolvedValue(undefined);
    const onResolve = vi.fn().mockResolvedValue(undefined);
    const onDismiss = vi.fn().mockResolvedValue(undefined);

    render(
      <IssueCard
        issue={sampleIssue}
        onAcceptFix={onAcceptFix}
        onResolve={onResolve}
        onDismiss={onDismiss}
      />
    );

    expect(screen.getByText('GPA mismatch detected across documents')).toBeInTheDocument();
    expect(screen.getByText(/Your transcript shows a GPA of 8.4/i)).toBeInTheDocument();

    const acceptBtn = screen.getByRole('button', { name: /Accept Suggested Fix/i });
    fireEvent.click(acceptBtn);
    await waitFor(() => expect(onAcceptFix).toHaveBeenCalledWith('iss-1'));
  });
});
