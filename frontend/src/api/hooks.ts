import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './client'
import type { Classroom, Faculty, Lecture, Teacher } from './types'

type Params = Record<string, string | number | boolean | null | undefined>

export const useFaculties = (params?: Params) =>
  useQuery({ queryKey: ['faculties', params], queryFn: () => api.get<Faculty[]>('/api/faculties', params) })

export const useClassrooms = (params?: Params) =>
  useQuery({ queryKey: ['classrooms', params], queryFn: () => api.get<Classroom[]>('/api/classrooms', params) })

export const useTeachers = (params?: Params) =>
  useQuery({ queryKey: ['teachers', params], queryFn: () => api.get<Teacher[]>('/api/teachers', params) })

export const useLectures = (params?: Params) =>
  useQuery({ queryKey: ['lectures', params], queryFn: () => api.get<Lecture[]>('/api/lectures', params) })

/**
 * Mutation that refreshes all cached data afterwards. Data is small and changes ripple
 * across views (an allocation changes lectures, timetables, dashboard, history), so a
 * full invalidate keeps every screen correct without per-key bookkeeping.
 */
export function useSave<TVars, TResult = unknown>(fn: (vars: TVars) => Promise<TResult>) {
  const qc = useQueryClient()
  return useMutation({ mutationFn: fn, onSuccess: () => qc.invalidateQueries() })
}
