export interface Machine {
  machine_id: string;
  model_name: string;
  bay_location: string;
  status: 'RUNNING' | 'ALARM' | 'UNDER_MAINTENANCE' | string;
  active_alarm_code: string | null;
  downtime_cost_per_hr_inr: number;
  last_service_date: string;
  updated_at: string;
}

export interface SparePart {
  part_sku: string;
  part_name: string;
  compatible_models: string;
  bin_location: string;
  available_qty: number;
  reserved_qty: number;
  unit_cost_inr: number;
  emergency_markup_cost_inr: number;
  reorder_threshold: number;
  updated_at: string;
}

export interface WorkOrder {
  wo_id: string;
  machine_id: string;
  fault_summary: string;
  cited_doc_id: string;
  reserved_part_sku: string | null;
  reserved_qty: number;
  loto_verified: number;
  priority: string;
  status: string;
  cmms_sync_status?: string | null;
  cmms_external_id?: string | null;
  cmms_latency_ms?: number | null;
  created_at: string;
}

export interface PendingAction {
  action_id: string;
  action_type: string;
  machine_id: string;
  fault_summary: string;
  cited_doc_id: string;
  part_sku: string | null;
  qty_to_reserve: number;
  loto_required: number;
  priority: string;
  readback_summary_en: string;
  status: 'AWAITING_SPEECH_CONFIRM' | 'COMMITTED' | 'CANCELLED' | string;
  created_at: string;
  resolved_at: string | null;
}

export interface AuditMutationRow {
  mutation_id: string;
  timestamp: string;
  tool_name: string;
  table_name: string;
  record_key: string;
  before_json: string;
  after_json: string;
  trigger_context: string;
}

export interface ProviderInfo {
  provider: string;
  model: string;
  location: string | null;
  voice: string;
  language_code: string;
  vertex_auth_mode?: string | null;
  cmms_mode?: 'sandbox' | 'live' | string;
  cmms_endpoint?: string;
}

export interface FloorState {
  machines: Machine[];
  spare_parts: SparePart[];
  work_orders: WorkOrder[];
  pending_actions: PendingAction[];
  audit_mutations: AuditMutationRow[];
  provider?: ProviderInfo;
}

export interface Citation {
  doc_id: string;
  doc_title: string;
  section_ref: string;
  page_ref: string;
  machine_model: string;
  alarm_codes: string;
  snippet: string;
  safety_critical: boolean;
}

export interface TranscriptBubble {
  id: string;
  role: 'user' | 'model';
  text: string;
  streaming: boolean;
  interrupted?: boolean;
  timestamp: string;
}

export interface ToolTiming {
  tool: string;
  tool_rt_ms: number;
  status: string;
}
