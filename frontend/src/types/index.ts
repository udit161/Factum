export interface GatewayConnector {
  id: string;
  name: string;
  provider: "stripe" | "adyen" | "razorpay" | "mock";
  environment: "sandbox" | "production";
  status: string;
  masked_preview: Record<string, string>;
  encryption_algorithm: string;
  webhook_endpoint: string;
  created_at: string;
}

export interface PostPurchaseLog {
  timestamp: string;
  event_type: string;
  detail: string;
  ip?: string;
  device_fingerprint?: string;
}

export interface OrderRecord {
  order_id: string;
  gateway_id: string;
  customer_id: string;
  customer_name: string;
  customer_email: string;
  amount: number;
  currency: string;
  product_name: string;
  product_type: string;
  checkout_ip: string;
  checkout_location: string;
  device_fingerprint: string;
  historical_ips: string[];
  historical_devices: string[];
  otp_verified: boolean;
  three_ds_status: string;
  avs_result: string;
  cvv_match: boolean;
  shipping_address: string;
  courier_name: string;
  tracking_number: string;
  delivery_status: string;
  delivered_at: string | null;
  delivery_proof: Record<string, unknown>;
  post_purchase_logs: PostPurchaseLog[];
  purchased_at: string;
}

export interface ProofFlag {
  rule_id: string;
  category: string;
  severity: "critical" | "high" | "medium" | "info";
  contradicts_claim: boolean;
  weight: number;
  summary: string;
  evidence_refs: string[];
}

export interface AgentTraceStep {
  node: string;
  status: string;
  started_at: string;
  completed_at: string;
  summary: string;
  details: Record<string, unknown>;
}

export interface DisputeCase {
  dispute_id: string;
  order_id: string;
  gateway_provider: string;
  reason_code: string;
  reason_category: string;
  buyer_claim: string;
  claimed_amount: number;
  currency: string;
  status: string;
  contradiction_score: number;
  risk_level: "HIGH_CONTRADICTION" | "MODERATE_CONTRADICTION" | "LOW_CONTRADICTION" | string;
  recommended_action: string;
  proof_flags: ProofFlag[];
  collected_evidence: {
    customer?: { customer_id?: string; name?: string; email?: string };
    transaction?: { amount?: number; currency?: string; product_name?: string; purchased_at?: string };
    telemetry?: {
      checkout_ip?: string;
      checkout_location?: string;
      device_fingerprint?: string;
      ip_matches_history?: boolean;
      device_matches_history?: boolean;
      historical_ips?: string[];
      historical_devices?: string[];
    };
    authentication?: {
      otp_verified?: boolean;
      three_ds_status?: string;
      avs_result?: string;
      cvv_match?: boolean;
    };
    fulfillment?: {
      shipping_address?: string;
      courier_name?: string;
      tracking_number?: string;
      delivery_status?: string;
      delivered_at?: string | null;
      delivery_proof?: Record<string, unknown>;
    };
    post_purchase_logs?: PostPurchaseLog[];
    timeline?: Array<{ timestamp: string; event: string; detail: string }>;
  };
  rebuttal_narrative: string;
  rebuttal_source: string;
  agent_trace: AgentTraceStep[];
  packet_manifest: Record<string, unknown>;
  disputed_at: string;
  updated_at: string;
  customer_name?: string | null;
  product_name?: string | null;
}

export interface SimulateDisputeInput {
  order_id: string;
  reason_code: string;
  buyer_claim: string;
  claimed_amount?: number;
  currency: string;
  gateway_provider: string;
}

export interface MerchantSession {
  email: string;
  merchantName: string;
  merchantId: string;
  role: string;
  gatewayProvider?: "stripe" | "razorpay" | "direct";
  authenticatedAt: string;
}

export interface ConnectGatewayInput {
  name: string;
  provider: "stripe" | "adyen" | "razorpay" | "mock";
  environment: "sandbox" | "production";
  credentials: Record<string, string>;
}
