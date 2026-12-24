import { getMe } from '#lib/api/auth';
import type { AuthMe, AuthMeAuthenticated } from '#lib/api/types';

type AuthStatus = 'loading' | 'anonymous' | 'authenticated' | 'error';

interface AuthState {
	status: AuthStatus;
	me: AuthMeAuthenticated | null;
	error: string | null;
}

export const authState = $state<AuthState>({
	status: 'loading',
	me: null,
	error: null
});

let bootstrapPromise: Promise<AuthMe> | null = null;

export function setAuthMe(me: AuthMe): void {
	if (me.authenticated) {
		authState.status = 'authenticated';
		authState.me = me;
		authState.error = null;
	} else {
		authState.status = 'anonymous';
		authState.me = null;
		authState.error = null;
	}
}

export function setAuthError(error: unknown): void {
	authState.status = 'error';
	authState.me = null;
	authState.error = error instanceof Error ? error.message : 'Could not reach DeleGate.';
}

export function clearAuth(): void {
	authState.status = 'anonymous';
	authState.me = null;
	authState.error = null;
	bootstrapPromise = null;
}

export function bootstrapAuth(): Promise<AuthMe> {
	if (bootstrapPromise) return bootstrapPromise;
	authState.status = 'loading';
	const request: Promise<AuthMe> = getMe()
		.then((me) => {
			setAuthMe(me);
			return me;
		})
		.catch((error: unknown) => {
			setAuthError(error);
			bootstrapPromise = null;
			throw error;
		});
	bootstrapPromise = request;
	return request;
}
