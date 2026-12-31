import { createReadStream } from 'node:fs';
import { stat } from 'node:fs/promises';
import { pipeline } from 'node:stream/promises';

export class HttpError extends Error {
  constructor(status, message, headers = {}) {
    super(message);
    this.status = status;
    this.headers = headers;
  }
}

export async function readBody(request, limit) {
  const chunks = [];
  let size = 0;
  for await (const chunk of request) {
    size += chunk.length;
    if (size > limit) throw new HttpError(413, 'That file is too large');
    chunks.push(chunk);
  }
  return Buffer.concat(chunks);
}

/** The fields of a submitted form. Files come out as Blobs. */
export async function readForm(request, limit) {
  const body = await readBody(request, limit);
  try {
    const form = await new Response(body, { headers: { 'Content-Type': request.headers['content-type'] ?? '' } }).formData();
    return Object.fromEntries(form);
  } catch {
    throw new HttpError(400, 'Expected a form');
  }
}

export function sendJson(response, status, data, headers = {}) {
  response.writeHead(status, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store', ...headers });
  response.end(JSON.stringify(data));
}

export async function sendFile(response, file, type) {
  const { size } = await stat(file).catch(() => {
    throw new HttpError(404, 'Not found');
  });
  response.writeHead(200, { 'Content-Type': type, 'Content-Length': size, 'X-Content-Type-Options': 'nosniff' });
  await pipeline(createReadStream(file), response);
}
