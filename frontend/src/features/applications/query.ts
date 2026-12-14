/**
 * Translates application-list filters from UI camelCase into backend query parameter
 * names. Empty optional filters (and the default "all" view) are omitted; sorting and
 * pagination are sent explicitly.
 */

import type { ApplicationFilters } from "./types";

/**
 * Translate UI filter names into backend query names. Blank optional filters are omitted,
 * while pagination and ordering are always explicit.
 */
export function buildApplicationQuery(filters: ApplicationFilters) {
  return {
    ...(filters.view !== "all" ? { view: filters.view } : {}),
    ...(filters.search ? { search: filters.search } : {}),
    ...(filters.ownerId ? { owner_id: filters.ownerId } : {}),
    ...(filters.status ? { status: filters.status } : {}),
    ...(filters.workArrangement
      ? { work_arrangement: filters.workArrangement }
      : {}),
    ...(filters.employmentType
      ? { employment_type: filters.employmentType }
      : {}),
    sort_by: filters.sortBy,
    sort_order: filters.sortOrder,
    page: filters.page,
    page_size: filters.pageSize,
  };
}
