import { useState, type FormEvent } from "react";
import "./StockSearch.css";

interface Props {
  onSearch: (ticker: string) => void;
  loading?: boolean;
}

const POPULAR = ["msft.us", "aapl.us", "nvda.us", "tsla.us", "asml.nl", "sap.de", "shel.uk", "ry.to"];

export default function StockSearch({ onSearch, loading }: Props) {
  const [value, setValue] = useState("");

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const t = value.trim().toUpperCase();
    if (t) onSearch(t);
  }

  return (
    <div className="stock-search">
      <form onSubmit={handleSubmit} className="stock-search__form">
        <input
          className="stock-search__input"
          type="text"
          placeholder="e.g. msft.us, asml.nl, sap.de, ry.to"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          autoComplete="off"
          spellCheck={false}
        />
        <button className="stock-search__btn" type="submit" disabled={loading || !value.trim()}>
          {loading ? "Loading..." : "Search"}
        </button>
      </form>
      <div className="stock-search__suggestions">
        <span className="stock-search__suggestions-label">Popular:</span>
        {POPULAR.map((t) => (
          <button
            key={t}
            className="stock-search__chip"
            onClick={() => { setValue(t); onSearch(t); }}
          >
            {t}
          </button>
        ))}
      </div>
    </div>
  );
}
