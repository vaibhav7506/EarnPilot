const TRACE_ID_PATTERN = /^[A-Za-z0-9._-]{1,128}$/;

export function traceIdFromRequest(request: Request): string {
  const supplied = request.headers.get("x-trace-id");
  return supplied && TRACE_ID_PATTERN.test(supplied) ? supplied : crypto.randomUUID();
}
