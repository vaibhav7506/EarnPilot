type LogLevel = "DEBUG" | "INFO" | "WARNING" | "ERROR";

const sensitiveKey =
  /(authorization|cookie|password|passwd|secret|token|api[_-]?key|access[_-]?key|client[_-]?secret|database[_-]?url|private[_-]?key)/i;

export function redactLogValue(value: unknown, key?: string): unknown {
  if (key && sensitiveKey.test(key)) return "[REDACTED]";
  if (typeof value === "string") {
    return value
      .replace(/\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]+/gi, "$1 [REDACTED]")
      .replace(/\b(?:gh[opusr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,})\b/g, "[REDACTED]")
      .replace(/(:\/\/[^:/\s]+:)[^@\s]+(@)/gi, "$1[REDACTED]$2")
      .replace(/([?&](?:token|key|signature|credential|password|secret)=)[^&\s]+/gi, "$1[REDACTED]");
  }
  if (Array.isArray(value)) return value.map((item) => redactLogValue(item));
  if (value && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value).map(([itemKey, item]) => [itemKey, redactLogValue(item, itemKey)]),
    );
  }
  return value;
}

export function logJson(
  level: LogLevel,
  event: string,
  traceId: string,
  fields: Record<string, unknown> = {},
): void {
  process.stdout.write(
    `${JSON.stringify({
      timestamp: new Date().toISOString(),
      level,
      service: "web",
      event,
      trace_id: traceId,
      ...(redactLogValue(fields) as Record<string, unknown>),
    })}\n`,
  );
}
