interface Props {
  message: string;
}

export default function ErrorBanner({ message }: Props) {
  return (
    <div style={{
      background: "rgba(255,82,82,0.12)",
      border: "1px solid var(--red)",
      borderRadius: "var(--radius)",
      padding: "12px 16px",
      color: "var(--red)",
      fontSize: 13,
    }}>
      {message}
    </div>
  );
}
