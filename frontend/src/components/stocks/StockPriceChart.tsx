import { useEffect, useRef } from "react";
import {
  createChart,
  type IChartApi,
  type ISeriesApi,
  type AreaSeriesPartialOptions,
  ColorType,
} from "lightweight-charts";
import type { OHLCVPoint } from "../../types/stock";

interface Props {
  history: OHLCVPoint[];
  currency?: string | null;
}

export default function StockPriceChart({ history, currency }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Area"> | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;

    const chart = createChart(containerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: "#1c2128" },
        textColor: "#8b949e",
      },
      grid: {
        vertLines: { color: "#30363d" },
        horzLines: { color: "#30363d" },
      },
      rightPriceScale: {
        borderColor: "#30363d",
      },
      timeScale: {
        borderColor: "#30363d",
        timeVisible: true,
      },
      crosshair: {
        vertLine: { color: "#388bfd", labelBackgroundColor: "#388bfd" },
        horzLine: { color: "#388bfd", labelBackgroundColor: "#388bfd" },
      },
      width: containerRef.current.clientWidth,
      height: 300,
    });

    const series = chart.addAreaSeries({
      lineColor: "#388bfd",
      topColor: "rgba(56,139,253,0.3)",
      bottomColor: "rgba(56,139,253,0.02)",
      lineWidth: 2,
      priceFormat: {
        type: "price",
        precision: 2,
        minMove: 0.01,
      },
    } as AreaSeriesPartialOptions);

    chartRef.current = chart;
    seriesRef.current = series;

    const resizeObserver = new ResizeObserver(() => {
      if (containerRef.current) {
        chart.applyOptions({ width: containerRef.current.clientWidth });
      }
    });
    resizeObserver.observe(containerRef.current);

    return () => {
      resizeObserver.disconnect();
      chart.remove();
    };
  }, []);

  useEffect(() => {
    if (!seriesRef.current || !history.length) return;
    const data = history
      .filter((pt) => pt.close !== null)
      .map((pt) => ({ time: pt.date as `${number}-${number}-${number}`, value: pt.close! }));
    seriesRef.current.setData(data);
    chartRef.current?.timeScale().fitContent();
  }, [history]);

  return (
    <div>
      <div ref={containerRef} style={{ width: "100%", borderRadius: 8, overflow: "hidden" }} />
      {currency && (
        <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 6, textAlign: "right" }}>
          Price in {currency}
        </div>
      )}
    </div>
  );
}
