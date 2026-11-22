/**
 * Formats API and validation errors into user-friendly, safe strings.
 * Never exposes raw SQL errors, stack traces, or technical database internals.
 */

interface PydanticErrorItem {
  type?: string;
  loc?: Array<string | number>;
  msg?: string;
  input?: unknown;
  ctx?: Record<string, unknown>;
}

export function formatApiError(
  err: any,
  fallbackMessage: string = 'An unexpected error occurred. Please try again.'
): string {
  if (!err) return fallbackMessage;

  // Handle network / offline errors
  if (err.code === 'ERR_NETWORK' || err.message === 'Network Error') {
    return 'Unable to reach the server. Please check your internet connection.';
  }

  // Handle HTTP responses
  const response = err.response;
  if (response) {
    const status = response.status;
    const data = response.data;

    // Server-side internal errors (5xx)
    if (status >= 500) {
      return 'Something went wrong on our end. Please try again shortly.';
    }

    // Common auth errors
    if (status === 401) {
      if (typeof data?.detail === 'string' && !isTechnicalError(data.detail)) {
        return data.detail;
      }
      return 'Incorrect email or password. Please try again.';
    }

    if (status === 403) {
      return 'You do not have permission to perform this action.';
    }

    // Detail field from FastAPI / Starlette
    const detail = data?.detail;

    // Handle Pydantic 422 validation array: [{ type, loc, msg, input, ctx }]
    if (Array.isArray(detail) && detail.length > 0) {
      const messages = detail
        .map((item: PydanticErrorItem) => {
          if (!item || typeof item !== 'object') return null;
          const field = Array.isArray(item.loc) && item.loc.length > 0
            ? cleanFieldName(String(item.loc[item.loc.length - 1]))
            : null;
          const rawMsg = item.msg || 'Invalid value';
          const cleanMsg = cleanValidationMessage(rawMsg);
          return field ? `${field}: ${cleanMsg}` : cleanMsg;
        })
        .filter(Boolean);

      if (messages.length > 0) {
        return messages.join('. ');
      }
    }

    // Handle string detail (e.g. 400 "Email already registered")
    if (typeof detail === 'string') {
      if (isTechnicalError(detail)) {
        return 'Unable to process your request. Please verify the information entered.';
      }
      return detail;
    }

    // Handle object detail
    if (detail && typeof detail === 'object') {
      if (typeof detail.message === 'string' && !isTechnicalError(detail.message)) {
        return detail.message;
      }
      if (typeof detail.msg === 'string' && !isTechnicalError(detail.msg)) {
        return detail.msg;
      }
    }
  }

  // Handle generic error message
  if (typeof err.message === 'string' && !isTechnicalError(err.message)) {
    return err.message;
  }

  return fallbackMessage;
}

/**
 * Checks whether an error string contains sensitive technical information
 * like database queries, tracebacks, or SQL exceptions.
 */
function isTechnicalError(text: string): boolean {
  const sensitivePatterns = [
    /traceback/i,
    /operationalerror/i,
    /integrityerror/i,
    /programmingerror/i,
    /sqlalchemy/i,
    /select\s+/i,
    /insert\s+into/i,
    /update\s+/i,
    /delete\s+from/i,
    /syntax\s+error/i,
    /internal\s+server\s+error/i,
    /foreign\s+key/i,
    /unique\s+constraint/i,
    /exception\s+at/i,
    /file\s+".*?",\s+line\s+\d+/i,
  ];

  return sensitivePatterns.some((pattern) => pattern.test(text));
}

/**
 * Converts internal schema field names to friendly human labels.
 */
function cleanFieldName(field: string): string {
  const fieldMap: Record<string, string> = {
    email: 'Email',
    password: 'Password',
    full_name: 'Full Name',
    business_name: 'Business Name',
    username: 'Email',
  };
  return fieldMap[field] || field.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());
}

/**
 * Normalizes Pydantic messages for clean user display.
 */
function cleanValidationMessage(msg: string): string {
  // e.g. "String should have at least 6 characters" -> "Must have at least 6 characters"
  return msg
    .replace(/^String should have/i, 'Must have')
    .replace(/^Value error,\s*/i, '');
}
