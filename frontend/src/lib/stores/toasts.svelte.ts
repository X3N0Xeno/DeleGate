export type ToastTone = 'success' | 'error' | 'warning' | 'info';

export interface ToastMessage {
	id: number;
	message: string;
	tone: ToastTone;
}

export const toastState = $state<{ items: ToastMessage[] }>({ items: [] });
let nextId = 1;

export function dismissToast(id: number): void {
	toastState.items = toastState.items.filter((item) => item.id !== id);
}

export function notify(message: string, tone: ToastTone = 'info'): void {
	const id = nextId++;
	toastState.items = [...toastState.items, { id, message, tone }];
	if (typeof window !== 'undefined') {
		window.setTimeout(() => dismissToast(id), 5200);
	}
}
