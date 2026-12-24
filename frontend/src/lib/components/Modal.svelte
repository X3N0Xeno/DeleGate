<script lang="ts">
	import { onMount, type Snippet } from 'svelte';

	interface Props {
		title: string;
		description?: string;
		mode?: 'modal' | 'drawer';
		onClose: () => void;
		children: Snippet;
	}

	let { title, description, mode = 'modal', onClose, children }: Props = $props();
	let dialog: HTMLDialogElement;
	let previousFocus: HTMLElement | null = null;

	onMount(() => {
		previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
		dialog.showModal();
		const initialFocus =
			dialog.querySelector<HTMLElement>('[data-initial-focus]') ??
			dialog.querySelector<HTMLElement>('button, input, select, textarea, a[href]');
		initialFocus?.focus();

		return () => {
			if (dialog.open) dialog.close();
			if (previousFocus?.isConnected) previousFocus.focus();
		};
	});

	function cancel(event: Event): void {
		event.preventDefault();
		onClose();
	}

	function closeFromBackdrop(event: MouseEvent): void {
		if (event.target === dialog) onClose();
	}
</script>

<dialog
	bind:this={dialog}
	class={mode === 'drawer' ? 'surface-dialog drawer' : 'surface-dialog'}
	aria-label={title}
	oncancel={cancel}
	onclick={closeFromBackdrop}
>
	<div class="dialog-frame">
		<header class="dialog-head">
			<div>
				<h2>{title}</h2>
				{#if description}<p>{description}</p>{/if}
			</div>
			<button class="button button-quiet close-button" type="button" aria-label="Close dialog" onclick={onClose}>
				<span aria-hidden="true">×</span>
			</button>
		</header>
		<div class="dialog-content">
			{@render children()}
		</div>
	</div>
</dialog>

<style>
	.surface-dialog {
		width: min(560px, calc(100vw - 28px));
		max-height: min(88dvh, 840px);
		padding: 0;
		overflow: auto;
		border: 1px solid var(--line);
		border-radius: var(--r-lg);
		background: var(--surface);
		color: var(--ink);
		box-shadow: 0 24px 80px color-mix(in srgb, var(--ink) 24%, transparent);
	}

	.surface-dialog::backdrop {
		background: color-mix(in srgb, var(--ink) 42%, transparent);
		backdrop-filter: blur(3px);
	}

	.dialog-frame {
		padding: 24px;
	}

	.dialog-head {
		display: flex;
		align-items: start;
		justify-content: space-between;
		gap: 18px;
		margin-bottom: 22px;
	}

	.dialog-head h2 {
		font: 700 var(--fs-lg) / 1.2 var(--font-display);
	}

	.dialog-head p {
		margin-top: 6px;
		color: var(--ink-2);
		font-size: var(--fs-sm);
	}

	.dialog-content {
		min-width: 0;
	}

	.close-button {
		width: 34px;
		min-height: 34px;
		padding: 0;
		font-size: 1.25rem;
	}

	.drawer {
		position: fixed;
		inset: 0 0 0 auto;
		width: min(560px, 100vw);
		height: 100dvh;
		max-height: 100dvh;
		margin: 0;
		border-radius: var(--r-lg) 0 0 var(--r-lg);
	}

	.drawer .dialog-frame {
		min-height: 100%;
	}

	@media (max-width: 520px) {
		.dialog-frame {
			padding: 18px;
		}

		.drawer {
			border-radius: 0;
		}
	}
</style>
