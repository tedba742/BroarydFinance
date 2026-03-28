import "./LoadingSpinner.css";

interface Props {
  size?: "sm" | "md" | "lg";
}

export default function LoadingSpinner({ size = "md" }: Props) {
  return <div className={`spinner spinner--${size}`} />;
}
