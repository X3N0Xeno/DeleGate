import { ApiClientError } from './client';

export function fieldMessages(error: unknown, field: string): string[] {
	if (!(error instanceof ApiClientError)) return [];
	const value = error.errors?.[field];
	if (Array.isArray(value)) return value.filter((item): item is string => typeof item === 'string');
	if (typeof value === 'string') return [value];
	return [];
}

export function messageFromError(error: unknown, fallback: string): string {
	return error instanceof Error ? error.message : fallback;
}
