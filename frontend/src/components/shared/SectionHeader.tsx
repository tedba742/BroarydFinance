interface Props {
  title: string;
  subtitle?: string;
}

export default function SectionHeader({ title, subtitle }: Props) {
  return (
    <div style={{ marginBottom: 20 }}>
      <h2 style={{ fontSize: 18, color: "var(--text-primary)" }}>{title}</h2>
      {subtitle && <p style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 4 }}>{subtitle}</p>}
    </div>
  );
}
