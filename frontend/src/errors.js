export function errorMessage(err) {
  const data = err.response?.data;
  if (!data) return "Cannot reach the server.";
  if (typeof data === "string") return "Something went wrong.";
  if (data.detail) return data.detail;
  return Object.entries(data)
    .map(([field, msgs]) => `${field}: ${[].concat(msgs).join(" ")}`)
    .join("\n");
}