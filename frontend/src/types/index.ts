export type User = {
  id: string;
  email: string;
  full_name: string;
  business_name?: string;
  created_at?: string;
};

export type CalculationStatus = 'MATH_CONSISTENT' | 'MATH_DISCREPANCY' | 'INCOMPLETE_DATA';
export type ReviewStatus = 'PENDING_REVIEW' | 'HUMAN_CONFIRMED';
export type ProcessingStatus = 'UPLOADED' | 'PROCESSING' | 'COMPLETED' | 'FAILED';

export type InvoiceLineItem = {
  id?: string;
  item_name: string;
  hsn_code?: string;
  quantity: number;
  unit_price: number;
  discount?: number;
  tax_rate?: number; // e.g. 18 for 18%
  tax_amount?: number;
  line_total: number;
  confidence?: number; // 0.0 - 1.0
};

export type InvoiceTax = {
  id?: string;
  tax_type: 'CGST' | 'SGST' | 'IGST' | 'CESS';
  rate?: number;
  taxable_amount?: number;
  tax_amount: number;
};

export type ValidationIssue = {
  id?: string;
  severity: 'ERROR' | 'WARNING' | 'INFO';
  issue_type: string;
  field_name?: string;
  line_item_index?: number;
  message: string;
  extracted_value?: string;
  expected_value?: string;
};

export type InvoiceCorrection = {
  id: string;
  field_name: string;
  old_value?: string;
  new_value?: string;
  created_at: string;
  user_name?: string;
};

export type Invoice = {
  id: string;
  user_id?: string;
  invoice_number?: string;
  invoice_date?: string;
  due_date?: string;
  invoice_type: string; // TAX_INVOICE, BILL_OF_SUPPLY, RECEIPT
  currency: string;
  
  // Vendor
  vendor_name?: string;
  vendor_address?: string;
  vendor_gstin?: string;
  vendor_phone?: string;
  vendor_email?: string;

  // Customer
  customer_name?: string;
  customer_address?: string;
  customer_gstin?: string;

  // Financials
  subtotal?: number;
  discount_amount?: number;
  taxable_amount?: number;
  cgst_amount?: number;
  sgst_amount?: number;
  igst_amount?: number;
  other_charges?: number;
  round_off?: number;
  grand_total?: number;

  // Statuses
  processing_status: ProcessingStatus;
  calculation_status: CalculationStatus;
  review_status: ReviewStatus;
  overall_confidence?: number;
  
  // Flags
  is_demo: boolean;
  is_duplicate: boolean;
  duplicate_of_id?: string;
  duplicate_reason?: string;

  // Preservation of user corrections & raw OCR
  raw_extracted_data?: string;
  has_user_corrections?: boolean;
  correction_history?: InvoiceCorrection[];

  // Associated files & collections
  file_url?: string;
  storage_provider?: string;
  original_filename?: string;
  mime_type?: string;
  page_count?: number;

  line_items: InvoiceLineItem[];
  taxes: InvoiceTax[];
  validation_issues: ValidationIssue[];
  corrections?: InvoiceCorrection[];
  
  created_at: string;
  updated_at: string;
};

export type DashboardStats = {
  total_invoices: number;
  total_expenditure: number;
  total_gst_paid: number;
  pending_review_count: number;
  math_discrepancy_count: number;
  verified_count: number;
  demo_invoices_count: number;
};

export type CorrectionSuggestion = {
  field_name: keyof Invoice;
  suggested_value: number;
  formatted_value: string;
  reason: string;
};

export type RecalculateResponse = {
  calculation_status: CalculationStatus;
  calculated_grand_total: number;
  has_discrepancy: boolean;
  issues: ValidationIssue[];
  suggestions: CorrectionSuggestion[];
};

export type VendorSpend = {
  vendor_name: string;
  spend: number;
  invoice_count: number;
};

export type MonthlySpend = {
  month: string;
  label: string;
  spend: number;
  invoice_count: number;
};

export type ReportsSummary = {
  total_spend: number;
  total_invoices: number;
  avg_invoice_value: number;
  top_vendors: VendorSpend[];
  monthly_spending?: MonthlySpend[];
  status_distribution: {
    consistent: number;
    discrepancy: number;
    incomplete: number;
    pending_review: number;
    verified: number;
  };
  tax_breakdown: {
    taxable_base: number;
    cgst: number;
    sgst: number;
    igst: number;
    total_tax: number;
  };
};
