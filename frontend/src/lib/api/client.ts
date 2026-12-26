import { browser } from '$app/env';
import type { ApiEnvelope, ApiError, ApiSuccess } from './types';

export const CSRF_COOKIE_NAME = 'csrftoken';
export const CSRF_HEADER_NAME = 'X-CSRFToken';

export class ApiClientError extends Error {
	readonly status: number;
	readonly error: string;
	readonly errors?: Record<string, unknown>;

	constructor(status: number, error: string, errors?: Record<string, unknown>) {
		super(error);
		this.name = 'ApiClientError';
		this.status = status;
		this.error = error;
		this.errors = errors;
	}
}

type ApiMethod = 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE';

function readCookie(name: string): string | undefined {
	if (!browser) return undefined;
	const prefix = `${name}=`;
	const item = document.cookie.split(';').map((cookie) => cookie.trim()).find((cookie) => cookie.startsWith(prefix));
	return item ? decodeURIComponent(item.slice(prefix.length)) : undefined;
}

function isEnvelope<T>(value: unknown): value is ApiEnvelope<T> {
	return typeof value === 'object' && value !== null && 'ok' in value;
}

export async function apiRequest<T>(
	method: ApiMethod,
	path: string,
	body?: unknown
): Promise<T> {
	if (!browser) {
		throw new Error('The DeleGate API client is browser-only; call it from onMount or a user action.');
	}

	const headers = new Headers({ Accept: 'application/json' });
	if (body !== undefined) headers.set('Content-Type', 'application/json');
	if (method !== 'GET') {
		const csrfToken = readCookie(CSRF_COOKIE_NAME);
		if (csrfToken) headers.set(CSRF_HEADER_NAME, csrfToken);
	}

	const normalizedPath = path.startsWith('/api/v1/') && !path.includes('?') && !path.endsWith('/')
		? `${path}/`
		: path;

	const response = await fetch(normalizedPath, {
		method,
		credentials: 'same-origin',
		headers,
		body: body === undefined ? undefined : JSON.stringify(body)
	});

	let envelope: ApiEnvelope<T> | undefined;
	let rawBody = '';
	try {
		rawBody = await response.text();
		const parsed: unknown = rawBody ? JSON.parse(rawBody) : undefined;
		if (isEnvelope<T>(parsed)) envelope = parsed;
	} catch (error) {
		envelope = undefined;
	}

	if (!envelope) {
		const contentType = response.headers.get('content-type')?.split(';')[0]?.trim() ?? 'unknown';
		const location = typeof window === 'undefined' ? normalizedPath : `${window.location.origin}${normalizedPath}`;
		const preview = rawBody
			.replace(/\s+/g, ' ')
			.trim()
			.slice(0, 160);
		throw new ApiClientError(
			response.status,
			`API response was not valid JSON (${response.status} ${response.statusText || 'HTTP'}, ${contentType}) from ${location}${preview ? `: ${preview}` : '.'}`
		);
	}
	if (!response.ok || !envelope.ok) {
		const apiError = envelope as ApiError;
		throw new ApiClientError(response.status, apiError.error, apiError.errors);
	}

	return (envelope as ApiSuccess<T>).data;
}

export const apiGet = <T>(path: string) => apiRequest<T>('GET', path);
export const apiPost = <T>(path: string, body?: unknown) => apiRequest<T>('POST', path, body);
export const apiPatch = <T>(path: string, body: unknown) => apiRequest<T>('PATCH', path, body);
export const apiPut = <T>(path: string, body: unknown) => apiRequest<T>('PUT', path, body);
export const apiDelete = <T>(path: string) => apiRequest<T>('DELETE', path);
