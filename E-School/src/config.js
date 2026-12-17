// Runtime configuration. Override at build time with VITE_* variables.
//
// APP_URL   - the live EduCore workspace (login, registration API).
// CHECKOUT  - online Safepay checkout. Keep OFF until the payments backend
//             (/api/accounts/safepay/*) is deployed and tested end to end.
export const APP_URL = import.meta.env.VITE_APP_URL || 'https://educore.lms.novulabs.net'
export const API_BASE = import.meta.env.VITE_API_BASE || APP_URL
export const CHECKOUT_ENABLED = import.meta.env.VITE_ENABLE_CHECKOUT === 'true'
