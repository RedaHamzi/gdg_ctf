/** Client-side validation mirroring panel/backend/security.py. */

export const USERNAME_PATTERN = /^[A-Za-z0-9_]{3,20}$/
export const EMAIL_PATTERN =
  /^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$/

export const PASSWORD_MIN_LENGTH = 8
export const PASSWORD_MAX_BYTES = 72

const encoder = new TextEncoder()

export interface SignupInput {
  username: string
  email: string
  password: string
  confirm: string
}

export type FieldErrors = Partial<Record<keyof SignupInput, string>>

export function validateSignup(input: SignupInput): FieldErrors {
  const errors: FieldErrors = {}
  const username = input.username.trim()
  if (!USERNAME_PATTERN.test(username)) {
    errors.username = '3–20 characters: letters, numbers, or underscore.'
  }
  if (!EMAIL_PATTERN.test(input.email.trim())) {
    errors.email = 'Enter a valid email address.'
  }
  if (input.password.length < PASSWORD_MIN_LENGTH) {
    errors.password = 'Password must be at least 8 characters.'
  } else if (encoder.encode(input.password).length > PASSWORD_MAX_BYTES) {
    errors.password = 'Password must be at most 72 bytes.'
  }
  if (input.confirm !== input.password) {
    errors.confirm = 'Passwords do not match.'
  }
  return errors
}

export function hasErrors(errors: FieldErrors): boolean {
  return Object.keys(errors).length > 0
}
