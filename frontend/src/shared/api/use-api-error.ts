import axios from 'axios';
import type { ApiError } from '@/shared/types/common';

export function getApiError(error: unknown): ApiError {
  if (axios.isAxiosError(error)) {
    const payload = error.response?.data as Partial<ApiError> | undefined;
    return {
      status: payload?.status ?? error.response?.status ?? 0,
      code: payload?.code ?? 'REQUEST_FAILED',
      message: payload?.message ?? error.message ?? 'Something went wrong. Please try again.',
      timestamp: payload?.timestamp ?? new Date().toISOString(),
    };
  }
  return { status: 0, code: 'UNKNOWN_ERROR', message: error instanceof Error ? error.message : 'Something went wrong. Please try again.', timestamp: new Date().toISOString() };
}

export function useApiError() {
  return {
    report(error: unknown) {
      const detail = getApiError(error);
      window.dispatchEvent(new CustomEvent('firstgear:toast', { detail: { message: detail.message, tone: 'error' } }));
      return detail;
    },
  };
}
