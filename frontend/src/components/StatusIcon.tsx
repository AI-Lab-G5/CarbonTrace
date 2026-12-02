const paths = {
  info: 'M12 11v5m0-8v.2',
  warning: 'M12 7v6m0 3v.2',
  success: 'm8 12 3 3 5-6',
  inactive: 'M8 12h8',
};

export function StatusIcon({ kind = 'info' }: { kind?: keyof typeof paths }) {
  return <svg className="status-icon" aria-hidden="true" width="16" height="16" viewBox="0 0 24 24"
    fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
    <circle cx="12" cy="12" r="9"/><path d={paths[kind]}/>
  </svg>;
}
