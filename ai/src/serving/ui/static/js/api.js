/**
 * Klien HTTP untuk UI demo internal.
 * Semua panggilan lewat /api/v1 agar tidak ada key di browser.
 */

const API_BASE = "/api/v1";

export class ApiClientError extends Error {
  constructor(code, message, status, details = []) {
    super(message);
    this.name = "ApiClientError";
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

async function parseEnvelope(response) {
  let payload;
  try {
    payload = await response.json();
  } catch {
    throw new ApiClientError(
      "INVALID_RESPONSE",
      "Server mengirim respons yang tidak bisa dibaca.",
      response.status,
    );
  }

  if (!response.ok || payload.success !== true) {
    const error = payload?.error ?? {};
    throw new ApiClientError(
      error.code ?? "INTERNAL_ERROR",
      error.message ?? "Permintaan gagal.",
      response.status,
      error.details ?? [],
    );
  }

  return payload.data;
}

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    method: options.method ?? "GET",
    headers: {
      Accept: "application/json",
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...(options.headers ?? {}),
    },
    body: options.body ? JSON.stringify(options.body) : undefined,
    signal: options.signal,
  });
  return parseEnvelope(response);
}

export function getHealth() {
  return request("/health");
}

export function chat(payload, signal) {
  return request("/chat", { method: "POST", body: payload, signal });
}

export function classifyIntent(payload, signal) {
  return request("/classify-intent", { method: "POST", body: payload, signal });
}

export function getPriceOptions(signal) {
  return request("/price-options", { signal });
}

export function predictPrice(payload, signal) {
  return request("/predict-price", { method: "POST", body: payload, signal });
}

export function getRoomsAnalysis(signal) {
  return request("/rooms-analysis", { signal });
}

export function retrieve(payload, signal) {
  return request("/retrieve", { method: "POST", body: payload, signal });
}

/**
 * Baca SSE dari POST /chat/stream. Memakai fetch + ReadableStream karena
 * EventSource tidak mendukung body POST.
 */
export async function chatStream(payload, handlers = {}, signal) {
  const response = await fetch(`${API_BASE}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify(payload),
    signal,
  });

  if (!response.ok) {
    await parseEnvelope(response);
    return;
  }
  if (!response.body) {
    throw new ApiClientError("STREAM_UNAVAILABLE", "Streaming tidak didukung browser.", 503);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  const dispatch = (event, data) => {
    if (event === "meta") handlers.onMeta?.(data);
    else if (event === "token") handlers.onToken?.(data);
    else if (event === "sources") handlers.onSources?.(data);
    else if (event === "done") handlers.onDone?.(data);
    else if (event === "error") handlers.onError?.(data);
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let boundary = buffer.indexOf("\n\n");
    while (boundary >= 0) {
      const block = buffer.slice(0, boundary).trim();
      buffer = buffer.slice(boundary + 2);
      if (block) {
        let event = "message";
        const dataLines = [];
        for (const line of block.split("\n")) {
          if (line.startsWith("event:")) event = line.slice(6).trim();
          else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
        }
        const raw = dataLines.join("\n");
        let data = raw;
        try {
          data = raw ? JSON.parse(raw) : {};
        } catch {
          data = raw;
        }
        dispatch(event, data);
      }
      boundary = buffer.indexOf("\n\n");
    }
  }
}
