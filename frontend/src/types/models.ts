// Domain models: Property, Unit, Tenant, Lease, Payment, MaintenanceRequest.
export type PropertyType =
  "single_family" | "multi_family" | "condo" | "student_house";
/** Whether a unit can be leased. Occupancy is derived from active leases. */
export type UnitStatus = "available" | "unavailable";
/** vacant 0/n, partial (shared room, some places taken), full n/n. */
export type UnitOccupancy = "vacant" | "partial" | "full" | "unavailable";
export type LeaseStatus = "draft" | "active" | "expired" | "terminated";
export type InvoiceStatus = "open" | "paid" | "partial" | "overdue" | "void";
export type PaymentMethod =
  "bank_transfer" | "card" | "cash" | "check" | "other";
export type MaintenancePriority = "low" | "medium" | "high" | "emergency";
export type MaintenanceStatus =
  "open" | "assigned" | "in_progress" | "resolved" | "closed";

export interface Property {
  id: string;
  owner_id: string;
  name: string;
  address_line1: string;
  address_line2: string | null;
  city: string;
  region: string;
  postal_code: string;
  country: string;
  property_type: PropertyType;
  /** Bathrooms shared by a whole student house; null otherwise. */
  shared_bathrooms: string | null;
  created_at: string;
  updated_at: string;
}
export interface Unit {
  id: string;
  property_id: string;
  label: string;
  bedrooms: string;
  bathrooms: string;
  square_feet: number | null;
  market_rent: string;
  status: UnitStatus;
  /** People who can hold a lease at once (2 for a shared room). */
  capacity: number;
  /** Active leases covering today. */
  occupied_places: number;
  occupancy: UnitOccupancy;
  created_at: string;
  updated_at: string;
}
export interface Tenant {
  id: string;
  user_id: string | null;
  full_name: string;
  email: string;
  phone: string;
  emergency_contact: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}
export interface Lease {
  id: string;
  unit_id: string;
  tenant_id: string;
  start_date: string;
  end_date: string;
  rent_amount: string;
  deposit_amount: string;
  billing_day: number;
  status: LeaseStatus;
  /** Place held in the unit (2 = second person in a shared room); null for drafts. */
  place: number | null;
  created_at: string;
  updated_at: string;
}
export interface Invoice {
  id: string;
  lease_id: string;
  period_start: string;
  period_end: string;
  amount_due: string;
  late_fee_amount: string | null;
  due_date: string;
  status: InvoiceStatus;
  created_at: string;
  updated_at: string;
}
export interface Payment {
  id: string;
  invoice_id: string;
  amount: string;
  paid_at: string;
  method: PaymentMethod;
  reference: string | null;
  created_at: string;
  updated_at: string;
}
export interface MaintenanceRequest {
  id: string;
  unit_id: string;
  reported_by: string;
  title: string;
  description: string;
  priority: MaintenancePriority;
  status: MaintenanceStatus;
  assigned_to: string | null;
  resolved_at: string | null;
  created_at: string;
  updated_at: string;
}
export interface MaintenanceComment {
  id: string;
  request_id: string;
  author_id: string;
  body: string;
  created_at: string;
  updated_at: string;
}
export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}
