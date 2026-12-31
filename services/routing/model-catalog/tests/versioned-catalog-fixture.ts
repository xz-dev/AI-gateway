// Loopback stand-in for GET /v1/models?client_version=. Logs status only: never the key or the body.
import { gzipSync } from "node:zlib";
import { captureLog, type CapturedLog, serve, sleep } from "./helpers.ts";

export interface CatalogModel {
  id: string;
}

export interface VersionedCatalogFixtureOptions {
  models: readonly CatalogModel[];
  entitlements: Readonly<Record<string, readonly string[]>>;
  etag: string;
  headerDelayMs?: number;
  bodyDelayMs?: number;
  truncateAt?: number;
}

export interface VersionedCatalogStats {
  requests: number;
  bytes: number;
}

export interface VersionedCatalogFixture {
  url: string;
  stats: VersionedCatalogStats;
  log: CapturedLog;
  close(): Promise<void>;
}

function acceptsGzip(header: string | undefined): boolean {
  if (!header) return false;
  for (const part of header.split(",")) {
    const [name, ...params] = part.trim().split(";");
    if (name?.toLowerCase() !== "gzip") continue;
    const q = params.find((item) => item.trim().startsWith("q="));
    if (!q) return true;
    const value = Number(q.trim().slice(2));
    return Number.isFinite(value) && value > 0;
  }
  return false;
}

function quotedTag(etag: string, gzip: boolean): string {
  return `"${gzip ? `${etag}-gzip` : etag}"`;
}

function matches(header: string | undefined, tag: string): boolean {
  if (!header) return false;
  const wanted = tag.replaceAll('"', "");
  return header.split(",").some((part) => part.trim().replace(/^W\//, "").replaceAll('"', "") === wanted);
}

export async function startVersionedCatalogFixture(
  options: VersionedCatalogFixtureOptions,
): Promise<VersionedCatalogFixture> {
  const stats: VersionedCatalogStats = { requests: 0, bytes: 0 };
  const log = captureLog();
  const server = await serve(async (req, res) => {
    stats.requests += 1;
    const url = new URL(req.url ?? "/", "http://127.0.0.1");
    const token = req.headers.authorization?.startsWith("Bearer ")
      ? req.headers.authorization.slice("Bearer ".length)
      : "";
    const allowed = token ? options.entitlements[token] : undefined;
    const gzip = acceptsGzip(req.headers["accept-encoding"]);
    const tag = quotedTag(options.etag, gzip);
    const send = async (status: number, body: Buffer | null, headers: Record<string, string | number>) => {
      if ((options.headerDelayMs ?? 0) > 0) await sleep(options.headerDelayMs ?? 0);
      if (body === null) {
        res.writeHead(status, headers);
        res.end();
        log.info("catalog", { method: req.method ?? "", path: url.pathname, status, bytes: 0 });
        return;
      }
      if ((options.bodyDelayMs ?? 0) > 0) await sleep(options.bodyDelayMs ?? 0);
      const slice = options.truncateAt === undefined ? body : body.subarray(0, options.truncateAt);
      res.writeHead(status, { ...headers, "Content-Length": body.length });
      stats.bytes += slice.length;
      res.write(slice, () => {
        if (slice.length < body.length) res.destroy();
        else res.end();
      });
      log.info("catalog", { method: req.method ?? "", path: url.pathname, status, bytes: slice.length });
    };

    if (req.method !== "GET" || url.pathname !== "/v1/models" || !url.searchParams.get("client_version")) {
      await send(400, Buffer.alloc(0), { "Cache-Control": "private, no-cache" });
      return;
    }
    if (!allowed) {
      await send(401, Buffer.alloc(0), { "Cache-Control": "private, no-cache" });
      return;
    }
    if (matches(req.headers["if-none-match"], tag)) {
      await send(304, null, { "Cache-Control": "private, no-cache", ETag: tag, Vary: "Authorization, Accept-Encoding" });
      return;
    }
    const data = options.models.filter((model) => allowed.includes(model.id));
    const identity = Buffer.from(JSON.stringify({ object: "list", data }));
    const encoded = gzip ? gzipSync(identity) : identity;
    await send(200, encoded, {
      "Cache-Control": "private, no-cache",
      ETag: tag,
      Vary: "Authorization, Accept-Encoding",
      "Content-Type": "application/json",
      ...(gzip ? { "Content-Encoding": "gzip" } : {}),
    });
  });
  return { url: server.url, stats, log, close: () => server.close() };
}
