/**
 * Early form feedback for salary inputs. Checks finite, nonnegative amounts against the
 * database NUMERIC(12,2) upper bound; backend schemas still enforce the full saved-record
 * contract.
 */

export const MAX_SALARY_AMOUNT = 9_999_999_999.99;

/**
 * Validate an optional salary input without converting the form state to floating-point
 * storage. Returns a field message or undefined; server validation remains final.
 */
export function validateSalaryAmount(value: string): string | undefined {
  if (!value) return undefined;
  const amount = Number(value);
  if (!Number.isFinite(amount) || amount < 0) {
    return "Enter a valid non-negative salary.";
  }
  if (amount > MAX_SALARY_AMOUNT) {
    return "Salary must be no more than 9,999,999,999.99.";
  }
  return undefined;
}
