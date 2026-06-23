import { render, screen } from '@testing-library/react';
import App from './mvp/MvpApp';

test('renders the TrustGuard landing page', () => {
  render(<App />);
  // The brand appears in the nav, hero, and footer of the public landing page.
  expect(screen.getAllByText(/TrustGuard/i).length).toBeGreaterThan(0);
});
