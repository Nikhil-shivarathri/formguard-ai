import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { AppProvider } from '../context/AppContext';
import { LandingPage } from '../pages/LandingPage';
import { UploadPage } from '../pages/UploadPage';

describe('LandingPage & UploadPage', () => {
  it('renders required hero headline, subheading, and CTA button', () => {
    render(
      <MemoryRouter>
        <AppProvider>
          <LandingPage />
        </AppProvider>
      </MemoryRouter>
    );
    expect(screen.getByText('Catch Every Mistake Before You Submit.')).toBeInTheDocument();
    expect(
      screen.getByText(
        'Your intelligent AI assistant for analysing forms, applications, and supporting documents.'
      )
    ).toBeInTheDocument();
    expect(screen.getAllByText('Start Analysing').length).toBeGreaterThanOrEqual(1);
  });

  it('renders upload category options and explicit cloud AI consent control', () => {
    render(
      <MemoryRouter>
        <AppProvider>
          <UploadPage />
        </AppProvider>
      </MemoryRouter>
    );
    const select = screen.getByLabelText('Analysis Category') as HTMLSelectElement;
    expect(select).toBeInTheDocument();
    expect(select.options.length).toBe(5);
    expect(
      screen.getByText(/I consent to cloud processing with Google Gemini AI/i)
    ).toBeInTheDocument();
  });
});
