export async function api(path, { method = "GET", data, signal } = {}) {
  const response = await fetch("/" + path, {
    method,
    signal,
    credentials: "same-origin",
    headers: data === undefined ? {} : { "Content-Type": "application/json" },
    body: data === undefined ? undefined : JSON.stringify(data),
  });
  let result;
  try {
    result = await response.json();
  } catch {
    result = null;
  }
  if (!response.ok) {
    const error = new Error(
      typeof result?.detail === "string"
        ? result.detail
        : "Check your input or try again.",
    );
    error.status = response.status;
    throw error;
  }
  return result;
}
export const params = (values) => new URLSearchParams(values).toString();
export const defaultTopics = [
  "machine learning",
  "natural language processing",
  "computer vision",
  "cloud computing",
  "blockchain",
  "genomics",
  "information retrieval",
  "statistics",
  "databases",
  "network security",
  "recommendation systems",
  "deep learning",
];
export const splitTopics = (s) =>
  s
    .split(",")
    .map((t) => t.trim())
    .filter(Boolean);
