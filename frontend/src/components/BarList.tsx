/** Accessible horizontal bar list: values are always printed as text, bars are decorative. */
export function BarList({
  title,
  data,
  colorFor,
}: {
  title: string;
  data: Record<string, number>;
  colorFor?: (key: string) => string;
}) {
  const entries = Object.entries(data).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1, ...entries.map(([, v]) => v));
  return (
    <section className="card">
      <h3>{title}</h3>
      {entries.length === 0 ? (
        <p className="muted">No data</p>
      ) : (
        <ul className="barlist">
          {entries.map(([k, v]) => (
            <li key={k}>
              <span className="barlist-label">{k}</span>
              <span className="barlist-track" aria-hidden="true">
                <span
                  className="barlist-bar"
                  style={{ width: `${(v / max) * 100}%`, background: colorFor?.(k) }}
                />
              </span>
              <span className="barlist-value">{v}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
