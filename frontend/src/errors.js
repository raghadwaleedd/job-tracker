export function errorMessage(err) {
  const data = err.response?.data;
  if (!data) return "Cannot reach the server.";
  if (typeof data === "string") return "Something went wrong.";
  if (data.detail) return data.detail;
  return Object.entries(data)
    .map(([field, msgs]) => `${field}: ${[].concat(msgs).join(" ")}`)
    .join("\n");
}

// { fieldName: "message", _general: "message" } for showing errors next to inputs
export function fieldErrors(err) {
  const data = err.response?.data;
  if (!data || typeof data !== "object") return { _general: errorMessage(err) };
  const out = {};
  for (const [key, value] of Object.entries(data)) {
    const name = key === "detail" || key === "non_field_errors" ? "_general" : key;
    out[name] = [].concat(value).join(" ");
  }
  return out;
}