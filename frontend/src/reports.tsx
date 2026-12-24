import { useState } from "react";
import { api } from "./main";
import { Grid } from "./advanced";
export function Reports({
  params,
  result,
}: {
  params: string;
  result: Record<string, unknown>;
}) {
  const [name, choose] = useState("Daily operations"),
    [format, type] = useState("pdf"),
    [rows, set] = useState<Record<string, unknown>[]>([]),
    [error, fail] = useState("");
  const [history, store] = useState(
    result.history as Record<string, unknown>[],
  );
  async function download(id: string, fmt: string) {
    try {
      const file = await api("/reports/" + id + "/download", undefined, true);
      const a = document.createElement("a");
      a.href = URL.createObjectURL(file);
      a.download = "MediSync-" + id + "." + fmt;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 10000);
    } catch (e) {
      fail((e as Error).message);
    }
  }
  async function generate(preview: boolean) {
    fail("");
    try {
      const r = await api("/reports/generate", {
        ...Object.fromEntries(new URLSearchParams(params)),
        name,
        format,
        preview,
      });
      if (preview) set(r.rows);
      else {
        await download(r.id, format);
        store((await api("/reports")).history);
      }
    } catch (e) {
      fail((e as Error).message);
    }
  }
  return (
    <>
      <section>
        <select aria-label="Report" onChange={(e) => choose(e.target.value)}>
          {(result.kinds as string[]).map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
        <select aria-label="Format" onChange={(e) => type(e.target.value)}>
          {["pdf", "xlsx", "csv"].map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
        <button onClick={() => generate(true)}>Preview</button>
        <button className="primary" onClick={() => generate(false)}>
          Generate and download
        </button>
      </section>
      {error && <p role="alert">{error}</p>}
      <h2>Preview</h2>
      <Grid rows={rows} />
      <h2>Report history</h2>
      <Grid
        rows={history}
        action={(r) => (
          <button onClick={() => download(String(r.id), String(r.format))}>
            Download
          </button>
        )}
      />
    </>
  );
}
