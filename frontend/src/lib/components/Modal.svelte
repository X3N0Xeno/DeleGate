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
	class="drawer"
	data-mode={mode}
	aria-labelledby="drawer-title"
	aria-describedby={description ? 'drawer-kicker' : undefined}
	oncancel={cancel}
	onclick={closeFromBackdrop}
>
	<aside class="drawer-panel" aria-label="Details">
		<header class="drawer-head">
			<div>
				{#if description}<p class="drawer-kicker" id="drawer-kicker">{description}</p>{/if}
				<h2 class="drawer-title" id="drawer-title">{title}</h2>
			</div>
			<button class="icon-btn" type="button" aria-label="Close panel" onclick={onClose}>
				<svg class="ico" aria-hidden="true"><use href="#i-close" /></svg>
			</button>
		</header>
		<div class="drawer-body">
			{@render children()}
		</div>
	</aside>
</dialog>
