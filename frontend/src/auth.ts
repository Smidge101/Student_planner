import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { ApiError, api } from './api'
import type { Me } from './types'

const ME_KEY = ['me']

/** The logged-in user, or null when logged out. */
export function useMe() {
  return useQuery({
    queryKey: ME_KEY,
    queryFn: async () => {
      try {
        return await api<Me>('/auth/me/')
      } catch (error) {
        if (error instanceof ApiError && (error.status === 401 || error.status === 403)) return null
        throw error
      }
    },
    staleTime: 60_000,
  })
}

export interface SignupData {
  full_name: string
  email: string
  username: string
  password: string
  password_confirm: string
  email_reminders: boolean
  timezone?: string
}

export function useSignup() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (data: SignupData) => api<Me>('/auth/signup/', 'POST', data),
    onSuccess: (me) => queryClient.setQueryData(ME_KEY, me),
  })
}

export function useLogin() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (data: { username: string; password: string }) =>
      api<Me>('/auth/login/', 'POST', data),
    onSuccess: (me) => {
      queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== 'me' })
      queryClient.setQueryData(ME_KEY, me)
    },
  })
}

export function useLogout() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => api<void>('/auth/logout/', 'POST'),
    onSuccess: () => {
      // Drop every cached response so the next user never sees this one's data.
      queryClient.clear()
      queryClient.setQueryData(ME_KEY, null)
    },
  })
}

export type ProfileUpdate = Partial<
  Pick<
    Me['profile'],
    | 'theme_mode'
    | 'accent_color'
    | 'timezone'
    | 'email_reminders'
    | 'reminder_hours_before'
    | 'event_reminders'
    | 'event_reminder_minutes_before'
    | 'tour_done'
  >
> & { display_name?: string; full_name?: string }

export function useUpdateProfile() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (data: ProfileUpdate) => api<Me>('/auth/me/', 'PATCH', data),
    onSuccess: (me) => queryClient.setQueryData(ME_KEY, me),
  })
}

/** The browser's IANA time zone, e.g. "America/New_York". */
export function browserTimeZone() {
  return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
}

export function useChangePassword() {
  return useMutation({
    mutationFn: (data: { current_password: string; new_password: string; new_password_confirm: string }) =>
      api<{ detail: string }>('/auth/change-password/', 'POST', data),
  })
}

export function useChangeEmail() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (data: { email: string; current_password: string }) => api<Me>('/auth/change-email/', 'POST', data),
    onSuccess: (me) => queryClient.setQueryData(ME_KEY, me),
  })
}

export function useDeleteAccount() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (data: { current_password: string }) => api<void>('/auth/delete-account/', 'POST', data),
    onSuccess: () => {
      queryClient.clear()
      queryClient.setQueryData(ME_KEY, null)
    },
  })
}

export function useRequestPasswordReset() {
  return useMutation({
    mutationFn: (data: { email: string }) => api<{ detail: string }>('/auth/password-reset/', 'POST', data),
  })
}

export function useConfirmPasswordReset() {
  return useMutation({
    mutationFn: (data: { uid: string; token: string; new_password: string; new_password_confirm: string }) =>
      api<{ detail: string }>('/auth/password-reset/confirm/', 'POST', data),
  })
}

export function useVerifyEmail() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (token: string) => api<{ detail: string; email: string }>('/auth/verify-email/', 'POST', { token }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ME_KEY }),
  })
}

export function useResendVerification() {
  return useMutation({
    mutationFn: () => api<{ detail: string }>('/auth/resend-verification/', 'POST'),
  })
}

export function useStartDemo() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => api<Me>('/auth/demo/', 'POST', { timezone: browserTimeZone() }),
    onSuccess: (me) => {
      queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== 'me' })
      queryClient.setQueryData(ME_KEY, me)
    },
  })
}
