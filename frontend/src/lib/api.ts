export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function getDemoToken(
  role: "citizen" | "clerk" | "reviewer" | "admin" = "reviewer",
): Promise<string> {
  const res = await fetch(`${API_BASE}/api/v1/auth/token`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id: `web-${role}`, role }),
  });
  if (!res.ok) {
    throw new Error("Failed to obtain demo auth token");
  }
  const data = (await res.json()) as { access_token: string };
  return data.access_token;
}

export interface BBox {
  page: number;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

export interface RecordField {
  value: string | number | null;
  raw_text?: string | null;
  confidence: number;
  bbox?: BBox | null;
  null_reason?: string | null;
}

export interface ValidationIssue {
  id: string;
  type: string;
  severity: "low" | "medium" | "high";
  field: string;
  bbox?: BBox | null;
  rule_id?: string | null;
  source_citation?: string | null;
  explanation: string;
  suggested_action: string;
}

export interface JobResponse {
  job_id: string;
  status: string;
  current_agent: string;
  doc_type: string | null;
  route: string | null;
  doc_confidence: number | null;
  steps: { agent: string; status: string; timestamp: string }[];
  record_id: string | null;
  record: Record<string, RecordField | unknown> | null;
  issues: ValidationIssue[];
}
