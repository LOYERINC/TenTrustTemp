/** Demo access is deliberately limited to explicit selections on a local development server. */
export function isDemoMode(): boolean {
  if (!import.meta.env.DEV || !['localhost', '127.0.0.1'].includes(window.location.hostname)) return false;
  return new URLSearchParams(window.location.search).get('demo') === '1' || sessionStorage.getItem('tentrust_demo_role') !== null;
}
export function enterDemo(role: 'landlord' | 'admin' | 'tenant') { sessionStorage.setItem('tentrust_demo_role', role); }
export function exitDemo() { sessionStorage.removeItem('tentrust_demo_role'); }
export function demoRole() { return sessionStorage.getItem('tentrust_demo_role') || 'tenant'; }
